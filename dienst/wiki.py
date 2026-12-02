"""Imperium-Wiki: die Enzyklopädie des Imperium Germanicum unter /wiki/ (Aufbau und Funktionen nach Wikipedia, Design der Website).

Seiten          /wiki/<Titel> (Namensräume wie Wikipedia: Diskussion, Benutzer, Wiki, Datei, Vorlage, Hilfe, Kategorie, Portal), Startseite /wiki/ = „Hauptseite“
Aktionen        ?aktion=bearbeiten[&abschnitt=n|neu] · versionen · info · loeschen · schuetzen · rueckgaengig ; ?version=<id> ; ?unterschied=<id>[&alt=<id>]
Spezialseiten   /wiki/Spezial:… (Suche, Letzte Änderungen, Neue Seiten, Zufällige Seite, Alle Seiten, Kategorien, Linkliste, Gewünschte Seiten, Verwaiste Seiten,
                Hochladen, Dateien, Beiträge, Beobachtungsliste, Logbuch, Sperren, Gesperrte Benutzer, Verschieben, Geschützte Seiten, Statistik, Administratoren)
Intern          /wiki/_datei/<Name>?b=<Breite> (Bilder, Vorschaubilder werbp im Cache) · /wiki/_vorschlaege?q= · /wiki/_vorschau?titel= · POST /wiki/_hochladen

Rechte: Lesen darf jeder. Bearbeiten, Anlegen, Verschieben und Hochladen dürfen angemeldete Mitglieder des Discord-Servers (nicht gesperrt).
Wiki-Administratoren sind ausschließlich der Kaiser (config.KAISER_ID) und der Kronkanzler (amt.ROLLE_KANZLER): Löschen, Wiederherstellen,
Seitenschutz, Zurücksetzen, Benutzer sperren, fremde Dateien überschreiben.

Tabellen wiki_* (seiten, versionen, links, kategorien, fts, dateien, datei_versionen, beobachtung, log, sperren). Dateien in daten/wiki_dateien/.
Wikitext-Parser: wiki_markup.py, Aussehen: wiki_stil.py, Startinhalte: wiki_start.py.
"""
import asyncio
import difflib
import hashlib
import html
import io
import json
import os
import random
import re
import secrets
import time
from datetime import datetime
from urllib.parse import quote

from aiohttp import web

import amt
import anmeldung
import config
import wiki_markup as M
import wiki_stil as S

esc = html.escape
PFAD = "/wiki/"
NAME = "Imperium-Wiki"
UNTERTITEL = "Die Enzyklopädie des Imperium Germanicum"
HAUPTSEITE = "Hauptseite"
LOGO = "/assets/img/ibeaf46b6d63d94cd-640.webp"
DATEIEN = os.path.join(config.HIER, "daten", "wiki_dateien")
CACHE_ORDNER = os.path.join(DATEIEN, "cache")
SYSTEM_ID, SYSTEM_NAME = "system", "Wiki-Redaktion"
MAX_TEXT = 600_000
MAX_DATEI = 12 * 1024 * 1024
ENDUNGEN = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}
BREITEN = [40, 60, 80, 100, 120, 150, 180, 200, 220, 240, 250, 260, 300, 340, 360, 400, 440, 480, 500, 520, 600, 640, 720, 800, 1000, 1200, 1600, 2000, 2400]

SCHEMA = """
CREATE TABLE IF NOT EXISTS wiki_seiten (
    id INTEGER PRIMARY KEY, ns TEXT NOT NULL, titel TEXT NOT NULL, version INTEGER, erstellt INTEGER NOT NULL,
    schutz TEXT NOT NULL DEFAULT '', weiterleitung TEXT, laenge INTEGER NOT NULL DEFAULT 0, geloescht INTEGER NOT NULL DEFAULT 0,
    aufrufe INTEGER NOT NULL DEFAULT 0, UNIQUE(ns, titel));
CREATE TABLE IF NOT EXISTS wiki_versionen (
    id INTEGER PRIMARY KEY, seite INTEGER NOT NULL, text TEXT NOT NULL, autor TEXT NOT NULL, autor_name TEXT NOT NULL,
    kommentar TEXT NOT NULL DEFAULT '', klein INTEGER NOT NULL DEFAULT 0, zeit INTEGER NOT NULL, groesse INTEGER NOT NULL,
    vorher INTEGER, archiv INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS wiki_versionen_seite ON wiki_versionen(seite, id);
CREATE INDEX IF NOT EXISTS wiki_versionen_autor ON wiki_versionen(autor, id);
CREATE TABLE IF NOT EXISTS wiki_links (von INTEGER NOT NULL, art TEXT NOT NULL, ziel TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS wiki_links_ziel ON wiki_links(ziel);
CREATE INDEX IF NOT EXISTS wiki_links_von ON wiki_links(von);
CREATE TABLE IF NOT EXISTS wiki_kategorien (seite INTEGER NOT NULL, kategorie TEXT NOT NULL, sortierung TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS wiki_kategorien_kat ON wiki_kategorien(kategorie);
CREATE INDEX IF NOT EXISTS wiki_kategorien_seite ON wiki_kategorien(seite);
CREATE VIRTUAL TABLE IF NOT EXISTS wiki_fts USING fts5(seite UNINDEXED, titel, text, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS wiki_dateien (
    name TEXT PRIMARY KEY, speicher TEXT NOT NULL, mime TEXT NOT NULL, breite INTEGER NOT NULL, hoehe INTEGER NOT NULL,
    groesse INTEGER NOT NULL, zeit INTEGER NOT NULL, autor TEXT NOT NULL, autor_name TEXT NOT NULL, kommentar TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS wiki_datei_versionen (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, speicher TEXT NOT NULL, mime TEXT NOT NULL, breite INTEGER NOT NULL, hoehe INTEGER NOT NULL,
    groesse INTEGER NOT NULL, zeit INTEGER NOT NULL, autor TEXT NOT NULL, autor_name TEXT NOT NULL, kommentar TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS wiki_beobachtung (konto TEXT NOT NULL, titel TEXT NOT NULL, PRIMARY KEY (konto, titel));
CREATE TABLE IF NOT EXISTS wiki_log (id INTEGER PRIMARY KEY, art TEXT NOT NULL, titel TEXT NOT NULL, konto TEXT NOT NULL, name TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL, ziel TEXT);
CREATE TABLE IF NOT EXISTS wiki_sperren (konto TEXT PRIMARY KEY, name TEXT NOT NULL, grund TEXT NOT NULL, bis INTEGER, von TEXT NOT NULL,
    von_name TEXT NOT NULL, zeit INTEGER NOT NULL);
"""

LOG_ARTEN = {"loeschung": "Lösch-Logbuch", "wiederherstellung": "Wiederherstellungs-Logbuch", "schutz": "Seitenschutz-Logbuch",
             "verschiebung": "Verschiebungs-Logbuch", "hochladen": "Datei-Logbuch", "sperre": "Benutzersperr-Logbuch"}
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
MONATE_KURZ = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez."]


def einrichten(con):
    os.makedirs(CACHE_ORDNER, exist_ok=True)
    con.executescript(SCHEMA)
    con.commit()


# ---------------------------------------------------------------- Rechte

def ist_admin(k):
    """Wiki-Administratoren: nur der Kaiser und der Kronkanzler (Nutzervorgabe 02.12.2026)."""
    return bool(k) and bool(k["mitglied"]) and (k["id"] == config.KAISER_ID or amt.ROLLE_KANZLER in (k["rollen"] or []))


def sperre(con, konto_id):
    r = con.execute("SELECT * FROM wiki_sperren WHERE konto=?", (konto_id,)).fetchone()
    if r and r["bis"] and r["bis"] < time.time():
        con.execute("DELETE FROM wiki_sperren WHERE konto=?", (konto_id,))
        con.commit()
        return None
    return r


def darf_bearbeiten(con, k, schutz=""):
    """(erlaubt, Grund als HTML)."""
    if not k:
        return False, "anmelden"
    if not k["mitglied"]:
        return False, "Bearbeiten können nur Mitglieder unseres Discord-Servers."
    s = sperre(con, k["id"])
    if s and not ist_admin(k):
        bis = "unbegrenzt" if not s["bis"] else "bis " + zeit_lang(s["bis"])
        return False, f"Du bist für das Bearbeiten gesperrt ({esc(bis)}). Grund: {esc(s['grund'])}"
    if schutz == "admin" and not ist_admin(k):
        return False, "Diese Seite ist geschützt. Nur Wiki-Administratoren (der Kaiser und der Kronkanzler) können sie bearbeiten."
    return True, ""


# ---------------------------------------------------------------- Zeit und kleine Hilfen

def zeit(ts):
    d = datetime.fromtimestamp(ts)
    return f"{d:%H:%M}, {d.day}. {MONATE_KURZ[d.month - 1]} {d.year}"


def zeit_lang(ts):
    d = datetime.fromtimestamp(ts)
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}, {d:%H:%M} Uhr"


def tag(ts):
    d = datetime.fromtimestamp(ts)
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def zahl(n):
    return f"{n:,}".replace(",", ".")


def benutzer_titel(name):
    t = re.sub(r"[#<>\[\]|{}\x00-\x1f]", "", name or "").replace("_", " ").strip()
    return (t[:1].upper() + t[1:]) if t else "Unbekannt"


def link(vn, text=None, klasse="", **params):
    return f'<a href="{esc(M.url(vn, **params))}"{f" class={chr(34)}{klasse}{chr(34)}" if klasse else ""}>{esc(text if text is not None else vn)}</a>'


def bytes_diff(neu, alt):
    d = neu - (alt or 0)
    klasse = "wk-plus" if d > 0 else "wk-minus" if d < 0 else "wk-null"
    gross = " wk-gross" if abs(d) >= 500 else ""
    return f'<span class="{klasse}{gross}">({"+" if d > 0 else ""}{zahl(d)})</span>'


def csrf_feld(request):
    return f'<input type="hidden" name="csrf" value="{esc(request.get("csrf", ""))}">'


async def post_pruefen(request):
    k = await anmeldung.konto(request)
    form = await request.post()
    if not k:
        raise web.HTTPForbidden(text="Bitte anmelden.")
    if not secrets.compare_digest(str(form.get("csrf", "")), str(request.get("csrf", ""))):
        raise web.HTTPForbidden(text="Sitzung abgelaufen – bitte die Seite neu laden.")
    return k, form


def weiter(u):
    raise web.HTTPSeeOther(u, headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- Daten

_STAND = [0]
_CACHE = {}


def stand_erhoehen():
    _STAND[0] += 1
    _CACHE.clear()


def seite(con, ns, titel, auch_geloescht=False):
    r = con.execute("SELECT * FROM wiki_seiten WHERE ns=? AND titel=?", (ns, titel)).fetchone()
    if r and r["geloescht"] and not auch_geloescht:
        return None
    return r


def version(con, vid):
    return con.execute("SELECT * FROM wiki_versionen WHERE id=?", (vid,)).fetchone()


def text_von(con, s):
    if not s or not s["version"]:
        return ""
    v = version(con, s["version"])
    return v["text"] if v else ""


def existiert(con, vn):
    n = M.normalisieren(vn)
    if not n:
        return False
    if n[0] == "Spezial":
        return True
    return seite(con, *n) is not None


def datei_info(con, name):
    return con.execute("SELECT * FROM wiki_dateien WHERE name=?", (name,)).fetchone()


def datei_url(name, breite=None, zeit_=None):
    u = PFAD + "_datei/" + quote(name.replace(" ", "_"), safe="(),'!-._~")
    teile = []
    if breite:
        teile.append(f"b={breite}")
    if zeit_:
        teile.append(f"v={zeit_}")
    return u + ("?" + "&".join(teile) if teile else "")


BILD_MUSTER = re.compile(r"(?:(?:Datei|Bild|File)\s*:\s*|=\s*)([^|\]\[\n=:{}]+?\.(?:png|jpe?g|webp|gif))\s*(?=[|\]\n}])", re.I)


def erstes_bild(con, text, breite=320):
    for m in BILD_MUSTER.finditer(text or ""):
        n = M.normalisieren("Datei:" + m.group(1).strip())
        if n:
            d = datei_info(con, n[1])
            if d:
                return datei_url(n[1], _breite_runden(min(breite, d["breite"])), d["zeit"])
    return None


class Ctx:
    """Verbindung des Parsers zur Datenbank."""

    def __init__(self, con, abschnitt_links=True):
        self.con = con
        self.abschnitt_links = abschnitt_links
        self.dynamisch = False
        self._ex, self._dat, self._karte = {}, {}, None

    def existiert(self, vn):
        if vn not in self._ex:
            self._ex[vn] = existiert(self.con, vn)
        return self._ex[vn]

    def vorlage(self, vn):
        n = M.normalisieren(vn)
        s = seite(self.con, *n) if n else None
        if not s:
            return None
        t = text_von(self.con, s)
        ziel = M.weiterleitung(t)
        if ziel:
            n2 = M.normalisieren(ziel)
            s2 = seite(self.con, *n2) if n2 else None
            return text_von(self.con, s2) if s2 else None
        return t

    def datei(self, name):
        if name not in self._dat:
            d = datei_info(self.con, name)
            self._dat[name] = dict(d) if d else None
        return self._dat[name]

    def datei_url(self, name, breite):
        d = self.datei(name)
        return datei_url(name, _breite_runden(breite) if d and breite < d["breite"] else None, d["zeit"] if d else None)

    def statistik(self, k):
        self.dynamisch = True
        return statistik_wert(self.con, k)

    def karte(self):
        if self._karte is None:
            try:
                r = self.con.execute("SELECT stand FROM karte_versionen ORDER BY id DESC LIMIT 1").fetchone()
                self._karte = json.loads(r[0]) if r else {}
            except Exception:
                self._karte = {}
        return self._karte

    def sondervorlage(self, r, n, p):
        fn = SONDERVORLAGEN.get(n)
        if not fn:
            return None
        self.dynamisch = True
        try:
            return fn(self, r, p)
        except Exception as e:   # eine kaputte Sondervorlage darf die Seite nicht verhindern
            return (f'<span class="fehler">Vorlage „{esc(n)}“ konnte nicht erzeugt werden ({esc(type(e).__name__)}).</span>', False)


def statistik_wert(con, k):
    k = k.upper()
    if k in ("ANZAHLARTIKEL", "NUMBEROFARTICLES"):
        return con.execute("SELECT COUNT(*) FROM wiki_seiten WHERE ns='' AND geloescht=0 AND weiterleitung IS NULL AND titel!=?", (HAUPTSEITE,)).fetchone()[0]
    if k in ("ANZAHLSEITEN", "NUMBEROFPAGES"):
        return con.execute("SELECT COUNT(*) FROM wiki_seiten WHERE geloescht=0").fetchone()[0]
    if k in ("ANZAHLDATEIEN", "NUMBEROFFILES"):
        return con.execute("SELECT COUNT(*) FROM wiki_dateien").fetchone()[0]
    if k in ("ANZAHLBEARBEITUNGEN", "NUMBEROFEDITS"):
        return con.execute("SELECT COUNT(*) FROM wiki_versionen").fetchone()[0]
    if k in ("ANZAHLBENUTZER", "NUMBEROFUSERS"):
        return con.execute("SELECT COUNT(DISTINCT autor) FROM wiki_versionen WHERE autor!=?", (SYSTEM_ID,)).fetchone()[0]
    return 0


def darstellen(con, ns, titel, text, vid=None, abschnitt_links=True):
    key = (vid, _STAND[0], abschnitt_links)
    if vid and key in _CACHE:
        return _CACHE[key]
    ctx = Ctx(con, abschnitt_links)
    e = M.rendern(text, ctx, ns, titel)
    if vid and not ctx.dynamisch:
        if len(_CACHE) > 600:
            _CACHE.clear()
        _CACHE[key] = e
    return e


def verknuepfungen(con, sid, ns, titel, text):
    """Links, Kategorien, Vorlagen, Dateien und Suchindex einer Seite neu schreiben."""
    e = M.rendern(text, Ctx(con, False), ns, titel)
    con.execute("DELETE FROM wiki_links WHERE von=?", (sid,))
    con.execute("DELETE FROM wiki_kategorien WHERE seite=?", (sid,))
    con.execute("DELETE FROM wiki_fts WHERE seite=?", (sid,))
    con.executemany("INSERT INTO wiki_links (von, art, ziel) VALUES (?, ?, ?)",
                    [(sid, "link", z) for z in e.links] + [(sid, "vorlage", z) for z in e.vorlagen] + [(sid, "datei", z) for z in e.dateien])
    con.executemany("INSERT INTO wiki_kategorien (seite, kategorie, sortierung) VALUES (?, ?, ?)",
                    [(sid, kat, sk or "") for kat, sk in e.kategorien.items()])
    con.execute("INSERT INTO wiki_fts (seite, titel, text) VALUES (?, ?, ?)", (sid, M.voll(ns, titel), M.klartext(text)))


def speichern(con, ns, titel, text, autor, autor_name, kommentar="", klein=False, zeit_=None):
    """Neue Version speichern (legt die Seite bei Bedarf an). Gibt die Versions-ID zurück."""
    text = text.replace("\r\n", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text).rstrip() + "\n"
    jetzt = zeit_ or int(time.time())
    s = seite(con, ns, titel, auch_geloescht=True)
    neu_angelegt = not s or s["geloescht"]
    if not s:
        cur = con.execute("INSERT INTO wiki_seiten (ns, titel, erstellt) VALUES (?, ?, ?)", (ns, titel, jetzt))
        sid = cur.lastrowid
        vorher = None
    else:
        sid = s["id"]
        vorher = None if s["geloescht"] else s["version"]
        if s["geloescht"]:
            con.execute("UPDATE wiki_seiten SET geloescht=0, erstellt=? WHERE id=?", (jetzt, sid))
    wl = M.weiterleitung(text)
    cur = con.execute("""INSERT INTO wiki_versionen (seite, text, autor, autor_name, kommentar, klein, zeit, groesse, vorher)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                      (sid, text, autor, autor_name, kommentar[:500], int(bool(klein)), jetzt, len(text.encode()), vorher))
    vid = cur.lastrowid
    alt_wl = s["weiterleitung"] if s else None
    con.execute("UPDATE wiki_seiten SET version=?, laenge=?, weiterleitung=? WHERE id=?", (vid, len(text.encode()), wl, sid))
    if neu_angelegt or ns == "Vorlage" or wl != alt_wl:
        stand_erhoehen()
    verknuepfungen(con, sid, ns, titel, text)
    con.commit()
    return vid


def log(con, art, vn, k_id, k_name, text="", ziel=None):
    con.execute("INSERT INTO wiki_log (art, titel, konto, name, text, zeit, ziel) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (art, vn, k_id, k_name, text[:500], int(time.time()), ziel))
    con.commit()


def beobachtet(con, k, ns, titel):
    if not k:
        return False
    haupt = _hauptseite_von(ns, titel)
    return con.execute("SELECT 1 FROM wiki_beobachtung WHERE konto=? AND titel=?", (k["id"], haupt)).fetchone() is not None


def _hauptseite_von(ns, titel):
    """Beobachtung gilt für Seite und Diskussion gemeinsam: immer unter der Inhaltsseite speichern."""
    if M.ist_diskussion(ns):
        ns, titel = M.diskussion_von(ns, titel)
    return M.voll(ns, titel)


def beobachten(con, k, ns, titel, an=True):
    haupt = _hauptseite_von(ns, titel)
    if an:
        con.execute("INSERT OR IGNORE INTO wiki_beobachtung (konto, titel) VALUES (?, ?)", (k["id"], haupt))
    else:
        con.execute("DELETE FROM wiki_beobachtung WHERE konto=? AND titel=?", (k["id"], haupt))
    con.commit()


# ---------------------------------------------------------------- Kommentare und Benutzer

def kommentar_html(text, ns="", titel=""):
    if not text:
        return ""
    t = esc(text)

    def abschnitt(m):
        a = html.unescape(m.group(1)).strip()
        return f'<a href="{esc(M.url(M.voll(ns, titel)))}#{esc(quote(M.anker(a)))}">→‎{esc(a)}</a>:'

    t = re.sub(r"/\*\s*(.*?)\s*\*/", abschnitt, t)

    def ln(m):
        n = M.normalisieren(m.group(1))
        if not n:
            return m.group(0)
        return f'<a href="{esc(M.url(M.voll(*n)))}">{m.group(2) or esc(M.voll(*n))}</a>'

    t = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]", ln, t)
    return f'<span class="wk-kommentar">({t})</span>'


def benutzer_html(con, kid, name, kurz=False):
    if kid == SYSTEM_ID:
        return f'<span class="wk-leise">{esc(SYSTEM_NAME)}</span>'
    bt = benutzer_titel(name)
    bs = existiert(con, "Benutzer:" + bt)
    h = f'<a href="{esc(M.url("Benutzer:" + bt))}"{"" if bs else " class=neu"}>{esc(name)}</a>'
    if kurz:
        return h
    disk = existiert(con, "Benutzer Diskussion:" + bt)
    return (h + f' <span class="wk-leise">(<a href="{esc(M.url("Benutzer Diskussion:" + bt))}"{"" if disk else " class=neu"}>Diskussion</a> | '
                f'<a href="{esc(M.url("Spezial:Beiträge/" + kid))}">Beiträge</a>)</span>')


# ---------------------------------------------------------------- Rahmen

def _konto_html(request, k):
    if not k:
        return (f'<a class="wk-anmelden" href="/anmelden/?weiter={esc(quote(request.path_qs))}">{S.ICONS["person"]}'
                f'<span class="wk-text-weg">Anmelden</span></a>')
    bt = benutzer_titel(k["name"])
    admin = ist_admin(k)
    return (f'<details class="wk-ausklapp"><summary aria-label="Benutzermenü">{S.ICONS["person"]}<span class="wk-text-weg">{esc(k["name"])}</span>{S.ICONS["pfeil"]}</summary>'
            f'<div class="wk-menue"><div class="wk-menue-kopf">{esc(k["name"])}<small>{"Wiki-Administrator" if admin else "Angemeldet mit Discord"}</small></div>'
            f'<a href="{esc(M.url("Benutzer:" + bt))}">Benutzerseite</a>'
            f'<a href="{esc(M.url("Benutzer Diskussion:" + bt))}">Diskussionsseite</a>'
            f'<a href="{esc(M.url("Spezial:Beiträge/" + k["id"]))}">Beiträge</a>'
            f'<a href="{esc(M.url("Spezial:Beobachtungsliste"))}">Beobachtungsliste</a>'
            + (f'<a href="{esc(M.url("Spezial:Sperren"))}">Benutzer sperren</a><a href="{esc(M.url("Spezial:Logbuch"))}">Logbücher</a>' if admin else "")
            + f'<form method="post" action="/abmelden/">{csrf_feld(request)}<input type="hidden" name="weiter" value="{esc(request.path_qs)}">'
              f'<button type="submit">Abmelden</button></form></div></details>')


def _darstellung_html(id_zusatz=""):
    def gruppe(titel, schl, werte):
        return (f'<fieldset><legend>{titel}</legend>' + "".join(
            f'<label><input type="radio" name="wk-{schl}{id_zusatz}" value="{w}" data-wk-einst="{schl}"> {t}</label>' for w, t in werte) + "</fieldset>")
    return (gruppe("Text", "groesse", [("klein", "Klein"), ("standard", "Standard"), ("gross", "Groß")])
            + gruppe("Breite", "breite", [("standard", "Standard"), ("breit", "Breit")])
            + gruppe("Farbe", "farbe", [("auto", "Automatisch"), ("hell", "Hell"), ("dunkel", "Dunkel")]))


def _hauptmenue():
    def li(t, u):
        return f'<li><a href="{esc(u)}">{esc(t)}</a></li>'
    return (f'<nav class="wk-hauptmenue" aria-label="Hauptmenü"><div class="wk-kasten-titel">Hauptmenü'
            f'<button type="button" data-wk-menue-knopf>ausblenden</button></div>'
            f'<ul>{li("Hauptseite", PFAD)}{li("Themenportal", M.url("Portal:Imperium Germanicum"))}{li("Zufälliger Artikel", M.url("Spezial:Zufällige Seite"))}'
            f'{li("Alle Artikel", M.url("Spezial:Alle Seiten"))}{li("Kategorien", M.url("Spezial:Kategorien"))}</ul>'
            f'<h3>Mitmachen</h3><ul>{li("Artikel verbessern", M.url("Wiki:Mitmachen"))}{li("Neuen Artikel anlegen", M.url("Spezial:Neue Seite"))}'
            f'{li("Hilfe", M.url("Hilfe:Übersicht"))}{li("Letzte Änderungen", M.url("Spezial:Letzte Änderungen"))}'
            f'{li("Neue Seiten", M.url("Spezial:Neue Seiten"))}{li("Datei hochladen", M.url("Spezial:Hochladen"))}{li("Spezialseiten", M.url("Spezial:Spezialseiten"))}</ul>'
            f'<h3>Imperium Germanicum</h3><ul>{li("Website des Reiches", "/")}{li("Die Reichsregierung", "/regierung/")}{li("Der Reichstag", "/reichstag/")}'
            f'{li("Imperiale Charta", "/informationen/imperiale-charta/")}{li("Reichskarte", "/karte/")}</ul></nav>')


def _toc_html(inhalt, titel):
    if not inhalt:
        return ""
    out = ['<nav class="wk-toc" aria-label="Inhaltsverzeichnis"><div class="wk-kasten-titel">Inhalt</div><ol>'
           '<li><a href="#" class="wk-toc-oben aktiv">(Anfang)</a></li>']
    ebene, offen = 1, False
    for tiefe, _nr, text, a, _ab in inhalt:
        tiefe = min(tiefe, 4)
        if tiefe > ebene:
            out.append("<ol>" * (tiefe - ebene))
        elif tiefe < ebene:
            out.append("</li>" + "</ol></li>" * (ebene - tiefe))
        elif offen:
            out.append("</li>")
        out.append(f'<li><a href="#{esc(quote(a))}">{esc(text)}</a>')
        ebene, offen = tiefe, True
    if offen:
        out.append("</li>" + "</ol></li>" * (ebene - 1))
    out.append("</ol></nav>")
    return "".join(out)


def rahmen(request, k, *, titel_text, titel_html=None, inhalt="", reiter="", toc=None, unter=True, zusatz_unter="", noindex=False,
           status=200, fuss_zeit=None, kategorien_html="", body_klasse=""):
    toc_html = _toc_html(toc, titel_text) if toc else ""
    toc_knopf = (f'<button type="button" class="wk-toc-knopf" aria-label="Inhaltsverzeichnis">{S.ICONS["liste"]}</button>' if toc_html else "")
    seiten_html = f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titel_text)} – {NAME}</title>{'<meta name="robots" content="noindex,nofollow">' if noindex else ""}
<meta name="description" content="{esc(UNTERTITEL)}"><link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="{LOGO}">
<link rel="search" type="application/opensearchdescription+xml" href="{PFAD}_opensearch.xml" title="{NAME}">
{S.KOPF_JS}{S.CSS}</head><body class="{esc(body_klasse)}">
<a class="wk-springen" href="#inhalt">Zum Inhalt springen</a><div class="wk-band"></div>
<header class="wk-kopf"><div class="wk-kopf-l"><button type="button" class="wk-menueknopf" data-wk-menue-knopf aria-label="Hauptmenü">{S.ICONS["menue"]}</button>
<a class="wk-marke" href="{PFAD}"><img src="{LOGO}" alt="" width="46" height="46"><span><b>{NAME}</b><small>Die Enzyklopädie des Reiches</small></span></a></div>
<form class="wk-suche" action="{esc(M.url("Spezial:Suche"))}" role="search">{S.ICONS["lupe"]}<input type="search" name="suche" placeholder="{NAME} durchsuchen" aria-label="{NAME} durchsuchen" autocomplete="off" value="{esc(request.query.get("suche", "") if request.path.startswith(PFAD + "Spezial:Suche") else "")}">
<button type="submit">Suchen</button><div class="wk-vorschlaege" role="listbox"></div></form>
<nav class="wk-konto"><details class="wk-ausklapp wk-nur-schmal"><summary aria-label="Darstellung">{S.ICONS["darstellung"]}</summary><div class="wk-menue wk-darstellung" style="padding:12px 16px;position:absolute">{_darstellung_html("-m")}</div></details>
{_konto_html(request, k)}</nav></header>
<div class="wk-schleier"></div>
<div class="wk-seite"><aside class="wk-spalte-l">{_hauptmenue()}{toc_html}</aside>
<main class="wk-inhalt" id="inhalt"><div class="wk-titelzeile">{toc_knopf}<h1 class="wk-titel">{titel_html if titel_html is not None else esc(titel_text)}</h1></div>
{f'<div class="wk-toc-mobil" hidden>{toc_html}</div>' if toc_html else ""}
{reiter}
{f'<div class="wk-unter">Aus {NAME}, der Enzyklopädie des Imperium Germanicum</div>' if unter else ""}{zusatz_unter}
<div class="wk-text">{inhalt}</div>{kategorien_html}</main>
<aside class="wk-spalte-r"><div class="wk-darstellung"><div class="wk-kasten-titel">Darstellung</div>{_darstellung_html()}</div></aside></div>
<footer class="wk-fuss"><img class="wk-wasserzeichen" src="{LOGO}" alt=""><div>
{f"<p>Diese Seite wurde zuletzt am {tag(fuss_zeit)} um {datetime.fromtimestamp(fuss_zeit):%H:%M} Uhr bearbeitet.</p>" if fuss_zeit else ""}
<p>Die Inhalte des {NAME}s beschreiben das Rollenspiel des Imperium Germanicum und sind frei erfunden, soweit nicht anders gekennzeichnet.</p>
<ul><li><a href="{esc(M.url("Wiki:Über das Imperium-Wiki"))}">Über das {NAME}</a></li><li><a href="{esc(M.url("Wiki:Richtlinien"))}">Richtlinien</a></li>
<li><a href="{esc(M.url("Hilfe:Übersicht"))}">Hilfe</a></li><li><a href="{esc(M.url("Wiki:Administratoren"))}">Administratoren</a></li>
<li><a href="/datenschutz/">Datenschutz</a></li><li><a href="/impressum/">Impressum</a></li><li><a href="/">imperiumgermanicum.de</a></li></ul></div></footer>
{S.JS}</body></html>"""
    return web.Response(text=seiten_html, content_type="text/html", status=status, headers={"Cache-Control": "no-store"})


def reiter_html(request, k, ns, titel, aktiv, da=True, schutz=""):
    con = request.app["db"]
    vn = M.voll(ns, titel)
    haupt_ns, haupt_t = (M.diskussion_von(ns, titel) if M.ist_diskussion(ns) else (ns, titel))
    haupt_vn = M.voll(haupt_ns, haupt_t)
    disk_vn = M.voll(*M.diskussion_von(haupt_ns, haupt_t))
    haupt_name = {"": "Artikel", "Benutzer": "Benutzerseite", "Datei": "Datei", "Vorlage": "Vorlage", "Hilfe": "Hilfeseite", "Kategorie": "Kategorie",
                  "Wiki": "Projektseite", "Portal": "Portal"}.get(haupt_ns, "Seite")
    if haupt_vn == HAUPTSEITE:
        haupt_name = "Hauptseite"
    haupt_da = existiert(con, haupt_vn) or haupt_ns == "Kategorie"
    disk_da = existiert(con, disk_vn)
    ist_disk = M.ist_diskussion(ns)
    links = (f'<li class="{"aktiv" if not ist_disk else ""}"><a href="{esc(M.url(haupt_vn) if haupt_vn != HAUPTSEITE else PFAD)}"{"" if haupt_da else " class=neu"}>{haupt_name}</a></li>'
             f'<li class="{"aktiv" if ist_disk else ""}"><a href="{esc(M.url(disk_vn))}"{"" if disk_da else " class=neu"}>Diskussion</a></li>')
    darf, _ = darf_bearbeiten(con, k, schutz)
    rechts = [f'<li class="{"aktiv" if aktiv == "lesen" else ""}"><a href="{esc(M.url(vn))}">Lesen</a></li>']
    if da:
        rechts.append(f'<li class="{"aktiv" if aktiv == "bearbeiten" else ""}"><a href="{esc(M.url(vn, aktion="bearbeiten"))}">'
                      f'{"Bearbeiten" if darf or not k else "Quelltext anzeigen"}</a></li>')
        if ist_disk:
            rechts.append(f'<li class="{"aktiv" if aktiv == "neu" else ""}"><a href="{esc(M.url(vn, aktion="bearbeiten", abschnitt="neu"))}">Abschnitt hinzufügen</a></li>')
        rechts.append(f'<li class="{"aktiv" if aktiv == "versionen" else ""}"><a href="{esc(M.url(vn, aktion="versionen"))}">Versionsgeschichte</a></li>')
    else:
        rechts.append(f'<li class="{"aktiv" if aktiv == "bearbeiten" else ""}"><a href="{esc(M.url(vn, aktion="bearbeiten"))}">Erstellen</a></li>')
    if k:
        b = beobachtet(con, k, ns, titel)
        rechts.append(f'<li class="{"beobachtet" if b else ""}"><form method="post" action="{esc(M.url(vn))}">{csrf_feld(request)}'
                      f'<input type="hidden" name="aktion" value="{"nicht_beobachten" if b else "beobachten"}">'
                      f'<button type="submit" title="{"Nicht mehr beobachten" if b else "Seite beobachten"}" aria-label="{"Nicht mehr beobachten" if b else "Beobachten"}">{S.ICONS["stern"]}</button></form></li>')
    werkzeuge = [link("Spezial:Linkliste/" + vn, "Links auf diese Seite"), link("Spezial:Hochladen", "Datei hochladen"),
                 link("Spezial:Spezialseiten", "Spezialseiten")]
    if da:
        s = seite(con, ns, titel)
        if s:
            werkzeuge += [link(vn, "Permanenter Link", version=s["version"]), link(vn, "Seiteninformationen", aktion="info")]
        if k and (darf or ist_admin(k)):
            werkzeuge.append(link("Spezial:Verschieben/" + vn, "Verschieben"))
        if ist_admin(k):
            werkzeuge += [link(vn, "Schützen" if not schutz else "Schutz ändern", aktion="schuetzen"), link(vn, "Löschen", aktion="loeschen")]
        werkzeuge.append('<button type="button" onclick="print()">Druckversion</button>')
    rechts.append(f'<li><details class="wk-ausklapp"><summary>Werkzeuge {S.ICONS["pfeil"]}</summary><div class="wk-menue">{"".join(werkzeuge)}</div></details></li>')
    return f'<nav class="wk-reiter" aria-label="Seitenaktionen"><ul>{links}</ul><ul>{"".join(rechts)}</ul></nav>'


def spezial_reiter(name):
    return f'<nav class="wk-reiter"><ul><li class="aktiv"><a href="{esc(M.url("Spezial:" + name))}">Spezialseite</a></li></ul><ul></ul></nav>'


def kategorien_box(con, kategorien):
    if not kategorien:
        return ""
    sichtbar, versteckt = [], []
    for kat in sorted(kategorien):
        da = existiert(con, "Kategorie:" + kat)
        a = f'<li><a href="{esc(M.url("Kategorie:" + kat))}"{"" if da else " class=neu"}>{esc(kat)}</a></li>'
        (versteckt if kat.startswith("Wiki:") else sichtbar).append(a)
    teile = []
    if sichtbar:
        teile.append(f'<a href="{esc(M.url("Spezial:Kategorien"))}">Kategorien</a>: <ul>{"".join(sichtbar)}</ul>')
    if versteckt:
        teile.append(f'<span class="versteckt">Wartung: <ul>{"".join(versteckt)}</ul></span>')
    return f'<div class="wk-kategorien">{"".join(teile)}</div>'


def titel_html(ns, titel):
    if ns:
        return f'<span class="ns">{esc(ns)}:</span>{esc(titel)}'
    return esc(titel)


# ---------------------------------------------------------------- Seite ansehen

async def anzeigen(request):
    roh = request.match_info.get("titel", "")
    if not roh:
        n = ("", HAUPTSEITE)
    else:
        n = M.normalisieren(roh)
        if not n:
            k = await anmeldung.konto(request)
            return rahmen(request, k, titel_text="Ungültiger Titel", inhalt=f'<div class="wk-box fehler"><p>Der Titel „{esc(roh)}“ ist ungültig. '
                          f'Titel dürfen die Zeichen # &lt; &gt; [ ] | {{ }} nicht enthalten.</p></div>', unter=False, status=400, noindex=True)
        soll = PFAD + M.voll(*n).replace(" ", "_")
        if request.path != soll and not (n == ("", HAUPTSEITE)):
            weiter(M.url(M.voll(*n)) + (("?" + request.query_string) if request.query_string else ""))
        if n == ("", HAUPTSEITE) and not request.query_string:
            weiter(PFAD)
    ns, titel = n
    if ns == "Spezial":
        return await spezial(request, titel)
    aktion = request.query.get("aktion", "")
    if aktion == "bearbeiten" or request.query.get("rot"):
        return await bearbeiten_seite(request, ns, titel)
    if aktion == "versionen":
        return await versionen_seite(request, ns, titel)
    if aktion == "info":
        return await info_seite(request, ns, titel)
    if aktion == "loeschen":
        return await loeschen_seite(request, ns, titel)
    if aktion == "schuetzen":
        return await schuetzen_seite(request, ns, titel)
    if aktion == "roh":
        s = seite(request.app["db"], ns, titel)
        if not s:
            raise web.HTTPNotFound(text="Seite nicht vorhanden.")
        return web.Response(text=text_von(request.app["db"], s), content_type="text/plain", charset="utf-8")
    if "unterschied" in request.query:
        return await unterschied_seite(request, ns, titel)
    return await lesen(request, ns, titel)


async def lesen(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    zusatz = ""
    von = request.query.get("von")
    if von:
        vn_von = M.normalisieren(von)
        if vn_von:
            zusatz = (f'<div class="wk-weiter">(Weitergeleitet von '
                      f'<a href="{esc(M.url(M.voll(*vn_von), weiterleitung="nein"))}">{esc(M.voll(*vn_von))}</a>)</div>')
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    vid = s["version"]
    alte = None
    if request.query.get("version"):
        try:
            alte = version(con, int(request.query["version"]))
        except ValueError:
            alte = None
        if not alte or alte["seite"] != s["id"] or (alte["archiv"] and not ist_admin(k)):
            return rahmen(request, k, titel_text=vn, titel_html=titel_html(ns, titel), reiter=reiter_html(request, k, ns, titel, "lesen", True, s["schutz"]),
                          inhalt='<div class="wk-box fehler"><p>Diese Version existiert nicht.</p></div>', noindex=True, status=404)
        vid = alte["id"]
    v = version(con, vid)
    text = v["text"]
    ziel = M.weiterleitung(text)
    if ziel and not alte and request.query.get("weiterleitung") != "nein":
        zn = M.normalisieren(ziel.split("#")[0]) if ziel.split("#")[0].strip() else (ns, titel)
        if zn and zn != (ns, titel):
            anker_ = ("#" + quote(M.anker(ziel.split("#", 1)[1]))) if "#" in ziel else ""
            weiter(M.url(M.voll(*zn), von=vn) + anker_)
    if not alte:
        con.execute("UPDATE wiki_seiten SET aufrufe=aufrufe+1 WHERE id=?", (s["id"],))
        con.commit()
    darf, _ = darf_bearbeiten(con, k, s["schutz"])
    e = darstellen(con, ns, titel, text, vid, abschnitt_links=bool(darf) and not alte)
    inhalt = e.html
    if ziel:
        zn = M.normalisieren(ziel.split("#")[0])
        inhalt = (f'<div class="wk-box info"><p>Diese Seite ist eine <b>Weiterleitung</b> nach: '
                  f'{link(M.voll(*zn)) if zn else esc(ziel)}</p></div>')
    if alte:
        neuere = con.execute("SELECT id FROM wiki_versionen WHERE seite=? AND id>? AND archiv=0 ORDER BY id LIMIT 1", (s["id"], vid)).fetchone()
        aeltere = con.execute("SELECT id FROM wiki_versionen WHERE seite=? AND id<? AND archiv=0 ORDER BY id DESC LIMIT 1", (s["id"], vid)).fetchone()
        aktuell = vid == s["version"]
        kopf = (f'<div class="wk-box warn"><p>Dies ist eine alte Version dieser Seite, zuletzt bearbeitet am {zeit_lang(v["zeit"])} durch '
                f'{benutzer_html(con, v["autor"], v["autor_name"], kurz=True)}. Sie kann sich erheblich von der <a href="{esc(M.url(vn))}">aktuellen Version</a> unterscheiden.</p>'
                f'<p>{link(vn, "← Nächstältere Version", version=aeltere["id"]) if aeltere else "← Nächstältere Version"} | '
                f'{link(vn, "Aktuelle Version")} {"" if aktuell else "(" + link(vn, "Unterschied", unterschied=s["version"], alt=vid) + ")"} | '
                f'{link(vn, "Nächstjüngere Version →", version=neuere["id"]) if neuere else "Nächstjüngere Version →"}</p>'
                + (f'<p><a class="wk-knopf" href="{esc(M.url(vn, aktion="bearbeiten", version=vid))}">Diese Version wiederherstellen</a></p>' if darf and not aktuell else "")
                + "</div>")
        inhalt = kopf + inhalt
    # Namensraum-Zusätze
    if ns == "Kategorie":
        inhalt += kategorie_liste(con, titel)
    elif ns == "Datei":
        inhalt = datei_kopf(con, k, titel) + inhalt + datei_fuss(con, titel)
    elif ns == "Vorlage":
        inhalt = vorlage_hinweis(titel) + inhalt
    elif ns in ("Benutzer", "Benutzer Diskussion") and not alte:
        inhalt = benutzer_kopf(con, titel) + inhalt
    unter = vn != HAUPTSEITE
    titel_h = titel_html(ns, titel) if vn != HAUPTSEITE else NAME
    return rahmen(request, k, titel_text=(vn if vn != HAUPTSEITE else UNTERTITEL), titel_html=titel_h,
                  reiter=reiter_html(request, k, ns, titel, "lesen", True, s["schutz"]),
                  inhalt=inhalt, toc=None if (e.notoc or len(e.inhalt) < 3) else e.inhalt, unter=unter, zusatz_unter=zusatz,
                  noindex=bool(alte), fuss_zeit=v["zeit"] if not alte else None, kategorien_html=kategorien_box(con, e.kategorien),
                  body_klasse="hauptseite" if vn == HAUPTSEITE else "")


async def fehlende_seite(request, k, ns, titel):
    con = request.app["db"]
    vn = M.voll(ns, titel)
    darf, grund = darf_bearbeiten(con, k)
    teile = []
    geloescht = con.execute("SELECT * FROM wiki_log WHERE titel=? AND art IN ('loeschung','verschiebung') ORDER BY id DESC LIMIT 3", (vn,)).fetchall()
    if geloescht:
        teile.append('<div class="wk-box warn"><p><b>Diese Seite wurde gelöscht oder verschoben.</b> Auszug aus den Logbüchern:</p><ul>' + "".join(
            f'<li>{zeit(r["zeit"])} – {esc(r["name"])} {"hat die Seite gelöscht" if r["art"] == "loeschung" else "hat die Seite verschoben nach " + link(r["ziel"] or "")}'
            f'{kommentar_html(r["text"])}</li>' for r in geloescht) + "</ul></div>")
    if ns == "Kategorie":
        teile.append(f'<div class="wk-box info"><p>Zu dieser Kategorie gibt es noch keine Beschreibungsseite. '
                     f'{link(vn, "Beschreibung anlegen", aktion="bearbeiten") if darf else ""}</p></div>')
        teile.append(kategorie_liste(con, titel))
        return rahmen(request, k, titel_text=vn, titel_html=titel_html(ns, titel), reiter=reiter_html(request, k, ns, titel, "lesen", False),
                      inhalt="".join(teile), noindex=True)
    if ns == "Datei" and datei_info(con, titel):
        teile.append(datei_kopf(con, k, titel) + datei_fuss(con, titel))
        return rahmen(request, k, titel_text=vn, titel_html=titel_html(ns, titel), reiter=reiter_html(request, k, ns, titel, "lesen", False),
                      inhalt="".join(teile), noindex=True)
    if ns in ("Benutzer", "Benutzer Diskussion"):
        teile.append(benutzer_kopf(con, titel))
    teile.append(f'<div class="wk-box"><p><b>Diese Seite existiert noch nicht.</b></p>'
                 + (f'<p>Du kannst sie <a href="{esc(M.url(vn, aktion="bearbeiten"))}">jetzt anlegen</a>'
                    f'{" (bitte beachte die <a href=" + chr(34) + esc(M.url("Wiki:Richtlinien")) + chr(34) + ">Richtlinien</a>)" if ns == "" else ""}.</p>' if darf
                    else f'<p><a href="/anmelden/?weiter={esc(quote(M.url(vn, aktion="bearbeiten")))}">Melde dich mit Discord an</a>, um sie anzulegen.</p>' if not k else f"<p>{grund}</p>")
                 + f'<p><a href="{esc(M.url("Spezial:Suche", suche=titel, volltext=1))}">Nach „{esc(titel)}“ in anderen Artikeln suchen</a> · '
                   f'<a href="{esc(M.url("Spezial:Linkliste/" + vn))}">Links auf diese Seite</a></p></div>')
    return rahmen(request, k, titel_text=vn, titel_html=titel_html(ns, titel), reiter=reiter_html(request, k, ns, titel, "lesen", False),
                  inhalt="".join(teile), status=404, noindex=True)


def kategorie_liste(con, kat):
    rows = con.execute("""SELECT s.ns, s.titel, k.sortierung FROM wiki_kategorien k JOIN wiki_seiten s ON s.id=k.seite
                          WHERE k.kategorie=? AND s.geloescht=0""", (kat,)).fetchall()
    unterkat = sorted([r for r in rows if r["ns"] == "Kategorie"], key=lambda r: (r["sortierung"] or r["titel"]).lower())
    dateien = sorted([r for r in rows if r["ns"] == "Datei"], key=lambda r: (r["sortierung"] or r["titel"]).lower())
    seiten = sorted([r for r in rows if r["ns"] not in ("Kategorie", "Datei")], key=lambda r: (r["sortierung"] or r["titel"]).lower())
    teile = []

    def alphabet(liste, ns_zeigen=True):
        gruppen = {}
        for r in liste:
            sk = (r["sortierung"] or r["titel"])
            gruppen.setdefault(sk[:1].upper(), []).append(r)
        return '<div class="wk-alphabet">' + "".join(
            f'<div><h3>{esc(b)}</h3><ul>' + "".join(f'<li>{link(M.voll(r["ns"], r["titel"]), r["titel"] if not ns_zeigen else M.voll(r["ns"], r["titel"]))}</li>' for r in g)
            + "</ul></div>" for b, g in sorted(gruppen.items())) + "</div>"

    if unterkat:
        teile.append(f'<h2 class="wk-tag">Unterkategorien</h2><p class="wk-leise wk-klein">Es werden {len(unterkat)} Unterkategorien angezeigt.</p>'
                     + alphabet(unterkat, ns_zeigen=False))
    teile.append(f'<h2 class="wk-tag">Seiten in der Kategorie „{esc(kat)}“</h2>')
    if seiten:
        teile.append(f'<p class="wk-leise wk-klein">Folgende {len(seiten)} {"Seite ist" if len(seiten) == 1 else "Seiten sind"} in dieser Kategorie.</p>'
                     + alphabet(seiten))
    else:
        teile.append('<p class="wk-leise">Diese Kategorie enthält zurzeit keine Seiten.</p>')
    if dateien:
        teile.append(f'<h2 class="wk-tag">Medien in der Kategorie „{esc(kat)}“</h2><ul class="galerie">' + "".join(
            f'<li><a href="{esc(M.url("Datei:" + r["titel"]))}"><img src="{esc(datei_url(r["titel"], 180))}" alt="" loading="lazy"></a>'
            f'<div class="galerie-text">{esc(r["titel"])}</div></li>' for r in dateien) + "</ul>")
    return "".join(teile)


def vorlage_hinweis(titel):
    n = titel.strip().lower()
    if n not in M.eingebaut_namen() and n not in SONDERVORLAGEN:
        return ""
    felder = ""
    art = M.INFOBOX_NAMEN.get(n)
    if art:
        d = M.INFOBOXEN[art]
        namen = [d.get("kopf", "name")] + [d["unter"]] * bool(d.get("unter")) + [k for k, _ in d.get("bilder", [])]
        for schl in ("bild", "bild2", "karte"):
            if d.get(schl):
                namen += list(d[schl])
        namen += [k for k, _ in d["felder"]]
        felder = ("<p>Felder: " + ", ".join(f"<code>{esc(x)}</code>" for x in namen)
                  + ". Weitere Felder <code>|Beliebige Bezeichnung = Wert</code> erscheinen als zusätzliche Zeilen, <code>|abschnitt1 = …</code> als Zwischenüberschrift.</p>")
    return (f'<div class="wk-box info"><p><b>Eingebaute Vorlage.</b> <code>{{{{{esc(titel)}}}}}</code> ist fest in das {NAME} eingebaut; '
            f'diese Seite dient nur der Beschreibung. Eine Übersicht aller Vorlagen steht unter {link("Hilfe:Vorlagen")}.</p>{felder}</div>')


def benutzer_kopf(con, titel):
    name = titel.split("/")[0]
    r = con.execute("SELECT autor, COUNT(*) n, MIN(zeit) erste FROM wiki_versionen WHERE autor_name=? AND autor!=? GROUP BY autor ORDER BY n DESC LIMIT 1",
                    (name, SYSTEM_ID)).fetchone()
    if not r:
        return ""
    return (f'<div class="wk-box"><p><b>{esc(name)}</b> bearbeitet seit {tag(r["erste"])} das {NAME} · {zahl(r["n"])} Bearbeitungen · '
            f'<a href="{esc(M.url("Spezial:Beiträge/" + r["autor"]))}">Beiträge ansehen</a></p></div>')


# ---------------------------------------------------------------- Dateien (Beschreibungsseite)

def datei_kopf(con, k, name):
    d = datei_info(con, name)
    if not d:
        return (f'<div class="wk-box warn"><p>Zu dieser Beschreibungsseite gibt es keine Datei. '
                f'<a href="{esc(M.url("Spezial:Hochladen", ziel=name))}">Datei hochladen</a></p></div>')
    b = min(d["breite"], 800)
    return (f'<div class="wk-datei-bild"><a href="{esc(datei_url(name, zeit_=d["zeit"]))}"><img src="{esc(datei_url(name, _breite_runden(b) if b < d["breite"] else None, d["zeit"]))}" '
            f'width="{b}" alt="{esc(name)}"></a></div>'
            f'<p class="wk-klein"><a href="{esc(datei_url(name, zeit_=d["zeit"]))}">Originaldatei</a> ({zahl(d["breite"])} × {zahl(d["hoehe"])} Pixel, '
            f'Dateigröße: {_groesse(d["groesse"])}, MIME-Typ: {esc(d["mime"])})</p>')


def datei_fuss(con, name):
    vers = con.execute("SELECT * FROM wiki_datei_versionen WHERE name=? ORDER BY id DESC", (name,)).fetchall()
    teile = ['<div class="abschnitt-kopf abschnitt-h2"><h2>Dateiversionen</h2></div><div class="tabelle-rahmen"><table class="wk-tabelle"><tr><th></th><th>Version vom</th>'
             '<th>Maße</th><th>Benutzer</th><th>Kommentar</th></tr>']
    for i, v in enumerate(vers):
        teile.append(f'<tr><td>{"aktuell" if i == 0 else ""}</td><td>{zeit(v["zeit"])}</td><td>{v["breite"]} × {v["hoehe"]} ({_groesse(v["groesse"])})</td>'
                     f'<td>{benutzer_html(con, v["autor"], v["autor_name"], kurz=True)}</td><td>{esc(v["kommentar"])}</td></tr>')
    teile.append("</table></div>")
    if vers:
        teile.append(f'<p><a class="wk-knopf" href="{esc(M.url("Spezial:Hochladen", ziel=name, neu=1))}">Neue Version dieser Datei hochladen</a></p>')
    verw = con.execute("""SELECT DISTINCT s.ns, s.titel FROM wiki_links l JOIN wiki_seiten s ON s.id=l.von WHERE l.art='datei' AND l.ziel=? AND s.geloescht=0
                          ORDER BY s.ns, s.titel""", ("Datei:" + name,)).fetchall()
    teile.append('<div class="abschnitt-kopf abschnitt-h2"><h2>Dateiverwendung</h2></div>')
    if verw:
        teile.append("<p>Die folgenden Seiten verwenden diese Datei:</p><ul>" + "".join(f'<li>{link(M.voll(r["ns"], r["titel"]))}</li>' for r in verw) + "</ul>")
    else:
        teile.append('<p class="wk-leise">Keine Seite verwendet diese Datei.</p>')
    return "".join(teile)


def _groesse(n):
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.2f} MB".replace(".", ",")
    return f"{max(1, round(n / 1024))} KB"


def _breite_runden(b):
    for w in BREITEN:
        if w >= b:
            return w
    return BREITEN[-1]


# ---------------------------------------------------------------- Bearbeiten

ARTIKEL_GERUEST = """{{Infobox
| titel    = {{SEITENNAME}}
| bild     =
| bildtext =
}}
Der/Die/Das '''{{SEITENNAME}}''' ist …

== Geschichte ==

== Aufbau ==

== Siehe auch ==
* [[Imperium Germanicum]]

== Einzelnachweise ==
<references />

[[Kategorie:]]
"""

VORLAGEN_WAHL = [
    ("Infobox Staat", "{{Infobox Staat\n| amtlicher_name = \n| name = \n| flagge = \n| wappen = \n| wahlspruch = \n| amtssprache = \n| hauptstadt = \n| staatsform = \n"
                      "| staatsoberhaupt = \n| regierungschef = \n| flaeche = \n| einwohner = \n| waehrung = \n| gruendung = \n| karte = \n| karte_text = \n}}\n"),
    ("Infobox Teilstaat", "{{Infobox Teilstaat\n| name = \n| art = \n| wappen = \n| flagge = \n| hauptstadt = \n| staatsform = \n| oberhaupt = \n| titel = \n"
                          "| kurwuerde = \n| einwohner = \n| beitritt = \n| karte = \n}}\n"),
    ("Infobox Person", "{{Infobox Person\n| name = \n| bild = \n| bildtext = \n| titel = \n| amt = \n| amtszeit = \n| vorgaenger = \n| nachfolger = \n"
                       "| geboren = \n| haus = \n| teilstaat = \n| fraktion = \n}}\n"),
    ("Infobox Organisation", "{{Infobox Organisation\n| name = \n| logo = \n| bild = \n| bildtext = \n| art = \n| gewalt = \n| rechtsgrundlage = \n| sitz = \n"
                             "| leitung = \n| mitglieder = \n| gruendung = \n| website = \n}}\n"),
    ("Infobox Ort", "{{Infobox Ort\n| name = \n| art = \n| wappen = \n| bild = \n| bildtext = \n| teilstaat = \n| einwohner = \n| oberhaupt = \n}}\n"),
    ("Infobox Gebäude", "{{Infobox Gebäude\n| name = \n| bild = \n| bildtext = \n| ort = \n| nutzung = \n| baujahr = \n| stil = \n}}\n"),
    ("Infobox Einheit", "{{Infobox Einheit\n| name = \n| bild = \n| teilstreitkraft = \n| art = \n| staerke = \n| unterstellung = \n| standort = \n| kommandeur = \n}}\n"),
    ("Infobox Ereignis", "{{Infobox Ereignis\n| name = \n| bild = \n| datum = \n| ort = \n| teilnehmer = \n| ergebnis = \n}}\n"),
    ("Hauptartikel", "{{Hauptartikel|}}"), ("Siehe auch", "{{Siehe auch|}}"), ("Zitat", "{{Zitat|Text|Autor|Quelle}}"),
    ("Charta-Verweis", "{{Charta|III|5}}"), ("Lückenhaft", "{{Lückenhaft|Grund}}"), ("Belege fehlen", "{{Belege fehlen}}"),
    ("Überarbeiten", "{{Überarbeiten|Grund}}"), ("Baustelle", "{{Baustelle}}"), ("Löschantrag", "{{Löschantrag|Begründung ~~~~}}"),
    ("Navigationsleiste", "{{Navigationsleiste\n| titel = \n| inhalt = [[A]] · [[B]] · [[C]]\n}}"),
    ("Galerie", "<gallery>\nDatei:Beispiel.png|Beschriftung\n</gallery>"),
    ("Tabelle", '{| class="wikitable sortable"\n|+ Überschrift\n! Spalte 1 !! Spalte 2\n|-\n| Zelle || Zelle\n|-\n| Zelle || Zelle\n|}'),
]


def _werkzeugleiste():
    def k(text, vor, nach, bsp, titel):
        return f'<button type="button" title="{esc(titel)}" data-wk-einfuegen="{esc(json.dumps([vor, nach, bsp]))}">{text}</button>'
    return ('<div class="wk-werkzeugleiste" role="toolbar" aria-label="Formatierung">'
            + k("<b>F</b>", "'''", "'''", "fetter Text", "Fett (Strg+B)") + k("<i>K</i>", "''", "''", "kursiver Text", "Kursiv (Strg+I)")
            + '<span class="trenn"></span>'
            + k("Link", "[[", "]]", "Seitenname", "Interner Link") + k("Weblink", "[https://", " Linktext]", "beispiel.de", "Externer Link")
            + k("Ü2", "\n== ", " ==\n", "Überschrift", "Überschrift (Ebene 2)") + k("Ü3", "\n=== ", " ===\n", "Unterüberschrift", "Überschrift (Ebene 3)")
            + '<span class="trenn"></span>'
            + k("• Liste", "\n* ", "", "Listeneintrag", "Aufzählung") + k("1. Liste", "\n# ", "", "Listeneintrag", "Nummerierte Liste")
            + k("Bild", "[[Datei:", "|mini|Beschriftung]]", "Name.png", "Bild einbinden") + k("Beleg", "<ref>", "</ref>", "Quelle", "Einzelnachweis")
            + k("Signatur", "~~~~", "", "", "Signatur mit Zeitstempel (Diskussionen)")
            + '<span class="trenn"></span><select id="wk-vorlagen-wahl" aria-label="Vorlage einfügen"><option value="">Vorlage einfügen …</option>'
            + "".join(f'<option value="{esc(code)}">{esc(t)}</option>' for t, code in VORLAGEN_WAHL) + "</select></div>")


def _rueckgaengig(aktuell, vorher_text, version_text):
    """Eine Änderung (vorher → version) im aktuellen Text zurücknehmen; None, wenn spätere Änderungen das verhindern."""
    if aktuell == version_text:
        return vorher_text
    a, b, c = vorher_text.split("\n"), version_text.split("\n"), aktuell.split("\n")
    ergebnis = c[:]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    verschiebung = 0
    for tag_, i1, i2, j1, j2 in sm.get_opcodes():
        if tag_ == "equal":
            continue
        block = b[j1:j2]
        vor = b[j1 - 1] if j1 > 0 else None
        # Fundstelle im aktuellen Text suchen (eindeutig)
        treffer = []
        for x in range(0, len(ergebnis) - len(block) + 1):
            if ergebnis[x:x + len(block)] == block and (vor is None or (x > 0 and ergebnis[x - 1] == vor) or not block):
                treffer.append(x)
        if not block:
            treffer = [x + 1 for x in range(len(ergebnis)) if vor is not None and ergebnis[x] == vor] if vor is not None else [0]
        if len(treffer) != 1:
            return None
        x = treffer[0]
        ergebnis[x:x + len(block)] = a[i1:i2]
        verschiebung += (i2 - i1) - len(block)
    return "\n".join(ergebnis)


async def bearbeiten_seite(request, ns, titel, *, text=None, fehler="", vorschau=None, diff=None, kommentar="", basis=None, abschnitt=None, betreff=""):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    schutz = s["schutz"] if s else ""
    darf, grund = darf_bearbeiten(con, k, schutz)
    if abschnitt is None:
        abschnitt = request.query.get("abschnitt", "")
    hinweise = []
    aktuell = text_von(con, s) if s else ""
    if text is None:
        text = aktuell
        if request.query.get("version"):
            try:
                v = version(con, int(request.query["version"]))
            except ValueError:
                v = None
            if v and s and v["seite"] == s["id"] and (not v["archiv"] or ist_admin(k)):
                text = v["text"]
                kommentar = f"Version {v['id']} von {v['autor_name']} wiederhergestellt"
                hinweise.append(f'<div class="wk-box warn"><p>Du stellst die Version vom {zeit_lang(v["zeit"])} wieder her. '
                                f'Prüfe die Änderungen und veröffentliche sie anschließend.</p></div>')
        elif request.query.get("rueckgaengig"):
            try:
                v = version(con, int(request.query["rueckgaengig"]))
            except ValueError:
                v = None
            if v and s and v["seite"] == s["id"]:
                vorher = version(con, v["vorher"]) if v["vorher"] else None
                neu = _rueckgaengig(aktuell, vorher["text"] if vorher else "", v["text"])
                if neu is None:
                    hinweise.append('<div class="wk-box fehler"><p>Die Änderung konnte nicht automatisch rückgängig gemacht werden, '
                                    'weil spätere Bearbeitungen denselben Bereich betreffen. Bitte von Hand anpassen.</p></div>')
                else:
                    text = neu
                    kommentar = f"Änderung {v['id']} von [[Benutzer:{benutzer_titel(v['autor_name'])}|{v['autor_name']}]] rückgängig gemacht"
                    hinweise.append('<div class="wk-box ok"><p>Die Änderung kann rückgängig gemacht werden. Prüfe den Unterschied unten und speichere dann.</p></div>')
                    diff = diff_html(aktuell, text, "Aktuelle Version", "Nach dem Rückgängigmachen")
        elif abschnitt and abschnitt != "neu":
            try:
                t = M.abschnitt_lesen(aktuell, int(abschnitt))
            except ValueError:
                t = None
            if t is None:
                hinweise.append('<div class="wk-box fehler"><p>Diesen Abschnitt gibt es nicht (mehr). Du bearbeitest die ganze Seite.</p></div>')
                abschnitt = ""
            else:
                text = t
                ab = M.abschnitt_bereich(aktuell, int(abschnitt))
                kommentar = kommentar or f"/* {ab[2]} */ "
        elif abschnitt == "neu":
            text = ""
    if basis is None:
        basis = s["version"] if s else 0
    if not s and not text and not request.query.get("version"):
        if ns == "":
            hinweise.append(f'<div class="wk-box info"><p><b>Du legst einen neuen Artikel an.</b> Ein Artikel beginnt mit einem kurzen Einleitungssatz, '
                            f'der das Thema erklärt („Der <b>Reichstag</b> ist …“). Bitte beachte die {link("Wiki:Richtlinien", "Richtlinien")} und die '
                            f'{link("Hilfe:Bearbeiten", "Formatierungshilfe")}.</p><p><button type="button" class="wk-knopf" data-wk-einfuegen="{esc(json.dumps([ARTIKEL_GERUEST.replace("{{SEITENNAME}}", titel), "", ""]))}">'
                            f'Artikelgerüst einfügen</button></p></div>')
        else:
            hinweise.append('<div class="wk-box info"><p>Du legst eine neue Seite an.</p></div>')
    titel_t = ("Erstellen" if not s else "Bearbeiten") + f" von „{vn}“" + (f" (Abschnitt)" if abschnitt and abschnitt != "neu" else "")
    if abschnitt == "neu":
        titel_t = f"Neuer Abschnitt auf „{vn}“"
    if not darf:
        if grund == "anmelden":
            kasten = (f'<div class="wk-box warn"><p><b>Zum Bearbeiten bitte anmelden.</b> Im {NAME} schreiben die Mitglieder unseres Discord-Servers.</p>'
                      f'<p><a class="wk-knopf haupt" href="/anmelden/?weiter={esc(quote(request.path_qs))}">Mit Discord anmelden</a></p></div>')
        else:
            kasten = f'<div class="wk-box fehler"><p>{grund}</p></div>'
        quelle = (f'<p>Du kannst den Quelltext dieser Seite ansehen und kopieren:</p><textarea class="wk-eingabe" readonly rows="25" '
                  f'style="max-width:none;font-family:var(--mono);font-size:14px">{esc(aktuell)}</textarea>' if s else "")
        return rahmen(request, k, titel_text=("Quelltext von „" + vn + "“") if s else titel_t, inhalt=kasten + quelle,
                      reiter=reiter_html(request, k, ns, titel, "bearbeiten", bool(s), schutz), unter=False, noindex=True)
    if s and s["schutz"] == "admin":
        hinweise.append('<div class="wk-box warn"><p>Diese Seite ist <b>geschützt</b> und kann nur von Wiki-Administratoren bearbeitet werden.</p></div>')
    if M.ist_diskussion(ns):
        hinweise.append('<div class="wk-box info"><p>Bitte unterschreibe Diskussionsbeiträge mit <code>~~~~</code> (Name und Zeitstempel).</p></div>')
    vorlagen = []
    if s:
        vorlagen = con.execute("SELECT DISTINCT ziel FROM wiki_links WHERE von=? AND art='vorlage' ORDER BY ziel", (s["id"],)).fetchall()
    teile = []
    if fehler:
        teile.append(f'<div class="wk-box fehler">{fehler}</div>')
    teile += hinweise
    if vorschau is not None:
        teile.append(f'<div class="wk-vorschau-kopf">Vorschau – deine Änderungen sind noch nicht gespeichert!</div><div class="wk-vorschau">{vorschau}</div>')
    if diff is not None:
        teile.append(diff)
    teile.append(f'''<form method="post" action="{esc(M.url(vn))}" class="wk-bearbeiten">{csrf_feld(request)}
<input type="hidden" name="basis" value="{esc(str(basis))}"><input type="hidden" name="abschnitt" value="{esc(str(abschnitt or ""))}">
{f'<label class="wk-feld"><span>Betreff</span><input type="text" name="betreff" value="{esc(betreff)}" maxlength="200" required></label>' if abschnitt == "neu" else ""}
<div class="wk-editor">{_werkzeugleiste()}<textarea id="wk-quelltext" name="text" rows="28" spellcheck="true" lang="de" aria-label="Quelltext">{esc(text)}</textarea></div>
<label class="wk-feld" style="margin-top:14px"><span>Zusammenfassung</span><input type="text" name="kommentar" value="{esc(kommentar)}" maxlength="400"
 placeholder="Beschreibe kurz deine Änderung"></label>
<label class="wk-haken"><input type="checkbox" name="klein" value="1"> Nur Kleinigkeiten wurden verändert</label>
<label class="wk-haken"><input type="checkbox" name="beobachten" value="1"{" checked" if (not s or beobachtet(con, k, ns, titel)) else ""}> Diese Seite beobachten</label>
<p class="wk-klein wk-leise" style="margin:6px 0 0">Mit dem Speichern stimmst du zu, dass deine Änderung mit deinem Discord-Namen in der Versionsgeschichte erscheint.
Inhalte müssen den {link("Wiki:Richtlinien", "Richtlinien")} entsprechen.</p>
<div class="wk-knoepfe"><button class="wk-knopf haupt" type="submit" name="aktion" value="speichern">Änderungen veröffentlichen</button>
<button class="wk-knopf" type="submit" name="aktion" value="vorschau">Vorschau zeigen</button>
<button class="wk-knopf" type="submit" name="aktion" value="unterschied">Änderungen zeigen</button>
<a href="{esc(M.url(vn) if s else PFAD)}">Abbrechen</a> · <a href="{esc(M.url("Hilfe:Bearbeiten"))}" target="_blank">Formatierungshilfe</a></div></form>''')
    if vorlagen:
        teile.append('<div class="wk-box wk-klein"><p><b>Auf dieser Seite verwendete Vorlagen:</b></p><ul>'
                     + "".join(f'<li>{link(r["ziel"])}</li>' for r in vorlagen) + "</ul></div>")
    return rahmen(request, k, titel_text=titel_t, inhalt="".join(teile),
                  reiter=reiter_html(request, k, ns, titel, "neu" if abschnitt == "neu" else "bearbeiten", bool(s), schutz), unter=False, noindex=True)


async def post_seite(request):
    roh = request.match_info.get("titel", "")
    n = M.normalisieren(roh) if roh else ("", HAUPTSEITE)
    if not n or n[0] == "Spezial":
        if n and n[0] == "Spezial":
            return await spezial_post(request, n[1])
        raise web.HTTPBadRequest(text="Ungültiger Titel.")
    ns, titel = n
    con = request.app["db"]
    k, form = await post_pruefen(request)
    aktion = form.get("aktion", "")
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if aktion in ("beobachten", "nicht_beobachten"):
        beobachten(con, k, ns, titel, aktion == "beobachten")
        weiter(M.url(vn))
    if aktion in ("speichern", "vorschau", "unterschied"):
        return await speichern_post(request, k, form, ns, titel, s, aktion)
    if aktion == "loeschen":
        return await loeschen_post(request, k, form, ns, titel, s)
    if aktion == "wiederherstellen":
        return await wiederherstellen_post(request, k, form, ns, titel)
    if aktion == "schuetzen":
        return await schuetzen_post(request, k, form, ns, titel, s)
    if aktion == "zuruecksetzen":
        return await zuruecksetzen_post(request, k, form, ns, titel, s)
    raise web.HTTPBadRequest(text="Unbekannte Aktion.")


async def speichern_post(request, k, form, ns, titel, s, aktion):
    con = request.app["db"]
    vn = M.voll(ns, titel)
    darf, grund = darf_bearbeiten(con, k, s["schutz"] if s else "")
    if not darf:
        raise web.HTTPForbidden(text=re.sub(r"<[^>]+>", "", grund) if grund != "anmelden" else "Bitte anmelden.")
    text = str(form.get("text", "")).replace("\r\n", "\n")
    kommentar = str(form.get("kommentar", "")).strip()
    klein = bool(form.get("klein"))
    abschnitt = str(form.get("abschnitt", "")).strip()
    betreff = str(form.get("betreff", "")).strip()
    try:
        basis = int(form.get("basis") or 0)
    except ValueError:
        basis = 0
    if len(text) > MAX_TEXT:
        return await bearbeiten_seite(request, ns, titel, text=text, fehler="<p>Der Text ist zu lang (höchstens 600.000 Zeichen).</p>",
                                      kommentar=kommentar, basis=basis, abschnitt=abschnitt, betreff=betreff)
    aktuell = text_von(con, s) if s else ""
    # Abschnitt in den ganzen Text einsetzen
    voll_text = text
    if abschnitt == "neu":
        if not betreff:
            return await bearbeiten_seite(request, ns, titel, text=text, fehler="<p>Bitte gib einen Betreff an.</p>", kommentar=kommentar,
                                          basis=basis, abschnitt=abschnitt, betreff=betreff)
        voll_text = (aktuell.rstrip() + "\n\n" if aktuell.strip() else "") + f"== {betreff} ==\n{text.strip()}\n"
        kommentar = kommentar or f"/* {betreff} */ neuer Abschnitt"
    elif abschnitt:
        if s and basis != s["version"]:
            basis_text = version(con, basis)["text"] if basis and version(con, basis) else ""
            if M.abschnitt_lesen(basis_text, int(abschnitt)) != M.abschnitt_lesen(aktuell, int(abschnitt)):
                return await bearbeiten_seite(request, ns, titel, text=text, kommentar=kommentar, basis=s["version"], abschnitt=abschnitt,
                                              fehler="<p><b>Bearbeitungskonflikt:</b> Jemand hat diesen Abschnitt inzwischen geändert. "
                                                     "Unten siehst du den Unterschied zwischen der aktuellen Fassung und deinem Text.</p>",
                                              diff=diff_html(M.abschnitt_lesen(aktuell, int(abschnitt)) or "", text, "Aktuelle Fassung", "Dein Text"))
        try:
            voll_text = M.abschnitt_ersetzen(aktuell, int(abschnitt), text)
        except ValueError:
            voll_text = None
        if voll_text is None:
            return await bearbeiten_seite(request, ns, titel, text=text, fehler="<p>Der Abschnitt existiert nicht mehr.</p>", kommentar=kommentar, basis=basis)
    voll_text = M.signaturen(voll_text, k["name"])
    if aktion == "vorschau":
        e = M.rendern(voll_text if abschnitt == "neu" else M.signaturen(text, k["name"]), Ctx(con, False), ns, titel)
        return await bearbeiten_seite(request, ns, titel, text=text, vorschau=e.html + kategorien_box(con, e.kategorien), kommentar=kommentar,
                                      basis=basis, abschnitt=abschnitt, betreff=betreff)
    if aktion == "unterschied":
        return await bearbeiten_seite(request, ns, titel, text=text, diff=diff_html(aktuell, voll_text, "Aktuelle Version", "Dein Text"),
                                      kommentar=kommentar, basis=basis, abschnitt=abschnitt, betreff=betreff)
    # Konflikt (ganze Seite)
    if s and not abschnitt and basis != s["version"]:
        return await bearbeiten_seite(request, ns, titel, text=text, kommentar=kommentar, basis=s["version"],
                                      fehler="<p><b>Bearbeitungskonflikt:</b> Während du bearbeitet hast, wurde die Seite geändert. Dein Text steht unten im Eingabefeld; "
                                             "der Unterschied zeigt, was du gegenüber der neuen Fassung änderst. Prüfe ihn und speichere erneut.</p>",
                                      diff=diff_html(aktuell, voll_text, "Aktuelle Version (von jemand anderem)", "Dein Text"))
    if not s and not voll_text.strip():
        return await bearbeiten_seite(request, ns, titel, text=text, fehler="<p>Eine neue Seite braucht Inhalt.</p>", kommentar=kommentar)
    if s and voll_text.rstrip() == aktuell.rstrip():
        weiter(M.url(vn))   # nichts geändert
    if not kommentar:
        wl = M.weiterleitung(voll_text)
        if wl:
            kommentar = f"Weiterleitung nach [[{wl}]] erstellt"
        elif not s:
            kurz = M.klartext(voll_text)[:120]
            kommentar = f"Die Seite wurde neu angelegt: „{kurz}{'…' if len(kurz) >= 120 else ''}“"
        elif not voll_text.strip():
            kommentar = "Der Seiteninhalt wurde entfernt."
    speichern(con, ns, titel, voll_text, k["id"], k["name"], kommentar, klein)
    if form.get("beobachten"):
        beobachten(con, k, ns, titel, True)
    elif s and beobachtet(con, k, ns, titel):
        beobachten(con, k, ns, titel, False)
    anker_ = ""
    if abschnitt == "neu":
        anker_ = "#" + quote(M.anker(betreff))
    elif abschnitt:
        teil = M.UEBERSCHRIFT.search(text)
        if teil:
            anker_ = "#" + quote(M.anker(re.sub(r"'{2,}|\[\[(?:[^\]|]*\|)?|\]\]", "", teil.group(2))))
    weiter(M.url(vn) + anker_)


# ---------------------------------------------------------------- Versionen und Unterschiede

def _wort_diff(a, b):
    ta = re.findall(r"\w+|\s+|[^\w\s]", a)
    tb = re.findall(r"\w+|\s+|[^\w\s]", b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    links, rechts = [], []
    for tag_, i1, i2, j1, j2 in sm.get_opcodes():
        x, y = esc("".join(ta[i1:i2])), esc("".join(tb[j1:j2]))
        if tag_ == "equal":
            links.append(x); rechts.append(y)
        else:
            if x:
                links.append(f"<del>{x}</del>")
            if y:
                rechts.append(f"<ins>{y}</ins>")
    return "".join(links), "".join(rechts)


def diff_html(alt, neu, kopf_alt="", kopf_neu="", kopf_html=None):
    a, b = (alt or "").rstrip("\n").split("\n"), (neu or "").rstrip("\n").split("\n")
    if alt is None or alt == "":
        a = []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    zeilen = []
    if kopf_html:
        zeilen.append(f'<tr><td colspan="2" class="kopf">{kopf_html[0]}</td><td colspan="2" class="kopf">{kopf_html[1]}</td></tr>')
    elif kopf_alt or kopf_neu:
        zeilen.append(f'<tr><td colspan="2" class="kopf"><b>{esc(kopf_alt)}</b></td><td colspan="2" class="kopf"><b>{esc(kopf_neu)}</b></td></tr>')
    gruppen = list(sm.get_grouped_opcodes(2))
    if not gruppen or all(t == "equal" for g in gruppen for t, *_ in g):
        zeilen.append('<tr><td colspan="4" class="kopf wk-leise">(Keine Unterschiede)</td></tr>')
    for g in gruppen:
        zeilen.append(f'<tr><td colspan="2" class="zeile">Zeile {g[0][1] + 1}:</td><td colspan="2" class="zeile">Zeile {g[0][3] + 1}:</td></tr>')
        for tag_, i1, i2, j1, j2 in g:
            if tag_ == "equal":
                for x, y in zip(a[i1:i2], b[j1:j2]):
                    zeilen.append(f'<tr><td class="zeichen"></td><td class="ctx">{esc(x) or "&nbsp;"}</td><td class="zeichen"></td><td class="ctx">{esc(y) or "&nbsp;"}</td></tr>')
            elif tag_ == "replace":
                n = max(i2 - i1, j2 - j1)
                for d in range(n):
                    x = a[i1 + d] if i1 + d < i2 else None
                    y = b[j1 + d] if j1 + d < j2 else None
                    if x is not None and y is not None:
                        l, r = _wort_diff(x, y)
                        zeilen.append(f'<tr><td class="zeichen">−</td><td class="del">{l or "&nbsp;"}</td><td class="zeichen">+</td><td class="ins">{r or "&nbsp;"}</td></tr>')
                    elif x is not None:
                        zeilen.append(f'<tr><td class="zeichen">−</td><td class="del"><del>{esc(x)}</del></td><td colspan="2" class="leer"></td></tr>')
                    else:
                        zeilen.append(f'<tr><td colspan="2" class="leer"></td><td class="zeichen">+</td><td class="ins"><ins>{esc(y)}</ins></td></tr>')
            elif tag_ == "delete":
                for x in a[i1:i2]:
                    zeilen.append(f'<tr><td class="zeichen">−</td><td class="del"><del>{esc(x) or "&nbsp;"}</del></td><td colspan="2" class="leer"></td></tr>')
            elif tag_ == "insert":
                for y in b[j1:j2]:
                    zeilen.append(f'<tr><td colspan="2" class="leer"></td><td class="zeichen">+</td><td class="ins"><ins>{esc(y) or "&nbsp;"}</ins></td></tr>')
    return f'<div class="tabelle-rahmen"><table class="wk-diff"><colgroup><col style="width:2%"><col style="width:48%"><col style="width:2%"><col style="width:48%"></colgroup>{"".join(zeilen)}</table></div>'


def _versions_kopf(con, vn, v, k, darf):
    if not v:
        return "<b>(Keine Version)</b>"
    return (f'<b>{link(vn, "Version vom " + zeit_lang(v["zeit"]), version=v["id"])}</b>'
            + (f' ({link(vn, "Bearbeiten", aktion="bearbeiten", version=v["id"])})' if darf else "")
            + f'<br>{benutzer_html(con, v["autor"], v["autor_name"])}<br>{kommentar_html(v["kommentar"], "", "")}'
            + (' <span class="wk-markierung">K</span>' if v["klein"] else ""))


async def unterschied_seite(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    try:
        neu_id = int(request.query.get("unterschied") or s["version"])
    except ValueError:
        neu_id = s["version"]
    neu = version(con, neu_id)
    if not neu or neu["seite"] != s["id"] or (neu["archiv"] and not ist_admin(k)):
        raise web.HTTPNotFound(text="Version nicht gefunden.")
    alt_id = request.query.get("alt")
    if alt_id == "vorher" or not alt_id:
        alt = version(con, neu["vorher"]) if neu["vorher"] else None
    else:
        try:
            alt = version(con, int(alt_id))
        except ValueError:
            alt = None
        if alt and alt["seite"] != s["id"]:
            alt = None
    if alt and alt["id"] > neu["id"]:
        alt, neu = neu, alt
    darf, _ = darf_bearbeiten(con, k, s["schutz"])
    teile = []
    nav_alt = con.execute("SELECT id FROM wiki_versionen WHERE seite=? AND id<? AND archiv=0 ORDER BY id DESC LIMIT 1", (s["id"], alt["id"])).fetchone() if alt else None
    nav_neu = con.execute("SELECT id FROM wiki_versionen WHERE seite=? AND id>? AND archiv=0 ORDER BY id LIMIT 1", (s["id"], neu["id"])).fetchone()
    kopf_l = _versions_kopf(con, vn, alt, k, darf) + (f'<br>{link(vn, "← Vorherige Änderung", unterschied=alt["id"], alt="vorher")}' if alt and nav_alt else "")
    kopf_r = _versions_kopf(con, vn, neu, k, darf) + (f'<br>{link(vn, "Nächste Änderung →", unterschied=nav_neu["id"], alt="vorher")}' if nav_neu else "")
    if darf and neu["id"] == s["version"] and alt and neu["vorher"] == alt["id"] and neu["autor"] != SYSTEM_ID:
        kopf_r += f' · {link(vn, "rückgängig", aktion="bearbeiten", rueckgaengig=neu["id"])}'
    teile.append(diff_html(alt["text"] if alt else "", neu["text"], kopf_html=(kopf_l, kopf_r)))
    e = darstellen(con, ns, titel, neu["text"], neu["id"], abschnitt_links=False)
    teile.append(f'<h2 class="wk-tag">{"Aktuelle Version" if neu["id"] == s["version"] else "Version vom " + zeit_lang(neu["zeit"])}</h2>' + e.html)
    return rahmen(request, k, titel_text=f"{vn}: Unterschied zwischen den Versionen", titel_html=titel_html(ns, titel) + ' <span class="ns">– Versionsunterschied</span>',
                  inhalt="".join(teile), reiter=reiter_html(request, k, ns, titel, "versionen", True, s["schutz"]), noindex=True,
                  kategorien_html=kategorien_box(con, e.kategorien))


async def versionen_seite(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    admin = ist_admin(k)
    try:
        limit = max(10, min(500, int(request.query.get("anzahl", 50))))
        vor = int(request.query.get("vor", 0))
    except ValueError:
        limit, vor = 50, 0
    sql = "SELECT * FROM wiki_versionen WHERE seite=? AND archiv=0" + (" AND id<?" if vor else "") + " ORDER BY id DESC LIMIT ?"
    rows = con.execute(sql, (s["id"], vor, limit + 1) if vor else (s["id"], limit + 1)).fetchall()
    mehr = len(rows) > limit
    rows = rows[:limit]
    groessen = {r["id"]: r["groesse"] for r in con.execute("SELECT id, groesse FROM wiki_versionen WHERE seite=?", (s["id"],))}
    darf, _ = darf_bearbeiten(con, k, s["schutz"])
    teile = [f'<p class="wk-klein wk-leise">Zum Vergleichen zwei Versionen markieren und „Gewählte Versionen vergleichen“ wählen. '
             f'(Aktuell) = Unterschied zur aktuellen Version, (Vorherige) = Unterschied zur vorherigen Version, K = kleine Änderung.</p>'
             f'<form method="get" action="{esc(M.url(vn))}" id="wk-versionen"><div class="wk-knoepfe"><button class="wk-knopf" type="submit">Gewählte Versionen vergleichen</button></div>'
             '<ul class="wk-liste">']
    for i, v in enumerate(rows):
        akt = v["id"] == s["version"]
        teile.append(
            f'<li class="{"aktuell" if akt else ""}"><input type="radio" name="alt" value="{v["id"]}" data-i="{i}"{" checked" if i == 1 else ""} aria-label="ältere Version"> '
            f'<input type="radio" name="unterschied" value="{v["id"]}" data-i="{i}"{" checked" if i == 0 else ""} aria-label="neuere Version"> '
            f'({"Aktuell" if akt else link(vn, "Aktuell", unterschied=s["version"], alt=v["id"])} | '
            f'{link(vn, "Vorherige", unterschied=v["id"], alt="vorher") if v["vorher"] else "Vorherige"}) '
            f'{link(vn, zeit(v["zeit"]), version=v["id"])} · {benutzer_html(con, v["autor"], v["autor_name"])} '
            f'{"<span class=wk-markierung>K</span>" if v["klein"] else ""} · {zahl(v["groesse"])} Bytes {bytes_diff(v["groesse"], groessen.get(v["vorher"], 0))} '
            f'{kommentar_html(v["kommentar"], ns, titel)}'
            + (f' ({link(vn, "rückgängig", aktion="bearbeiten", rueckgaengig=v["id"])})' if darf and v["vorher"] else "")
            + (f' <form method="post" action="{esc(M.url(vn))}" style="display:inline">{csrf_feld(request)}<input type="hidden" name="aktion" value="zuruecksetzen">'
               f'<button class="wk-knopf" style="min-height:24px;padding:0 8px;font-size:.82rem" type="submit">Zurücksetzen</button></form>' if admin and akt and v["vorher"] else "")
            + "</li>")
    teile.append("</ul></form>")
    if mehr:
        teile.append(f'<p>{link(vn, "Ältere Versionen →", aktion="versionen", vor=rows[-1]["id"], anzahl=limit)}</p>')
    archiv = con.execute("SELECT COUNT(*) FROM wiki_versionen WHERE seite=? AND archiv=1", (s["id"],)).fetchone()[0]
    if archiv and admin:
        teile.append(f'<div class="wk-box warn"><p>{archiv} gelöschte Versionen dieser Seite sind archiviert. '
                     f'<form method="post" action="{esc(M.url(vn))}" style="display:inline">{csrf_feld(request)}<input type="hidden" name="aktion" value="wiederherstellen">'
                     f'<button class="wk-knopf" type="submit">Gelöschte Versionen wiederherstellen</button></form></p></div>')
    return rahmen(request, k, titel_text=f"{vn}: Versionsgeschichte", titel_html=titel_html(ns, titel) + ' <span class="ns">– Versionsgeschichte</span>',
                  inhalt="".join(teile), reiter=reiter_html(request, k, ns, titel, "versionen", True, s["schutz"]), unter=False, noindex=True)


async def info_seite(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    erste = con.execute("SELECT * FROM wiki_versionen WHERE seite=? AND archiv=0 ORDER BY id LIMIT 1", (s["id"],)).fetchone()
    letzte = version(con, s["version"])
    anzahl = con.execute("SELECT COUNT(*), COUNT(DISTINCT autor) FROM wiki_versionen WHERE seite=? AND archiv=0", (s["id"],)).fetchone()
    beob = con.execute("SELECT COUNT(*) FROM wiki_beobachtung WHERE titel=?", (_hauptseite_von(ns, titel),)).fetchone()[0]
    links_rein = con.execute("SELECT COUNT(DISTINCT von) FROM wiki_links WHERE ziel=? AND art='link'", (vn,)).fetchone()[0]
    weiterl = con.execute("SELECT COUNT(*) FROM wiki_seiten WHERE weiterleitung=? AND geloescht=0", (vn,)).fetchone()[0]
    kats = [r[0] for r in con.execute("SELECT kategorie FROM wiki_kategorien WHERE seite=? ORDER BY kategorie", (s["id"],))]
    vorl = [r[0] for r in con.execute("SELECT DISTINCT ziel FROM wiki_links WHERE von=? AND art='vorlage' ORDER BY ziel", (s["id"],))]
    zeilen = [("Angezeigter Titel", esc(vn)), ("Seitenlänge (in Bytes)", zahl(s["laenge"])), ("Seitenkennung", str(s["id"])),
              ("Namensraum", esc(M.NS_NAMEN.get(ns, ns or "Artikel"))), ("Aufrufe", zahl(s["aufrufe"])),
              ("Beobachter", zahl(beob) if beob >= 3 or ist_admin(k) else "weniger als 3"),
              ("Weiterleitungen auf diese Seite", zahl(weiterl)), ("Links auf diese Seite", f'{link("Spezial:Linkliste/" + vn, zahl(links_rein))}'),
              ("Seitenschutz", "Nur Administratoren dürfen bearbeiten" if s["schutz"] == "admin" else "Alle angemeldeten Mitglieder dürfen bearbeiten"),
              ("Erstellt von", (benutzer_html(con, erste["autor"], erste["autor_name"], kurz=True) + " am " + zeit_lang(erste["zeit"])) if erste else "–"),
              ("Letzte Bearbeitung", (benutzer_html(con, letzte["autor"], letzte["autor_name"], kurz=True) + " am " + link(vn, zeit_lang(letzte["zeit"]), version=letzte["id"])) if letzte else "–"),
              ("Bearbeitungen insgesamt", zahl(anzahl[0])), ("Verschiedene Autoren", zahl(anzahl[1])),
              ("Kategorien", ", ".join(link("Kategorie:" + c, c) for c in kats) or "–"), ("Eingebundene Vorlagen", ", ".join(link(v_) for v_ in vorl) or "–")]
    inhalt = '<table class="wk-tabelle">' + "".join(f"<tr><th style='width:36%'>{a}</th><td>{b}</td></tr>" for a, b in zeilen) + "</table>"
    return rahmen(request, k, titel_text=f"Informationen zu „{vn}“", inhalt=inhalt, reiter=reiter_html(request, k, ns, titel, "", True, s["schutz"]),
                  unter=False, noindex=True)


# ---------------------------------------------------------------- Verwaltung: Löschen, Wiederherstellen, Schützen, Zurücksetzen

async def loeschen_seite(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if not ist_admin(k):
        return rahmen(request, k, titel_text="Keine Berechtigung", unter=False, noindex=True, status=403,
                      inhalt='<div class="wk-box fehler"><p>Seiten löschen dürfen nur die Wiki-Administratoren (der Kaiser und der Kronkanzler).</p></div>')
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    links_rein = con.execute("SELECT COUNT(DISTINCT von) FROM wiki_links WHERE ziel=?", (vn,)).fetchone()[0]
    inhalt = (f'<div class="wk-box warn"><p>Du bist dabei, die Seite <b>{esc(vn)}</b> mit ihrer gesamten Versionsgeschichte zu löschen. '
              f'Gelöschte Seiten bleiben archiviert und können von Administratoren wiederhergestellt werden.</p>'
              + (f'<p>Achtung: {links_rein} Seiten verlinken oder verwenden diese Seite ({link("Spezial:Linkliste/" + vn, "Liste")}).</p>' if links_rein else "")
              + f'</div><form method="post" action="{esc(M.url(vn))}">{csrf_feld(request)}<input type="hidden" name="aktion" value="loeschen">'
              f'<label class="wk-feld"><span>Grund</span><input type="text" name="grund" maxlength="300" required value="'
              f'{"Löschantrag" if "{{Löschantrag" in text_von(con, s) else ""}"></label>'
              f'<label class="wk-haken"><input type="checkbox" name="diskussion" value="1" checked> Zugehörige Diskussionsseite ebenfalls löschen</label>'
              f'<div class="wk-knoepfe"><button class="wk-knopf gefahr" type="submit">Seite löschen</button> <a href="{esc(M.url(vn))}">Abbrechen</a></div></form>')
    return rahmen(request, k, titel_text=f"„{vn}“ löschen", inhalt=inhalt, reiter=reiter_html(request, k, ns, titel, "", True, s["schutz"]), unter=False, noindex=True)


def _loeschen(con, s, k, grund):
    vn = M.voll(s["ns"], s["titel"])
    con.execute("UPDATE wiki_seiten SET geloescht=1 WHERE id=?", (s["id"],))
    con.execute("UPDATE wiki_versionen SET archiv=1 WHERE seite=?", (s["id"],))
    con.execute("DELETE FROM wiki_links WHERE von=?", (s["id"],))
    con.execute("DELETE FROM wiki_kategorien WHERE seite=?", (s["id"],))
    con.execute("DELETE FROM wiki_fts WHERE seite=?", (s["id"],))
    con.commit()
    log(con, "loeschung", vn, k["id"], k["name"], grund)
    stand_erhoehen()


async def loeschen_post(request, k, form, ns, titel, s):
    if not ist_admin(k):
        raise web.HTTPForbidden(text="Nur Wiki-Administratoren dürfen löschen.")
    if not s:
        weiter(M.url(M.voll(ns, titel)))
    con = request.app["db"]
    grund = str(form.get("grund", "")).strip() or "ohne Angabe"
    _loeschen(con, s, k, grund)
    if form.get("diskussion"):
        d = M.diskussion_von(ns, titel)
        ds = seite(con, *d) if d and not M.ist_diskussion(ns) else None
        if ds:
            _loeschen(con, ds, k, "Zugehörige Seite gelöscht: " + grund)
    weiter(M.url(M.voll(ns, titel)))


async def wiederherstellen_post(request, k, form, ns, titel):
    if not ist_admin(k):
        raise web.HTTPForbidden(text="Nur Wiki-Administratoren dürfen wiederherstellen.")
    con = request.app["db"]
    s = seite(con, ns, titel, auch_geloescht=True)
    if not s:
        weiter(M.url(M.voll(ns, titel)))
    con.execute("UPDATE wiki_versionen SET archiv=0 WHERE seite=?", (s["id"],))
    letzte = con.execute("SELECT * FROM wiki_versionen WHERE seite=? ORDER BY id DESC LIMIT 1", (s["id"],)).fetchone()
    con.execute("UPDATE wiki_seiten SET geloescht=0, version=?, laenge=?, weiterleitung=? WHERE id=?",
                (letzte["id"], letzte["groesse"], M.weiterleitung(letzte["text"]), s["id"]))
    verknuepfungen(con, s["id"], ns, titel, letzte["text"])
    con.commit()
    log(con, "wiederherstellung", M.voll(ns, titel), k["id"], k["name"], str(form.get("grund", "")).strip())
    stand_erhoehen()
    weiter(M.url(M.voll(ns, titel)))


async def schuetzen_seite(request, ns, titel):
    con = request.app["db"]
    k = await anmeldung.konto(request)
    vn = M.voll(ns, titel)
    s = seite(con, ns, titel)
    if not ist_admin(k):
        return rahmen(request, k, titel_text="Keine Berechtigung", unter=False, noindex=True, status=403,
                      inhalt='<div class="wk-box fehler"><p>Den Seitenschutz ändern nur die Wiki-Administratoren (der Kaiser und der Kronkanzler).</p></div>')
    if not s:
        return await fehlende_seite(request, k, ns, titel)
    inhalt = (f'<form method="post" action="{esc(M.url(vn))}">{csrf_feld(request)}<input type="hidden" name="aktion" value="schuetzen">'
              f'<fieldset class="wk-box"><legend><b>Bearbeiten erlaubt für</b></legend>'
              f'<label class="wk-haken"><input type="radio" name="stufe" value=""{" checked" if not s["schutz"] else ""}> Alle angemeldeten Mitglieder</label><br>'
              f'<label class="wk-haken"><input type="radio" name="stufe" value="admin"{" checked" if s["schutz"] == "admin" else ""}> Nur Administratoren (Kaiser und Kronkanzler)</label></fieldset>'
              f'<label class="wk-feld"><span>Grund</span><input type="text" name="grund" maxlength="300"></label>'
              f'<div class="wk-knoepfe"><button class="wk-knopf haupt" type="submit">Bestätigen</button> <a href="{esc(M.url(vn))}">Abbrechen</a></div></form>')
    return rahmen(request, k, titel_text=f"Schutz von „{vn}“ ändern", inhalt=inhalt, reiter=reiter_html(request, k, ns, titel, "", True, s["schutz"]),
                  unter=False, noindex=True)


async def schuetzen_post(request, k, form, ns, titel, s):
    if not ist_admin(k):
        raise web.HTTPForbidden(text="Nur Wiki-Administratoren.")
    if s:
        stufe = "admin" if form.get("stufe") == "admin" else ""
        con = request.app["db"]
        con.execute("UPDATE wiki_seiten SET schutz=? WHERE id=?", (stufe, s["id"]))
        con.commit()
        log(con, "schutz", M.voll(ns, titel), k["id"], k["name"],
            ("geschützt: nur Administratoren" if stufe else "Schutz aufgehoben") + (f" – {str(form.get('grund', '')).strip()}" if form.get("grund") else ""))
    weiter(M.url(M.voll(ns, titel)))


async def zuruecksetzen_post(request, k, form, ns, titel, s):
    """Zurücksetzen (Rollback): alle aufeinanderfolgenden Änderungen des letzten Autors entfernen."""
    if not ist_admin(k):
        raise web.HTTPForbidden(text="Nur Wiki-Administratoren.")
    con = request.app["db"]
    if not s:
        weiter(M.url(M.voll(ns, titel)))
    letzte = version(con, s["version"])
    frueher = con.execute("SELECT * FROM wiki_versionen WHERE seite=? AND archiv=0 AND autor!=? AND id<? ORDER BY id DESC LIMIT 1",
                          (s["id"], letzte["autor"], letzte["id"])).fetchone()
    if not frueher:
        raise web.HTTPBadRequest(text="Es gibt keine frühere Version eines anderen Autors.")
    speichern(con, ns, titel, frueher["text"], k["id"], k["name"],
              f"Änderungen von [[Benutzer:{benutzer_titel(letzte['autor_name'])}|{letzte['autor_name']}]] rückgängig gemacht "
              f"und letzte Version von {frueher['autor_name']} wiederhergestellt", True)
    weiter(M.url(M.voll(ns, titel), aktion="versionen"))


# ---------------------------------------------------------------- Spezialseiten

SPEZIAL_NAMEN = {}


def spezialseite(name, *aliase, gruppe="Allgemein", liste=True):
    def deko(fn):
        for n in (name,) + aliase:
            SPEZIAL_NAMEN[n.lower().replace("_", " ")] = (name, fn, gruppe, liste)
        fn.spezial_name = name
        return fn
    return deko


async def spezial(request, titel):
    name, _, unter = titel.partition("/")
    eintrag = SPEZIAL_NAMEN.get(name.lower().replace("_", " "))
    k = await anmeldung.konto(request)
    if not eintrag:
        return rahmen(request, k, titel_text="Ungültige Spezialseite", unter=False, noindex=True, status=404,
                      inhalt=f'<div class="wk-box fehler"><p>Diese Spezialseite gibt es nicht. {link("Spezial:Spezialseiten", "Alle Spezialseiten")}</p></div>')
    if eintrag[0] != name and name.lower().replace("_", " ") != eintrag[0].lower():
        weiter(M.url("Spezial:" + eintrag[0] + (("/" + unter) if unter else "")) + (("?" + request.query_string) if request.query_string else ""))
    return await eintrag[1](request, k, unter)


async def spezial_post(request, titel):
    name, _, unter = titel.partition("/")
    n = name.lower().replace("_", " ")
    k, form = await post_pruefen(request)
    if n == "sperren":
        return await sperren_post(request, k, form)
    if n == "verschieben":
        return await verschieben_post(request, k, form, unter)
    raise web.HTTPBadRequest(text="Unbekannte Spezialseite.")


def _sp(request, k, name, inhalt, titel=None):
    return rahmen(request, k, titel_text=titel or name, inhalt=inhalt, reiter=spezial_reiter(name), unter=False, noindex=True)


def _ns_auswahl(aktuell, alle_text="alle"):
    opts = [("*", alle_text)] + [(n, M.NS_NAMEN.get(n, n) if n in ("",) else n) for n in M.NAMENSRAEUME]
    return "".join(f'<option value="{esc(w)}"{" selected" if w == aktuell else ""}>{esc(t if w else "(Artikel)")}</option>' for w, t in opts)


@spezialseite("Spezialseiten", gruppe="", liste=False)
async def sp_index(request, k, unter):
    gruppen = {}
    for n, (name, fn, gruppe, liste) in SPEZIAL_NAMEN.items():
        if liste and n == name.lower():
            gruppen.setdefault(gruppe, []).append(name)
    reihenfolge = ["Letzte Änderungen und Logbücher", "Seitenlisten", "Suche und Verlinkung", "Dateien", "Benutzer und Rechte", "Wartung", "Allgemein"]
    inhalt = '<div class="wk-spezial">' + "".join(
        f'<section><h2>{esc(g)}</h2><ul>' + "".join(f'<li>{link("Spezial:" + n, n)}</li>' for n in sorted(gruppen[g])) + "</ul></section>"
        for g in reihenfolge if g in gruppen) + "</div>"
    return _sp(request, k, "Spezialseiten", inhalt)


@spezialseite("Suche", "Search", gruppe="Suche und Verlinkung")
async def sp_suche(request, k, unter):
    con = request.app["db"]
    q = (request.query.get("suche") or unter or "").strip()
    if q and not request.query.get("volltext"):
        n = M.normalisieren(q)
        if n and (seite(con, *n) or n[0] == "Spezial"):
            weiter(M.url(M.voll(*n)))
        # ohne Rücksicht auf Groß-/Kleinschreibung
        r = con.execute("SELECT ns, titel FROM wiki_seiten WHERE geloescht=0 AND lower(titel)=lower(?) ORDER BY ns='' DESC LIMIT 1", (n[1] if n else q,)).fetchone()
        if r:
            weiter(M.url(M.voll(r["ns"], r["titel"])))
    ns_w = request.query.get("ns", "*")
    teile = [f'<form class="wk-filter" action="{esc(M.url("Spezial:Suche"))}"><input type="search" name="suche" value="{esc(q)}" style="flex:1;min-width:200px" aria-label="Suchbegriff">'
             f'<input type="hidden" name="volltext" value="1"><label>Namensraum <select name="ns">{_ns_auswahl(ns_w)}</select></label>'
             f'<button class="wk-knopf haupt" type="submit">Suchen</button></form>']
    if q:
        n = M.normalisieren(q)
        darf, _ = darf_bearbeiten(con, k)
        if n and n[0] != "Spezial" and not seite(con, *n):
            teile.append(f'<p>Erstelle die Seite „{link(M.voll(*n), M.voll(*n), "neu", aktion="bearbeiten")}“ in diesem Wiki!</p>' if darf else
                         f'<p class="wk-leise">Eine Seite „{esc(M.voll(*n))}“ gibt es noch nicht.</p>')
        woerter = re.findall(r"[\wäöüÄÖÜß]+", q)
        treffer = []
        if woerter:
            fts = " ".join('"' + w.replace('"', "") + '"' + ("*" if i == len(woerter) - 1 else "") for i, w in enumerate(woerter))
            try:
                treffer = con.execute("""SELECT f.seite, snippet(wiki_fts, 2, '\x01', '\x02', ' … ', 28) AS ausschnitt, bm25(wiki_fts, 0, 8.0, 1.0) AS rang,
                                         s.ns, s.titel, s.laenge, v.zeit, v.text FROM wiki_fts f JOIN wiki_seiten s ON s.id=f.seite JOIN wiki_versionen v ON v.id=s.version
                                         WHERE wiki_fts MATCH ? AND s.geloescht=0 AND s.weiterleitung IS NULL ORDER BY rang LIMIT 100""", (fts,)).fetchall()
            except Exception:
                treffer = []
        if ns_w != "*":
            treffer = [t for t in treffer if t["ns"] == ns_w]
        if treffer:
            teile.append(f'<p class="wk-leise wk-klein">{len(treffer)} Ergebnisse</p><ul class="wk-treffer">')
            for t in treffer[:60]:
                aus = esc(t["ausschnitt"] or "").replace("\x01", "<mark>").replace("\x02", "</mark>")
                bild = erstes_bild(con, t["text"], 120)
                titel_h = esc(M.voll(t["ns"], t["titel"]))
                for w in woerter:
                    titel_h = re.sub(f"({re.escape(esc(w))})", r"<mark>\1</mark>", titel_h, flags=re.I)
                teile.append(f'<li><div class="tb"{f" style=" + chr(34) + "background-image:url(" + chr(39) + esc(bild) + chr(39) + ")" + chr(34) if bild else ""}></div><div>'
                             f'<a class="t" href="{esc(M.url(M.voll(t["ns"], t["titel"])))}">{titel_h}</a><div class="s">{aus}</div>'
                             f'<div class="m">{zahl(t["laenge"])} Bytes · zuletzt bearbeitet {zeit(t["zeit"])}</div></div></li>')
            teile.append("</ul>")
        else:
            teile.append('<div class="wk-box"><p>Keine Ergebnisse. Prüfe die Schreibweise oder versuche es mit anderen Begriffen.</p></div>')
    return rahmen(request, k, titel_text="Suchergebnisse" if q else "Suche", inhalt="".join(teile), reiter=spezial_reiter("Suche"), unter=False, noindex=True)


def _aenderungs_zeile(con, r, mit_titel=True, beob=None):
    vn = M.voll(r["ns"], r["titel"])
    vorher_g = con.execute("SELECT groesse FROM wiki_versionen WHERE id=?", (r["vorher"],)).fetchone() if r["vorher"] else None
    marken = ('<span class="wk-markierung n" title="Neue Seite">N</span>' if not r["vorher"] else "") + \
             ('<span class="wk-markierung" title="Kleine Änderung">K</span>' if r["klein"] else "")
    return (f'<li>({link(vn, "Unterschied", unterschied=r["id"], alt="vorher") if r["vorher"] else "Unterschied"} | {link(vn, "Versionen", aktion="versionen")}) '
            f'{marken} {"<b>" + link(vn) + "</b>" if mit_titel and beob and vn in beob else link(vn) if mit_titel else ""}; {datetime.fromtimestamp(r["zeit"]):%H:%M} · '
            f'{bytes_diff(r["groesse"], vorher_g[0] if vorher_g else 0)} · {benutzer_html(con, r["autor"], r["autor_name"])} {kommentar_html(r["kommentar"], r["ns"], r["titel"])}</li>')


def _nach_tagen(con, rows, beob=None):
    teile, akt = [], None
    for r in rows:
        t = tag(r["zeit"])
        if t != akt:
            if akt:
                teile.append("</ul>")
            teile.append(f'<h3 class="wk-tag">{t}</h3><ul class="wk-liste">')
            akt = t
        teile.append(_aenderungs_zeile(con, r, beob=beob))
    if akt:
        teile.append("</ul>")
    return "".join(teile)


@spezialseite("Letzte Änderungen", "Recentchanges", "LetzteÄnderungen", gruppe="Letzte Änderungen und Logbücher")
async def sp_letzte(request, k, unter):
    con = request.app["db"]
    try:
        tage = max(1, min(90, int(request.query.get("tage", 30))))
        anzahl = max(10, min(500, int(request.query.get("anzahl", 100))))
    except ValueError:
        tage, anzahl = 30, 100
    ns_w = request.query.get("ns", "*")
    ohne_klein = request.query.get("ohne_klein") == "1"
    ohne_system = request.query.get("ohne_system", "1") == "1"
    sql = ["SELECT v.*, s.ns, s.titel FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite WHERE v.archiv=0 AND s.geloescht=0 AND v.zeit>?"]
    par = [int(time.time()) - tage * 86400]
    if ns_w != "*":
        sql.append("AND s.ns=?"); par.append(ns_w)
    if ohne_klein:
        sql.append("AND v.klein=0")
    if ohne_system:
        sql.append("AND v.autor!=?"); par.append(SYSTEM_ID)
    sql.append("ORDER BY v.id DESC LIMIT ?"); par.append(anzahl)
    rows = con.execute(" ".join(sql), par).fetchall()
    beob = {r[0] for r in con.execute("SELECT titel FROM wiki_beobachtung WHERE konto=?", (k["id"],))} if k else None
    filt = (f'<form class="wk-filter" action="{esc(M.url("Spezial:Letzte Änderungen"))}">'
            f'<label>Namensraum <select name="ns">{_ns_auswahl(ns_w)}</select></label>'
            f'<label>Zeitraum <select name="tage">' + "".join(f'<option value="{t}"{" selected" if t == tage else ""}>{t} Tage</option>' for t in (1, 3, 7, 14, 30, 90)) + "</select></label>"
            f'<label>Anzahl <select name="anzahl">' + "".join(f'<option{" selected" if a == anzahl else ""}>{a}</option>' for a in (50, 100, 250, 500)) + "</select></label>"
            f'<label class="wk-haken" style="margin:0"><input type="checkbox" name="ohne_klein" value="1"{" checked" if ohne_klein else ""}> Kleine Änderungen ausblenden</label>'
            f'<input type="hidden" name="ohne_system" value="0"><label class="wk-haken" style="margin:0"><input type="checkbox" name="ohne_system" value="1"{" checked" if ohne_system else ""}> Startinhalte ausblenden</label>'
            f'<button class="wk-knopf" type="submit">Anzeigen</button></form>')
    inhalt = (f'<p>Auf dieser Seite siehst du die letzten Änderungen im {NAME}. Beobachtete Seiten sind <b>fett</b>. '
              f'N = neue Seite, K = kleine Änderung, (±) = Größenänderung in Bytes.</p>' + filt
              + (_nach_tagen(con, rows, beob) or '<p class="wk-leise">Keine Änderungen in diesem Zeitraum.</p>'))
    return _sp(request, k, "Letzte Änderungen", inhalt)


@spezialseite("Neue Seiten", "Newpages", gruppe="Letzte Änderungen und Logbücher")
async def sp_neue(request, k, unter):
    con = request.app["db"]
    ns_w = request.query.get("ns", "")
    rows = con.execute("""SELECT v.*, s.ns, s.titel, s.laenge FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite
                          WHERE v.vorher IS NULL AND v.archiv=0 AND s.geloescht=0 AND s.weiterleitung IS NULL""" + ("" if ns_w == "*" else " AND s.ns=?")
                       + " ORDER BY v.id DESC LIMIT 200", (() if ns_w == "*" else (ns_w,))).fetchall()
    filt = f'<form class="wk-filter" action="{esc(M.url("Spezial:Neue Seiten"))}"><label>Namensraum <select name="ns">{_ns_auswahl(ns_w)}</select></label><button class="wk-knopf" type="submit">Anzeigen</button></form>'
    liste = "".join(f'<li>{zeit(r["zeit"])} · {link(M.voll(r["ns"], r["titel"]))} ({link(M.voll(r["ns"], r["titel"]), "Versionen", aktion="versionen")}) · '
                    f'{zahl(r["laenge"])} Bytes · {benutzer_html(con, r["autor"], r["autor_name"])} {kommentar_html(r["kommentar"])}</li>' for r in rows)
    return _sp(request, k, "Neue Seiten", filt + (f'<ul class="wk-liste">{liste}</ul>' if liste else '<p class="wk-leise">Keine neuen Seiten.</p>'))


@spezialseite("Neue Seite", gruppe="Seitenlisten", liste=False)
async def sp_neue_seite(request, k, unter):
    t = (request.query.get("titel") or "").strip()
    if t:
        n = M.normalisieren(t)
        if n and n[0] != "Spezial":
            weiter(M.url(M.voll(*n), aktion="bearbeiten"))
    inhalt = (f'<p>Gib den Titel des neuen Artikels ein. Prüfe vorher mit der Suche, ob es ihn schon unter anderem Namen gibt.</p>'
              f'<form class="wk-filter" action="{esc(M.url("Spezial:Neue Seite"))}"><input type="text" name="titel" required placeholder="Titel des Artikels" style="flex:1;min-width:220px" aria-label="Titel">'
              f'<button class="wk-knopf haupt" type="submit">Artikel anlegen</button></form>'
              f'<p class="wk-klein wk-leise">Tipp: Rote Links in Artikeln führen direkt zu Seiten, die noch fehlen ({link("Spezial:Gewünschte Seiten", "Gewünschte Seiten")}).</p>')
    return _sp(request, k, "Neue Seite", inhalt, "Neuen Artikel anlegen")


@spezialseite("Zufällige Seite", "Random", "Zufälliger Artikel", gruppe="Seitenlisten")
async def sp_zufall(request, k, unter):
    con = request.app["db"]
    ids = [r[0] for r in con.execute("SELECT id FROM wiki_seiten WHERE ns='' AND geloescht=0 AND weiterleitung IS NULL AND titel!=?", (HAUPTSEITE,))]
    if not ids:
        weiter(PFAD)
    r = con.execute("SELECT ns, titel FROM wiki_seiten WHERE id=?", (random.choice(ids),)).fetchone()
    weiter(M.url(M.voll(r["ns"], r["titel"])))


@spezialseite("Alle Seiten", "Allpages", gruppe="Seitenlisten")
async def sp_alle(request, k, unter):
    con = request.app["db"]
    ns_w = request.query.get("ns", "")
    if ns_w not in M.NAMENSRAEUME:
        ns_w = ""
    ab = request.query.get("ab", "")
    rows = con.execute("SELECT titel, weiterleitung FROM wiki_seiten WHERE ns=? AND geloescht=0 AND titel>=? ORDER BY titel COLLATE NOCASE LIMIT 600",
                       (ns_w, ab)).fetchall()
    gruppen = {}
    for r in rows:
        gruppen.setdefault(r["titel"][:1].upper(), []).append(r)
    filt = (f'<form class="wk-filter" action="{esc(M.url("Spezial:Alle Seiten"))}"><label>Beginnen bei <input type="text" name="ab" value="{esc(ab)}"></label>'
            f'<label>Namensraum <select name="ns">' + "".join(f'<option value="{esc(n)}"{" selected" if n == ns_w else ""}>{esc(n or "(Artikel)")}</option>' for n in M.NAMENSRAEUME)
            + '</select></label><button class="wk-knopf" type="submit">Anzeigen</button></form>')
    liste = '<div class="wk-alphabet">' + "".join(
        f'<div><h3>{esc(b)}</h3><ul>' + "".join(f'<li>{link(M.voll(ns_w, r["titel"]), r["titel"])}'
                                                f'{" <span class=wk-leise>(Weiterleitung)</span>" if r["weiterleitung"] else ""}</li>' for r in g) + "</ul></div>"
        for b, g in gruppen.items()) + "</div>"
    return _sp(request, k, "Alle Seiten", filt + (liste if rows else '<p class="wk-leise">Keine Seiten.</p>'))


@spezialseite("Kategorien", "Categories", gruppe="Seitenlisten")
async def sp_kategorien(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT kategorie, COUNT(*) n FROM wiki_kategorien k JOIN wiki_seiten s ON s.id=k.seite WHERE s.geloescht=0 "
                       "GROUP BY kategorie ORDER BY kategorie COLLATE NOCASE").fetchall()
    liste = "".join(f'<li>{link("Kategorie:" + r["kategorie"], r["kategorie"], "" if existiert(con, "Kategorie:" + r["kategorie"]) else "neu")} '
                    f'<span class="wk-leise">({r["n"]} {"Seite" if r["n"] == 1 else "Seiten"})</span></li>' for r in rows)
    return _sp(request, k, "Kategorien", f'<p>Alle Kategorien mit Seiten. Die Kategorien eines Artikels stehen am Ende des Artikels.</p><ul>{liste}</ul>')


@spezialseite("Linkliste", "Whatlinkshere", "Links auf diese Seite", gruppe="Suche und Verlinkung")
async def sp_linkliste(request, k, unter):
    con = request.app["db"]
    ziel = (unter or request.query.get("ziel", "")).strip()
    form = (f'<form class="wk-filter" action="{esc(M.url("Spezial:Linkliste"))}"><label>Seite <input type="text" name="ziel" value="{esc(ziel)}"></label>'
            f'<button class="wk-knopf" type="submit">Anzeigen</button></form>')
    if not ziel:
        return _sp(request, k, "Linkliste", form, "Links auf diese Seite")
    n = M.normalisieren(ziel)
    if not n:
        return _sp(request, k, "Linkliste", form + '<p class="fehler">Ungültiger Titel.</p>', "Links auf diese Seite")
    vn = M.voll(*n)
    rows = con.execute("""SELECT DISTINCT s.ns, s.titel, l.art, s.weiterleitung FROM wiki_links l JOIN wiki_seiten s ON s.id=l.von
                          WHERE l.ziel=? AND s.geloescht=0 ORDER BY s.ns, s.titel""", (vn,)).fetchall()
    arten = {"link": "", "vorlage": " (Vorlageneinbindung)", "datei": " (Dateilink)"}
    liste = "".join(f'<li>{link(M.voll(r["ns"], r["titel"]))}{" (Weiterleitungsseite)" if r["weiterleitung"] else arten.get(r["art"], "")}</li>' for r in rows)
    return _sp(request, k, "Linkliste", form + f'<p>Die folgenden Seiten verlinken auf {link(vn)}:</p>'
               + (f'<ul>{liste}</ul>' if liste else '<p class="wk-leise">Keine Seite verlinkt hierher.</p>'), f"Links auf „{vn}“")


@spezialseite("Gewünschte Seiten", "Wantedpages", gruppe="Wartung")
async def sp_gewuenscht(request, k, unter):
    con = request.app["db"]
    rows = con.execute("""SELECT l.ziel, COUNT(DISTINCT l.von) n FROM wiki_links l JOIN wiki_seiten q ON q.id=l.von AND q.geloescht=0
                          WHERE l.art='link' GROUP BY l.ziel ORDER BY n DESC, l.ziel LIMIT 1000""").fetchall()
    fehlend = [r for r in rows if not existiert(con, r["ziel"])][:300]
    liste = "".join(f'<li>{link(r["ziel"], r["ziel"], "neu", aktion="bearbeiten")} ({link("Spezial:Linkliste/" + r["ziel"], str(r["n"]) + " Links")})</li>' for r in fehlend)
    return _sp(request, k, "Gewünschte Seiten", '<p>Seiten, auf die verlinkt wird, die es aber noch nicht gibt – sortiert nach Anzahl der Links.</p>'
               + (f"<ol>{liste}</ol>" if liste else '<p class="wk-leise">Keine fehlenden Seiten.</p>'))


@spezialseite("Verwaiste Seiten", "Lonelypages", gruppe="Wartung")
async def sp_verwaist(request, k, unter):
    con = request.app["db"]
    rows = con.execute("""SELECT titel FROM wiki_seiten s WHERE ns='' AND geloescht=0 AND weiterleitung IS NULL AND titel!=?
                          AND NOT EXISTS (SELECT 1 FROM wiki_links l JOIN wiki_seiten q ON q.id=l.von AND q.geloescht=0 WHERE l.ziel=s.titel AND l.art='link' AND q.id!=s.id)
                          ORDER BY titel""", (HAUPTSEITE,)).fetchall()
    liste = "".join(f"<li>{link(r['titel'])}</li>" for r in rows)
    return _sp(request, k, "Verwaiste Seiten", '<p>Artikel, auf die kein anderer Artikel verlinkt.</p>' + (f"<ul>{liste}</ul>" if liste else '<p class="wk-leise">Keine.</p>'))


@spezialseite("Weiterleitungen", "Listredirects", gruppe="Seitenlisten")
async def sp_weiterleitungen(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT ns, titel, weiterleitung FROM wiki_seiten WHERE geloescht=0 AND weiterleitung IS NOT NULL ORDER BY ns, titel").fetchall()
    liste = "".join(f'<li>{link(M.voll(r["ns"], r["titel"]), klasse="", weiterleitung="nein")} → {link(r["weiterleitung"])}</li>' for r in rows)
    return _sp(request, k, "Weiterleitungen", f"<ul>{liste}</ul>" if liste else '<p class="wk-leise">Keine Weiterleitungen.</p>')


@spezialseite("Kurze Seiten", "Shortpages", gruppe="Wartung")
async def sp_kurz(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT titel, laenge FROM wiki_seiten WHERE ns='' AND geloescht=0 AND weiterleitung IS NULL ORDER BY laenge LIMIT 200").fetchall()
    liste = "".join(f'<li>{link(r["titel"])} ({zahl(r["laenge"])} Bytes)</li>' for r in rows)
    return _sp(request, k, "Kurze Seiten", '<p>Die kürzesten Artikel – Kandidaten zum Ausbauen.</p>' + f"<ol>{liste}</ol>")


@spezialseite("Geschützte Seiten", "Protectedpages", gruppe="Benutzer und Rechte")
async def sp_geschuetzt(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT ns, titel FROM wiki_seiten WHERE schutz='admin' AND geloescht=0 ORDER BY ns, titel").fetchall()
    liste = "".join(f'<li>{link(M.voll(r["ns"], r["titel"]))}</li>' for r in rows)
    return _sp(request, k, "Geschützte Seiten", '<p>Diese Seiten können nur von Wiki-Administratoren bearbeitet werden.</p>'
               + (f"<ul>{liste}</ul>" if liste else '<p class="wk-leise">Keine.</p>'))


@spezialseite("Beiträge", "Contributions", "Benutzerbeiträge", gruppe="Benutzer und Rechte")
async def sp_beitraege(request, k, unter):
    con = request.app["db"]
    kid = (unter or request.query.get("konto", "")).strip()
    if not kid and k:
        weiter(M.url("Spezial:Beiträge/" + k["id"]))
    if not kid.isdigit() and kid != SYSTEM_ID:
        r = con.execute("SELECT autor FROM wiki_versionen WHERE autor_name=? ORDER BY id DESC LIMIT 1", (kid,)).fetchone()
        if r:
            weiter(M.url("Spezial:Beiträge/" + r["autor"]))
    rows = con.execute("""SELECT v.*, s.ns, s.titel FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite
                          WHERE v.autor=? AND v.archiv=0 AND s.geloescht=0 ORDER BY v.id DESC LIMIT 500""", (kid,)).fetchall()
    name = rows[0]["autor_name"] if rows else kid
    aktuelle = {r[0] for r in con.execute("SELECT version FROM wiki_seiten")}
    liste = "".join(f'<li>{zeit(r["zeit"])} ({link(M.voll(r["ns"], r["titel"]), "Unterschied", unterschied=r["id"], alt="vorher") if r["vorher"] else "neu"} | '
                    f'{link(M.voll(r["ns"], r["titel"]), "Versionen", aktion="versionen")}) '
                    f'{"<span class=wk-markierung>K</span>" if r["klein"] else ""} {link(M.voll(r["ns"], r["titel"]))} {kommentar_html(r["kommentar"], r["ns"], r["titel"])}'
                    f'{" <b>(aktuell)</b>" if r["id"] in aktuelle else ""}</li>' for r in rows)
    kopf = f'<p>Für {benutzer_html(con, kid, name) if rows else esc(kid)} – {len(rows)} Bearbeitungen{" (die letzten 500)" if len(rows) == 500 else ""}.</p>'
    s = sperre(con, kid)
    if s:
        kopf += f'<div class="wk-box warn"><p>Dieser Benutzer ist gesperrt ({"unbegrenzt" if not s["bis"] else "bis " + zeit_lang(s["bis"])}). Grund: {esc(s["grund"])}</p></div>'
    if ist_admin(k) and rows and kid not in (SYSTEM_ID,):
        kopf += f'<p>{link("Spezial:Sperren/" + kid, "Benutzer sperren")}</p>'
    return _sp(request, k, "Beiträge", kopf + (f'<ul class="wk-liste">{liste}</ul>' if liste else '<p class="wk-leise">Keine Bearbeitungen.</p>'), f"Beiträge von {name}")


@spezialseite("Beobachtungsliste", "Watchlist", gruppe="Benutzer und Rechte")
async def sp_beobachtung(request, k, unter):
    if not k:
        raise web.HTTPFound("/anmelden/?weiter=" + quote(request.path_qs))
    con = request.app["db"]
    titel = [r[0] for r in con.execute("SELECT titel FROM wiki_beobachtung WHERE konto=? ORDER BY titel", (k["id"],))]
    if request.query.get("bearbeiten"):
        liste = "".join(f'<li>{link(t)}</li>' for t in titel)
        return _sp(request, k, "Beobachtungsliste", f'<p>Du beobachtest {len(titel)} Seiten (jeweils mit Diskussionsseite). '
                   f'Entfernen über den Stern auf der Seite.</p><ul>{liste}</ul>', "Beobachtungsliste bearbeiten")
    alle = set(titel)
    for t in titel:
        n = M.normalisieren(t)
        if n:
            d = M.diskussion_von(*n)
            if d:
                alle.add(M.voll(*d))
    rows = []
    if alle:
        platz = ",".join("?" * len(alle))
        rows = con.execute(f"""SELECT v.*, s.ns, s.titel FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite
                               WHERE v.archiv=0 AND s.geloescht=0 AND v.zeit>? AND (CASE WHEN s.ns='' THEN s.titel ELSE s.ns || ':' || s.titel END) IN ({platz})
                               ORDER BY v.id DESC LIMIT 300""", [int(time.time()) - 30 * 86400] + list(alle)).fetchall()
    inhalt = (f'<p>Änderungen der letzten 30 Tage an den {len(titel)} Seiten, die du beobachtest. '
              f'{link("Spezial:Beobachtungsliste", "Liste ansehen", bearbeiten=1)}</p>' + (_nach_tagen(con, rows) or '<p class="wk-leise">Keine Änderungen.</p>'))
    return _sp(request, k, "Beobachtungsliste", inhalt)


@spezialseite("Logbuch", "Log", "Logbücher", gruppe="Letzte Änderungen und Logbücher")
async def sp_logbuch(request, k, unter):
    con = request.app["db"]
    art = request.query.get("art") or unter or ""
    if art not in LOG_ARTEN:
        art = ""
    rows = con.execute("SELECT * FROM wiki_log" + (" WHERE art=?" if art else "") + " ORDER BY id DESC LIMIT 300", ((art,) if art else ())).fetchall()
    filt = (f'<form class="wk-filter" action="{esc(M.url("Spezial:Logbuch"))}"><label>Logbuch <select name="art"><option value="">Alle Logbücher</option>'
            + "".join(f'<option value="{a}"{" selected" if a == art else ""}>{t}</option>' for a, t in LOG_ARTEN.items()) + '</select></label><button class="wk-knopf" type="submit">Anzeigen</button></form>')
    verben = {"loeschung": "löschte", "wiederherstellung": "stellte wieder her:", "schutz": "änderte den Schutz von", "verschiebung": "verschob",
              "hochladen": "lud hoch:", "sperre": "sperrte"}
    zeilen = []
    for r in rows:
        if r["art"] == "verschiebung":
            was = f'{link(r["titel"])} nach {link(r["ziel"] or "")}'
        elif r["art"] == "sperre":
            was = esc(r["titel"])
        else:
            was = link(r["titel"])
        zeilen.append(f'<li>{zeit(r["zeit"])} · {esc(r["name"])} {verben.get(r["art"], r["art"])} {was} {kommentar_html(r["text"])}</li>')
    return _sp(request, k, "Logbuch", filt + (f'<ul class="wk-liste">{"".join(zeilen)}</ul>' if zeilen else '<p class="wk-leise">Keine Einträge.</p>'), LOG_ARTEN.get(art, "Logbücher"))


@spezialseite("Statistik", "Statistics", gruppe="Allgemein")
async def sp_statistik(request, k, unter):
    con = request.app["db"]
    w = lambda x: zahl(statistik_wert(con, x))
    aktiv = con.execute("SELECT COUNT(DISTINCT autor) FROM wiki_versionen WHERE zeit>? AND autor!=?", (int(time.time()) - 30 * 86400, SYSTEM_ID)).fetchone()[0]
    zeilen = [("Artikel", w("ANZAHLARTIKEL")), ("Seiten insgesamt (alle Namensräume)", w("ANZAHLSEITEN")), ("Hochgeladene Dateien", w("ANZAHLDATEIEN")),
              ("Bearbeitungen seit Bestehen", w("ANZAHLBEARBEITUNGEN")), ("Autoren mit Bearbeitungen", w("ANZAHLBENUTZER")),
              ("Aktive Autoren (letzte 30 Tage)", zahl(aktiv)), ("Administratoren", "2 Ämter: der Kaiser und der Kronkanzler")]
    top = con.execute("SELECT ns, titel, aufrufe FROM wiki_seiten WHERE geloescht=0 AND ns='' ORDER BY aufrufe DESC LIMIT 10").fetchall()
    inhalt = ('<table class="wk-tabelle">' + "".join(f"<tr><th style='width:50%'>{a}</th><td>{b}</td></tr>" for a, b in zeilen) + "</table>"
              + '<h2 class="wk-tag">Meistgelesene Artikel</h2><ol>' + "".join(f'<li>{link(r["titel"])} ({zahl(r["aufrufe"])} Aufrufe)</li>' for r in top) + "</ol>")
    return _sp(request, k, "Statistik", inhalt)


@spezialseite("Administratoren", "Listadmins", gruppe="Benutzer und Rechte")
async def sp_admins(request, k, unter):
    con = request.app["db"]
    leute = []
    for r in con.execute("SELECT id, name, rollen FROM konten"):
        try:
            rollen = json.loads(r["rollen"] or "[]")
        except ValueError:
            rollen = []
        if r["id"] == config.KAISER_ID:
            leute.append((r["name"], "Der Kaiser"))
        elif amt.ROLLE_KANZLER in rollen:
            leute.append((r["name"], "Der Kronkanzler"))
    inhalt = (f'<p>Wiki-Administratoren sind von Amts wegen <b>der Kaiser</b> und <b>der Kronkanzler</b>. Sie können Seiten löschen und wiederherstellen, '
              f'Seiten schützen, Bearbeitungen zurücksetzen und Benutzer sperren. Alle anderen Mitglieder können Artikel anlegen und bearbeiten.</p><ul>'
              + "".join(f'<li>{benutzer_html(con, "", n, kurz=True)} – {esc(a)}</li>' for n, a in leute) + "</ul>"
              + f'<p>Näheres: {link("Wiki:Administratoren")}</p>')
    return _sp(request, k, "Administratoren", inhalt)


@spezialseite("Gesperrte Benutzer", "Blocklist", gruppe="Benutzer und Rechte")
async def sp_gesperrte(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT * FROM wiki_sperren ORDER BY zeit DESC").fetchall()
    admin = ist_admin(k)
    zeilen = "".join(
        f'<tr><td>{zeit(r["zeit"])}</td><td>{link("Spezial:Beiträge/" + r["konto"], r["name"])}</td><td>{"unbegrenzt" if not r["bis"] else zeit(r["bis"])}</td>'
        f'<td>{esc(r["von_name"])}</td><td>{esc(r["grund"])}</td><td>'
        + (f'<form method="post" action="{esc(M.url("Spezial:Sperren"))}">{csrf_feld(request)}<input type="hidden" name="konto" value="{esc(r["konto"])}">'
           f'<input type="hidden" name="aufheben" value="1"><button class="wk-knopf" type="submit">Aufheben</button></form>' if admin else "") + "</td></tr>"
        for r in rows)
    return _sp(request, k, "Gesperrte Benutzer", '<table class="wk-tabelle"><tr><th>Seit</th><th>Benutzer</th><th>Bis</th><th>Von</th><th>Grund</th><th></th></tr>'
               + (zeilen or '<tr><td colspan="6" class="wk-leise">Niemand ist gesperrt.</td></tr>') + "</table>")


@spezialseite("Sperren", "Block", gruppe="Benutzer und Rechte")
async def sp_sperren(request, k, unter):
    if not ist_admin(k):
        return _sp(request, k, "Sperren", '<div class="wk-box fehler"><p>Benutzer sperren dürfen nur die Wiki-Administratoren (der Kaiser und der Kronkanzler).</p></div>')
    con = request.app["db"]
    autoren = con.execute("SELECT autor, autor_name FROM wiki_versionen WHERE autor!=? GROUP BY autor ORDER BY MAX(id) DESC LIMIT 400", (SYSTEM_ID,)).fetchall()
    wahl = unter or request.query.get("konto", "")
    inhalt = (f'<form method="post" action="{esc(M.url("Spezial:Sperren"))}">{csrf_feld(request)}'
              f'<label class="wk-feld"><span>Benutzer</span><select name="konto" required><option value="">– auswählen –</option>'
              + "".join(f'<option value="{esc(a["autor"])}"{" selected" if a["autor"] == wahl else ""}>{esc(a["autor_name"])} ({esc(a["autor"])})</option>' for a in autoren)
              + '</select><small>Es erscheinen alle Benutzer, die im Wiki bearbeitet haben.</small></label>'
              '<label class="wk-feld"><span>Dauer</span><select name="dauer"><option value="86400">1 Tag</option><option value="259200">3 Tage</option>'
              '<option value="604800" selected>1 Woche</option><option value="2592000">1 Monat</option><option value="0">unbegrenzt</option></select></label>'
              '<label class="wk-feld"><span>Grund</span><input type="text" name="grund" maxlength="300" required></label>'
              f'<div class="wk-knoepfe"><button class="wk-knopf gefahr" type="submit">Sperren</button> {link("Spezial:Gesperrte Benutzer", "Gesperrte Benutzer")}</div></form>')
    return _sp(request, k, "Sperren", inhalt, "Benutzer sperren")


async def sperren_post(request, k, form):
    if not ist_admin(k):
        raise web.HTTPForbidden(text="Nur Wiki-Administratoren.")
    con = request.app["db"]
    kid = str(form.get("konto", "")).strip()
    if form.get("aufheben"):
        r = con.execute("SELECT name FROM wiki_sperren WHERE konto=?", (kid,)).fetchone()
        con.execute("DELETE FROM wiki_sperren WHERE konto=?", (kid,))
        con.commit()
        if r:
            log(con, "sperre", r["name"], k["id"], k["name"], "Sperre aufgehoben")
        weiter(M.url("Spezial:Gesperrte Benutzer"))
    if not kid or kid == k["id"]:
        raise web.HTTPBadRequest(text="Ungültiger Benutzer.")
    if kid == config.KAISER_ID:
        raise web.HTTPBadRequest(text="Der Kaiser kann nicht gesperrt werden.")
    r = con.execute("SELECT autor_name FROM wiki_versionen WHERE autor=? ORDER BY id DESC LIMIT 1", (kid,)).fetchone()
    name = r["autor_name"] if r else kid
    try:
        dauer = int(form.get("dauer", 604800))
    except ValueError:
        dauer = 604800
    bis = int(time.time()) + dauer if dauer else None
    grund = str(form.get("grund", "")).strip()[:300]
    con.execute("INSERT OR REPLACE INTO wiki_sperren (konto, name, grund, bis, von, von_name, zeit) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (kid, name, grund, bis, k["id"], k["name"], int(time.time())))
    con.commit()
    log(con, "sperre", name, k["id"], k["name"], ("unbegrenzt" if not bis else "bis " + zeit(bis)) + f" – {grund}")
    weiter(M.url("Spezial:Gesperrte Benutzer"))


@spezialseite("Verschieben", "Movepage", gruppe="Seitenlisten", liste=False)
async def sp_verschieben(request, k, unter, fehler=""):
    con = request.app["db"]
    n = M.normalisieren(unter) if unter else None
    s = seite(con, *n) if n else None
    if not s:
        return _sp(request, k, "Verschieben", '<div class="wk-box fehler"><p>Bitte über „Werkzeuge → Verschieben“ auf einer bestehenden Seite aufrufen.</p></div>', "Seite verschieben")
    darf, grund = darf_bearbeiten(con, k, s["schutz"])
    if not darf:
        return _sp(request, k, "Verschieben", f'<div class="wk-box fehler"><p>{grund if grund != "anmelden" else "Bitte anmelden."}</p></div>', "Seite verschieben")
    vn = M.voll(*n)
    inhalt = ((f'<div class="wk-box fehler"><p>{fehler}</p></div>' if fehler else "")
              + f'<p>Verschiebt die Seite <b>{link(vn)}</b> samt Versionsgeschichte unter einen neuen Titel. Der alte Titel wird zur Weiterleitung. '
              f'Links auf den alten Titel funktionieren weiter.</p>'
              f'<form method="post" action="{esc(M.url("Spezial:Verschieben/" + vn))}">{csrf_feld(request)}'
              f'<label class="wk-feld"><span>Neuer Titel</span><input type="text" name="neu" value="{esc(vn)}" required></label>'
              f'<label class="wk-feld"><span>Grund</span><input type="text" name="grund" maxlength="300"></label>'
              f'<label class="wk-haken"><input type="checkbox" name="weiterleitung" value="1" checked> Weiterleitung erstellen</label>'
              f'<label class="wk-haken"><input type="checkbox" name="diskussion" value="1" checked> Diskussionsseite mitverschieben</label>'
              f'<div class="wk-knoepfe"><button class="wk-knopf haupt" type="submit">Seite verschieben</button> <a href="{esc(M.url(vn))}">Abbrechen</a></div></form>')
    return _sp(request, k, "Verschieben", inhalt, f"„{vn}“ verschieben")


def _verschieben(con, s, neu_ns, neu_t, k, grund, weiterleitung_):
    alt_vn, neu_vn = M.voll(s["ns"], s["titel"]), M.voll(neu_ns, neu_t)
    ziel = seite(con, neu_ns, neu_t, auch_geloescht=True)
    if ziel:
        if ziel["geloescht"] or (ziel["weiterleitung"] and con.execute("SELECT COUNT(*) FROM wiki_versionen WHERE seite=?", (ziel["id"],)).fetchone()[0] == 1):
            # gelöschte Seite oder einfache Weiterleitung am Ziel: Platz machen (Titel umbenennen, damit die Historie archiviert bleibt)
            con.execute("UPDATE wiki_seiten SET titel=?, geloescht=1 WHERE id=?", (f"{neu_t} (archiviert {ziel['id']})", ziel["id"]))
            con.execute("DELETE FROM wiki_links WHERE von=?", (ziel["id"],))
            con.execute("DELETE FROM wiki_fts WHERE seite=?", (ziel["id"],))
        else:
            return False
    con.execute("UPDATE wiki_seiten SET ns=?, titel=? WHERE id=?", (neu_ns, neu_t, s["id"]))
    con.execute("UPDATE wiki_beobachtung SET titel=? WHERE titel=?", (_hauptseite_von(neu_ns, neu_t), _hauptseite_von(s["ns"], s["titel"])))
    con.commit()
    text = text_von(con, seite(con, neu_ns, neu_t))
    verknuepfungen(con, s["id"], neu_ns, neu_t, text)
    con.commit()
    log(con, "verschiebung", alt_vn, k["id"], k["name"], grund, neu_vn)
    if weiterleitung_:
        speichern(con, s["ns"], s["titel"], f"#WEITERLEITUNG [[{neu_vn}]]", k["id"], k["name"], f"[[{alt_vn}]] nach [[{neu_vn}]] verschoben")
    stand_erhoehen()
    return True


async def verschieben_post(request, k, form, unter):
    con = request.app["db"]
    n = M.normalisieren(unter)
    s = seite(con, *n) if n else None
    if not s:
        raise web.HTTPNotFound(text="Seite nicht gefunden.")
    darf, _ = darf_bearbeiten(con, k, s["schutz"])
    if not darf:
        raise web.HTTPForbidden(text="Keine Berechtigung.")
    neu = M.normalisieren(str(form.get("neu", "")))
    if not neu or neu[0] == "Spezial":
        return await sp_verschieben(request, k, unter, "Ungültiger neuer Titel.")
    if neu == (s["ns"], s["titel"]):
        return await sp_verschieben(request, k, unter, "Der neue Titel ist identisch mit dem alten.")
    if (neu[0] == "Datei") != (s["ns"] == "Datei"):
        return await sp_verschieben(request, k, unter, "Dateien können nicht in andere Namensräume verschoben werden und umgekehrt.")
    grund = str(form.get("grund", "")).strip()
    if s["ns"] == "Datei":
        return await sp_verschieben(request, k, unter, "Dateien können derzeit nicht umbenannt werden. Bitte die Datei unter neuem Namen hochladen.")
    if not _verschieben(con, s, neu[0], neu[1], k, grund, bool(form.get("weiterleitung"))):
        return await sp_verschieben(request, k, unter, f"Unter „{esc(M.voll(*neu))}“ gibt es bereits eine Seite. Wähle einen anderen Titel oder bitte einen Administrator, sie zu löschen.")
    if form.get("diskussion") and not M.ist_diskussion(s["ns"]):
        d_alt, d_neu = M.diskussion_von(s["ns"], s["titel"]), M.diskussion_von(*neu)
        ds = seite(con, *d_alt)
        if ds and d_neu:
            _verschieben(con, ds, d_neu[0], d_neu[1], k, grund, bool(form.get("weiterleitung")))
    weiter(M.url(M.voll(*neu)))


# ---------------------------------------------------------------- Dateien: Hochladen und Ausliefern

@spezialseite("Hochladen", "Upload", "Datei hochladen", gruppe="Dateien")
async def sp_hochladen(request, k, unter, fehler=""):
    con = request.app["db"]
    darf, grund = darf_bearbeiten(con, k)
    if not darf:
        if grund == "anmelden":
            return _sp(request, k, "Hochladen", f'<div class="wk-box warn"><p>Zum Hochladen bitte anmelden.</p><p><a class="wk-knopf haupt" '
                       f'href="/anmelden/?weiter={esc(quote(request.path_qs))}">Mit Discord anmelden</a></p></div>', "Datei hochladen")
        return _sp(request, k, "Hochladen", f'<div class="wk-box fehler"><p>{grund}</p></div>', "Datei hochladen")
    ziel = request.query.get("ziel", "")
    inhalt = ((f'<div class="wk-box fehler"><p>{fehler}</p></div>' if fehler else "")
              + f'<div class="wk-box info"><p>Erlaubt sind Bilder (PNG, JPG, WebP, GIF) bis 12 MB. Lade nur Bilder hoch, die du selbst erstellt hast oder '
              f'verwenden darfst, und gib die Quelle an. Bilder realer Personen nur mit deren Einverständnis.</p></div>'
              f'<form method="post" action="{PFAD}_hochladen" enctype="multipart/form-data">{csrf_feld(request)}'
              f'<label class="wk-feld"><span>Datei</span><input type="file" name="datei" accept=".png,.jpg,.jpeg,.webp,.gif,image/*" required></label>'
              f'<label class="wk-feld"><span>Zielname</span><input type="text" name="ziel" value="{esc(ziel)}" placeholder="z. B. Wappen Freier Hansebund.png">'
              f'<small>Leer lassen, um den Dateinamen zu übernehmen. Die Endung wird ergänzt.</small></label>'
              f'<label class="wk-feld"><span>Beschreibung</span><textarea name="beschreibung" rows="4"></textarea></label>'
              f'<label class="wk-feld"><span>Quelle / Urheber</span><input type="text" name="quelle" placeholder="z. B. eigenes Werk, Discord-Server, Screenshot aus dem Spiel"></label>'
              f'<label class="wk-feld"><span>Kategorie (optional)</span><input type="text" name="kategorie" placeholder="z. B. Wappen"></label>'
              f'<label class="wk-haken"><input type="checkbox" name="ueberschreiben" value="1"{" checked" if request.query.get("neu") else ""}> '
              f'Vorhandene Datei gleichen Namens durch eine neue Version ersetzen</label>'
              f'<div class="wk-knoepfe"><button class="wk-knopf haupt" type="submit">Datei hochladen</button></div></form>')
    return _sp(request, k, "Hochladen", inhalt, "Datei hochladen")


def _bild_pruefen(daten):
    from PIL import Image
    with Image.open(io.BytesIO(daten)) as bild:
        bild.verify()
    with Image.open(io.BytesIO(daten)) as bild:
        fmt = (bild.format or "").lower()
        return fmt, bild.size


def datei_speichern(con, name, daten, k_id, k_name, kommentar=""):
    fmt, (w, h) = _bild_pruefen(daten)
    endung = {"jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(fmt)
    if not endung:
        raise ValueError("Dateiformat nicht erlaubt.")
    sha = hashlib.sha1(daten).hexdigest()
    speicher = f"{sha[:20]}.{endung}"
    pfad = os.path.join(DATEIEN, speicher)
    if not os.path.exists(pfad):
        with open(pfad, "wb") as fh:
            fh.write(daten)
    jetzt = int(time.time())
    mime = ENDUNGEN[endung]
    con.execute("""INSERT INTO wiki_dateien (name, speicher, mime, breite, hoehe, groesse, zeit, autor, autor_name, kommentar) VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(name) DO UPDATE SET speicher=excluded.speicher, mime=excluded.mime, breite=excluded.breite, hoehe=excluded.hoehe,
                   groesse=excluded.groesse, zeit=excluded.zeit, autor=excluded.autor, autor_name=excluded.autor_name, kommentar=excluded.kommentar""",
                (name, speicher, mime, w, h, len(daten), jetzt, k_id, k_name, kommentar[:300]))
    con.execute("""INSERT INTO wiki_datei_versionen (name, speicher, mime, breite, hoehe, groesse, zeit, autor, autor_name, kommentar)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""", (name, speicher, mime, w, h, len(daten), jetzt, k_id, k_name, kommentar[:300]))
    con.commit()
    stand_erhoehen()
    return w, h


async def hochladen_post(request):
    request._client_max_size = MAX_DATEI + 1024 * 1024
    k, form = await post_pruefen(request)
    con = request.app["db"]
    darf, grund = darf_bearbeiten(con, k)
    if not darf:
        raise web.HTTPForbidden(text="Keine Berechtigung zum Hochladen.")
    feld = form.get("datei")
    if not hasattr(feld, "file"):
        return await sp_hochladen(request, k, "", "Bitte eine Datei auswählen.")
    daten = feld.file.read(MAX_DATEI + 1)
    if len(daten) > MAX_DATEI:
        return await sp_hochladen(request, k, "", "Die Datei ist größer als 12 MB.")
    ursprung = os.path.basename(feld.filename or "bild")
    ziel = str(form.get("ziel", "")).strip() or ursprung
    ziel = re.sub(r"^(Datei|Bild|File):", "", ziel, flags=re.I).replace("/", "-").replace("\\", "-").strip()
    try:
        fmt, _ = _bild_pruefen(daten)
    except Exception:
        return await sp_hochladen(request, k, "", "Die Datei ist kein gültiges Bild (PNG, JPG, WebP oder GIF).")
    endung = {"jpeg": "jpg", "png": "png", "webp": "webp", "gif": "gif"}.get(fmt)
    if not endung:
        return await sp_hochladen(request, k, "", "Dieses Bildformat ist nicht erlaubt.")
    stamm, _, end = ziel.rpartition(".")
    if not stamm or end.lower() not in ENDUNGEN:
        ziel = ziel + "." + endung
    elif end.lower() in ("jpg", "jpeg") and endung == "jpg":
        pass
    elif end.lower() != endung:
        ziel = stamm + "." + endung
    n = M.normalisieren("Datei:" + ziel)
    if not n:
        return await sp_hochladen(request, k, "", "Ungültiger Dateiname. Nicht erlaubt sind # &lt; &gt; [ ] | { }.")
    name = n[1]
    vorhanden = datei_info(con, name)
    if vorhanden:
        if not form.get("ueberschreiben"):
            return await sp_hochladen(request, k, "", f'Eine Datei „{esc(name)}“ gibt es bereits ({link("Datei:" + name, "ansehen")}). '
                                                         f'Wähle einen anderen Namen oder setze den Haken „ersetzen“.')
        if vorhanden["autor"] != k["id"] and not ist_admin(k):
            return await sp_hochladen(request, k, "", "Fremde Dateien dürfen nur Administratoren ersetzen. Bitte lade die Datei unter einem neuen Namen hoch.")
    beschreibung = str(form.get("beschreibung", "")).strip()
    quelle = str(form.get("quelle", "")).strip()
    kategorie = str(form.get("kategorie", "")).strip()
    try:
        datei_speichern(con, name, daten, k["id"], k["name"], beschreibung[:200] or ("neue Version" if vorhanden else "hochgeladen"))
    except Exception as e:
        return await sp_hochladen(request, k, "", f"Die Datei konnte nicht gespeichert werden ({esc(str(e))}).")
    if not seite(con, "Datei", name):
        text = (f"== Beschreibung ==\n{beschreibung or 'Keine Beschreibung.'}\n\n== Quelle ==\n{quelle or 'Keine Angabe.'}\n"
                + (f"\n[[Kategorie:{kategorie}]]\n" if kategorie else ""))
        speichern(con, "Datei", name, text, k["id"], k["name"], "Datei hochgeladen")
    log(con, "hochladen", "Datei:" + name, k["id"], k["name"], "neue Version" if vorhanden else (beschreibung[:200]))
    beobachten(con, k, "Datei", name, True)
    weiter(M.url("Datei:" + name))


def _vorschaubild(quelle, ziel, breite):
    from PIL import Image
    with Image.open(quelle) as bild:
        bild.load()
        if bild.mode not in ("RGB", "RGBA"):
            bild = bild.convert("RGBA" if "transparency" in bild.info or bild.mode in ("LA", "P") else "RGB")
        hoehe = max(1, round(bild.height * breite / bild.width))
        klein = bild.resize((breite, hoehe), Image.LANCZOS)
        tmp = ziel + ".tmp"
        klein.save(tmp, "WEBP", quality=86, method=4)
        os.replace(tmp, ziel)


async def datei_ausliefern(request):
    con = request.app["db"]
    name = request.match_info["name"].replace("_", " ")
    n = M.normalisieren("Datei:" + name)
    d = datei_info(con, n[1]) if n else None
    if not d:
        raise web.HTTPNotFound(text="Datei nicht gefunden.")
    pfad = os.path.join(DATEIEN, d["speicher"])
    try:
        b = int(request.query.get("b", 0))
    except ValueError:
        b = 0
    kopf = {"Cache-Control": "public, max-age=31536000, immutable" if request.query.get("v") else "no-cache",
            "X-Content-Type-Options": "nosniff", "Content-Disposition": "inline"}
    if b and b < d["breite"] and d["mime"] != "image/gif":
        b = _breite_runden(b)
        if b < d["breite"]:
            ziel = os.path.join(CACHE_ORDNER, f"{d['speicher'].rsplit('.', 1)[0]}-{b}.webp")
            if not os.path.exists(ziel):
                await asyncio.get_running_loop().run_in_executor(None, _vorschaubild, pfad, ziel, b)
            return web.FileResponse(ziel, headers={**kopf, "Content-Type": "image/webp"})
    return web.FileResponse(pfad, headers={**kopf, "Content-Type": d["mime"]})


@spezialseite("Dateien", "Listfiles", "Dateiliste", gruppe="Dateien")
async def sp_dateien(request, k, unter):
    con = request.app["db"]
    rows = con.execute("SELECT * FROM wiki_dateien ORDER BY zeit DESC LIMIT 500").fetchall()
    galerie = "".join(f'<li><a href="{esc(M.url("Datei:" + r["name"]))}"><img src="{esc(datei_url(r["name"], 180, r["zeit"]))}" alt="" loading="lazy"></a>'
                      f'<div class="galerie-text">{esc(r["name"])}<br><span class="wk-leise">{zeit(r["zeit"])} · {esc(r["autor_name"])}</span></div></li>' for r in rows)
    return _sp(request, k, "Dateien", f'<p>{len(rows)} Dateien, die neuesten zuerst. {link("Spezial:Hochladen", "Datei hochladen")}</p>'
               + (f'<ul class="galerie">{galerie}</ul>' if galerie else ""))


# ---------------------------------------------------------------- JSON: Vorschläge, Linkvorschau

async def vorschlaege(request):
    con = request.app["db"]
    q = (request.query.get("q") or "").strip()
    if not q:
        return web.json_response([])
    n = M.normalisieren(q)
    ns, t = (n if n else ("", q))
    rows = con.execute("""SELECT s.ns, s.titel, s.weiterleitung, v.text FROM wiki_seiten s JOIN wiki_versionen v ON v.id=s.version
                          WHERE s.geloescht=0 AND s.ns=? AND s.titel LIKE ? ESCAPE '\\' ORDER BY s.weiterleitung IS NOT NULL, length(s.titel) LIMIT 8""",
                       (ns, t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")).fetchall()
    if len(rows) < 8 and ns == "":
        mehr = con.execute("""SELECT s.ns, s.titel, s.weiterleitung, v.text FROM wiki_seiten s JOIN wiki_versionen v ON v.id=s.version
                              WHERE s.geloescht=0 AND s.ns='' AND s.titel LIKE ? ESCAPE '\\' AND s.titel NOT LIKE ? ESCAPE '\\' ORDER BY length(s.titel) LIMIT ?""",
                           ("%" + t.replace("%", "\\%").replace("_", "\\_") + "%", t.replace("%", "\\%").replace("_", "\\_") + "%", 8 - len(rows))).fetchall()
        rows = list(rows) + list(mehr)
    aus, gesehen = [], set()
    for r in rows:
        vn = M.voll(r["ns"], r["titel"])
        text, bild = r["text"], None
        ziel = r["weiterleitung"]
        if ziel:
            zn = M.normalisieren(ziel.split("#")[0])
            zs = seite(con, *zn) if zn else None
            text = text_von(con, zs) if zs else ""
        if vn in gesehen:
            continue
        gesehen.add(vn)
        aus.append({"titel": vn, "url": M.url(vn), "text": (("→ " + ziel + " · ") if ziel else "") + M.einleitung(text, 110),
                    "bild": erstes_bild(con, text, 80)})
    return web.json_response(aus, headers={"Cache-Control": "no-store"})


async def vorschau_json(request):
    con = request.app["db"]
    n = M.normalisieren(request.query.get("titel", ""))
    if not n or n[0] == "Spezial":
        raise web.HTTPNotFound()
    s = seite(con, *n)
    if not s:
        raise web.HTTPNotFound()
    text = text_von(con, s)
    if s["weiterleitung"]:
        zn = M.normalisieren(s["weiterleitung"].split("#")[0])
        s2 = seite(con, *zn) if zn else None
        if s2:
            n, text = zn, text_von(con, s2)
    return web.json_response({"titel": M.voll(*n), "text": M.einleitung(text, 520), "bild": erstes_bild(con, text, 340)},
                             headers={"Cache-Control": "no-store"})


async def opensearch(request):
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/"><ShortName>{NAME}</ShortName>'
           f'<Description>{UNTERTITEL}</Description><InputEncoding>UTF-8</InputEncoding>'
           f'<Url type="text/html" template="{config.SITE_URL}{PFAD}Spezial:Suche?suche={{searchTerms}}"/></OpenSearchDescription>')
    return web.Response(text=xml, content_type="application/opensearchdescription+xml")


# ---------------------------------------------------------------- Sondervorlagen (Hauptseite, Live-Daten)

def _sv_willkommen(ctx, r, p):
    n = statistik_wert(ctx.con, "ANZAHLARTIKEL")
    return (f'<div class="hs-willkommen"><img src="{LOGO}" alt=""><div><h2>Willkommen im {NAME}</h2>'
            f'<p>der Enzyklopädie des Imperium Germanicum, an der alle Staatsbürger mitschreiben können. '
            f'Bisher gibt es <a class="hs-zahl" href="{esc(M.url("Spezial:Alle Seiten"))}">{zahl(n)} Artikel</a>.</p></div></div>'), True


def _sv_artikel_des_tages(ctx, r, p):
    con = ctx.con
    kandidaten = [x[0] for x in con.execute("""SELECT s.titel FROM wiki_kategorien k JOIN wiki_seiten s ON s.id=k.seite
                                                WHERE k.kategorie IN ('Exzellent','Lesenswert') AND s.ns='' AND s.geloescht=0 ORDER BY s.titel""")]
    if not kandidaten:
        kandidaten = [x[0] for x in con.execute("""SELECT titel FROM wiki_seiten WHERE ns='' AND geloescht=0 AND weiterleitung IS NULL AND titel!=?
                                                    AND laenge>1500 ORDER BY titel""", (HAUPTSEITE,))]
    if not kandidaten:
        return '<p class="wk-leise">Noch keine Artikel.</p>', True
    titel = p.get("1") or kandidaten[datetime.now().toordinal() % len(kandidaten)]
    s = seite(con, "", titel)
    if not s:
        return f'<p>{link(titel, klasse="neu")}</p>', True
    text = text_von(con, s)
    bild = erstes_bild(con, text, 260)
    return (f'<div class="hs-aufmacher">{f"<a href={chr(34)}{esc(M.url(titel))}{chr(34)}><img src={chr(34)}{esc(bild)}{chr(34)} alt={chr(34)}{chr(34)}></a>" if bild else ""}'
            f'<p><b>{link(titel)}</b> – {esc(M.einleitung(text, 640))}</p>'
            f'<p class="hs-mehr">{link(titel, "→ Zum Artikel")} · {link("Kategorie:Lesenswert", "Weitere lesenswerte Artikel")}</p></div>'), True


def _sv_neue_artikel(ctx, r, p):
    try:
        anzahl = max(1, min(20, int(p.get("1") or p.get("anzahl") or 6)))
    except ValueError:
        anzahl = 6
    rows = ctx.con.execute("""SELECT s.titel, v.zeit FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite WHERE v.vorher IS NULL AND s.ns=''
                              AND s.geloescht=0 AND s.weiterleitung IS NULL AND s.titel!=? ORDER BY v.id DESC LIMIT ?""", (HAUPTSEITE, anzahl)).fetchall()
    return ('<ul class="hs-liste">' + "".join(f'<li>{link(x["titel"])} <small>· {tag(x["zeit"])}</small></li>' for x in rows) + "</ul>"
            + f'<p class="hs-mehr">{link("Spezial:Neue Seiten", "→ Alle neuen Seiten")}</p>'), True


def _sv_letzte_aenderungen(ctx, r, p):
    rows = ctx.con.execute("""SELECT s.ns, s.titel, MAX(v.zeit) zeit FROM wiki_versionen v JOIN wiki_seiten s ON s.id=v.seite
                              WHERE s.geloescht=0 AND v.archiv=0 AND v.autor!=? GROUP BY s.id ORDER BY zeit DESC LIMIT 6""", (SYSTEM_ID,)).fetchall()
    if not rows:
        return f'<p class="wk-leise">Noch keine Bearbeitungen durch Autoren. Mach den Anfang!</p>', True
    return ('<ul class="hs-liste">' + "".join(f'<li>{link(M.voll(x["ns"], x["titel"]))} <small>· {zeit(x["zeit"])}</small></li>' for x in rows) + "</ul>"
            + f'<p class="hs-mehr">{link("Spezial:Letzte Änderungen", "→ Letzte Änderungen")}</p>'), True


def _sv_meldungen(ctx, r, p):
    try:
        import regierung
        ms = regierung.alle_meldungen(ctx.con)[:6]
    except Exception:
        ms = []
    if not ms:
        return '<p class="wk-leise">Zurzeit keine Meldungen der Reichsregierung.</p>', True
    return ('<ul class="hs-liste">' + "".join(
        f'<li><a class="extern-intern" href="{esc(m["url"])}">{esc(m["titel"])}</a> <small>· {esc(m["quelle"])}, {tag(m["zeit"]) if m["zeit"] else ""}</small></li>'
        for m in ms) + '</ul><p class="hs-mehr"><a href="/regierung/aktuelles/">→ Alle Meldungen der Reichsregierung</a></p>'), True


def _sv_themen(ctx, r, p):
    kacheln = []
    for kk, v in p.items():
        if kk.isdigit():
            continue
        n = M.normalisieren(kk)
        if not n:
            continue
        bild = ""
        bn = M.normalisieren("Datei:" + v.strip()) if v.strip() else None
        if bn and ctx.datei(bn[1]):
            bild = f'<img src="{esc(ctx.datei_url(bn[1], 240))}" alt="" loading="lazy">'
        kacheln.append(f'<a href="{esc(M.url(M.voll(*n)))}">{bild}<span>{esc(n[1])}</span></a>')
    return f'<div class="hs-portale">{"".join(kacheln)}</div>', True


def _karte_staaten(ctx):
    st = ctx.karte()
    staaten = st.get("staaten") or []
    gebiete = st.get("gebiete") or {}
    try:
        import karte
        bev = karte.BEV
    except Exception:
        bev = {}
    ew, anz = {}, {}
    for g, sid in gebiete.items():
        anz[sid] = anz.get(sid, 0) + 1
        if g in bev:
            ew[sid] = ew.get(sid, 0) + bev[g][0]
    return staaten, ew, anz


def _sv_teilstaatentabelle(ctx, r, p):
    staaten, ew, anz = _karte_staaten(ctx)
    zeilen = []
    for t in sorted(staaten, key=lambda x: x["name"]):
        wappen = ""
        for kand in (f"Wappen {t['name']}.png",):
            if ctx.datei(kand):
                wappen = f'<img src="{esc(ctx.datei_url(kand, 40))}" alt="" width="34" style="vertical-align:middle">'
        flagge = ""
        for kand in (f"Flagge {t['name']}.{e}" for e in ("png", "jpg", "webp", "gif")):
            if ctx.datei(kand):
                flagge = (f'<a href="{esc(M.url("Datei:" + kand))}"><img src="{esc(ctx.datei_url(kand, 60))}" alt="Flagge" width="40" '
                          'style="vertical-align:middle;border:1px solid var(--linie)"></a>')
                break
        hs = (t.get("hauptstadt") or {}).get("name", "")
        name = t["name"]
        zeilen.append(f'<tr><td style="text-align:center">{wappen}</td><td style="text-align:center">{flagge}</td><td>{r.einsetzen(r.inline("[[" + name + "]]"))}</td>'
                      f'<td>{esc(hs) or "–"}</td><td style="text-align:right">{zahl(ew.get(t["id"], 0)) if ew.get(t["id"]) else "–"}</td>'
                      f'<td style="text-align:right">{anz.get(t["id"], 0)}</td></tr>')
    gesamt = sum(ew.values())
    return ('<div class="tabelle-rahmen"><table class="wikitable sortable"><caption>Teilstaaten laut Reichskarte (Stand: aktuell)</caption>'
            '<tr><th>Wappen</th><th>Flagge</th><th>Teilstaat</th><th>Hauptstadt</th><th>Einwohner</th><th>Kreise</th></tr>' + "".join(zeilen)
            + f'</table></div><p class="wk-klein wk-leise">Einwohner nach Gebietsstand der <a href="/karte/">Reichskarte</a> (Summe: {zahl(gesamt)}). '
              'Die Tabelle aktualisiert sich selbst, wenn sich die Karte ändert.</p>'), True


def _sv_teilstaat(ctx, r, p):
    staaten, ew, anz = _karte_staaten(ctx)
    wer = (p.get("1") or "").strip()
    feld = (p.get("2") or "name").strip().lower()
    t = next((x for x in staaten if x["id"] == wer or x["name"].lower() == wer.lower()), None)
    if not t:
        return f'<span class="fehler">Teilstaat „{esc(wer)}“ nicht auf der Karte</span>', False
    werte = {"name": esc(t["name"]), "hauptstadt": esc((t.get("hauptstadt") or {}).get("name", "–")), "einwohner": zahl(ew.get(t["id"], 0)),
             "kreise": str(anz.get(t["id"], 0)), "farbe": esc(t.get("farbe", ""))}
    return werte.get(feld, '<span class="fehler">unbekanntes Feld</span>'), False


def _sv_reich(ctx, r, p):
    staaten, ew, anz = _karte_staaten(ctx)
    feld = (p.get("1") or "").strip().lower()
    werte = {"einwohner": zahl(sum(ew.values())), "teilstaaten": str(len(staaten)), "kreise": str(sum(anz.values()))}
    return werte.get(feld, '<span class="fehler">unbekanntes Feld</span>'), False


SONDERVORLAGEN = {
    "hauptseite willkommen": _sv_willkommen, "artikel des tages": _sv_artikel_des_tages, "neue artikel": _sv_neue_artikel,
    "kürzlich bearbeitet": _sv_letzte_aenderungen, "aktuelle meldungen": _sv_meldungen, "themen": _sv_themen,
    "teilstaatentabelle": _sv_teilstaatentabelle, "teilstaat": _sv_teilstaat, "reich": _sv_reich,
}


# ---------------------------------------------------------------- Routen

async def ohne_schraegstrich(request):
    weiter(PFAD)


def registrieren(app):
    einrichten(app["db"])
    try:
        import wiki_start
        wiki_start.anlegen(app["db"])
    except Exception:
        import logging
        logging.getLogger("wiki").exception("Startinhalte des Wikis konnten nicht angelegt werden")
    app.router.add_get("/wiki", ohne_schraegstrich)
    app.router.add_get(PFAD + "_vorschlaege", vorschlaege)
    app.router.add_get(PFAD + "_vorschau", vorschau_json)
    app.router.add_get(PFAD + "_opensearch.xml", opensearch)
    app.router.add_get(PFAD + "_datei/{name}", datei_ausliefern)
    app.router.add_post(PFAD + "_hochladen", hochladen_post)
    app.router.add_get(PFAD, anzeigen)
    app.router.add_post(PFAD, post_seite)
    app.router.add_get(PFAD + "{titel:.+}", anzeigen)
    app.router.add_post(PFAD + "{titel:.+}", post_seite)
