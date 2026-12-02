"""Digitale Bankkarte des Kaiserlichen Schatz- und Währungsamts (/schatzamt/bankkarte/).

Aufgebaut wie der Personalausweis (Kartenformat ID-1, Guilloche, Chip, Wappen, Vorder- und Rückseite zum Umdrehen, QR-Code zur Echtheitsprüfung,
maschinenlesbare Zone mit Prüfziffern). Adelsstände erhalten die **Goldene Karte**, alle anderen die **Standardkarte** – die Kartenart folgt den
aktuellen Discord-Rollen (Adelstitel).
- **Kartendesign** (Spalte stil, seit 28.11.2026): Reichsblau (kostenlos), Marmor, Onyx, Spiegel, Gold (nur Adelsstände) – Liste STILE mit Preis;
  Kostenpflichtige Designs bucht design_bezahlen als Gebühr vom Privatkonto an die Reichskasse (bei Ausgabe und bei jedem Wechsel, nicht bei Ersatzkarten).
  Die Karte ist minimalistisch (Wortmarke, Wappen, Chip, Name, Kartenende; hinten Nummer, Gültigkeit, Konto, QR) und trägt keinen Designnamen. Gewählt wird es auf
  /schatzamt/bankkarte/waehlen (kartenwahl.py, Karussell im Trade-Republic-Stil). Leerer stil = alter Stand → Gold bei Adel, sonst Reichsblau.
  Wer Mitglied ist und noch keine Karte hat, wird nach der Einführung dorthin geschickt und kann das Schatzamt erst danach nutzen (kartenwahl.pruefen).
- Beantragen: jedes Mitglied im Portal; dabei legt es seinen **Bank-PIN** (4–6 Ziffern) fest. Die Karte gilt 5 Jahre, je Person eine aktive Karte.
  Verlust → Karte sperren; danach kann eine Ersatzkarte (neue Nummer, neuer PIN) beantragt werden.
- PIN: wird nur als PBKDF2-Hash gespeichert. Nach 5 Fehlversuchen ist die Karte 15 Minuten gesperrt. Das Schatzamt kann den PIN zurücksetzen
  (der Inhaber legt dann einen neuen fest) und Karten sperren/freigeben (/schatzamt/amt/bankkarten/).
- **Mein Geld ist PIN-geschützt** (Middleware `pin_sperre`): Übersicht (privat), Konto & Umsätze, Überweisen, Steuern & Gebühren, Gehalt und Gewerbe
  öffnen erst nach Eingabe des PIN (20 Minuten ohne Aktivität, an die Sitzung gebunden). Die staatliche Ansicht („Staatl.“) und alle Informationsseiten
  bleiben frei. Ohne gültige Karte ist „Mein Geld“ gesperrt.
- **Ohne Karte keine Geldbewegung:** geld.buchen lehnt vom Inhaber selbst veranlasste Zahlungen (Überweisung, Steuerzahlung, Gebühr) von Privat- und
  Gewerbekonten ab, wenn er keine gültige Karte hat (karte_gueltig). Gutschriften (Gehalt, Grundpolster …) und Buchungen des Schatzamts bleiben möglich.
Tabellen: bk_karten, bk_entsperrt.
"""
import base64
import hashlib
import io
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from urllib.parse import quote, urlsplit

from aiohttp import web

import amt
import anmeldung
import config
import db
import geld
import passdruck
import qr
import schatzamt as sa

esc = amt.esc
PFAD = sa.PFAD + "bankkarte/"
PRUEF = sa.PFAD + "karte/"
GUELTIG_JAHRE = 5
ENTSPERRT_MIN = 20
MAX_VERSUCHE = 5
SPERRE_MIN = 15
BIN = "4907"   # Kartenpräfix des Imperium Germanicum

# Adelstitel (Discord-Rollen der Gruppe „Adelstitel“): Goldene Karte
ADELSROLLEN = {"1522703851579375788",   # Adelstitel (Gruppe)
               "1522703961130537080", "1522704023935909969", "1522704134602489926", "1522704469677178991", "1522704536806883348",
               "1522704631728439351", "1522704685864194298", "1522704849194582066", "1522704916794048572", "1552045497781330042",
               "1522705004727767060", "1522705104858255380", "1522705180905308191"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS bk_karten (id INTEGER PRIMARY KEY AUTOINCREMENT, konto_id TEXT NOT NULL, nummer TEXT NOT NULL UNIQUE, token TEXT NOT NULL UNIQUE,
    art TEXT NOT NULL DEFAULT 'standard', pin_hash TEXT NOT NULL DEFAULT '', pin_salt TEXT NOT NULL DEFAULT '', ausgestellt INTEGER NOT NULL,
    gueltig_bis INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'aktiv', sperrgrund TEXT NOT NULL DEFAULT '', fehlversuche INTEGER NOT NULL DEFAULT 0,
    gesperrt_bis INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS bk_karten_k ON bk_karten (konto_id, status);
CREATE TABLE IF NOT EXISTS bk_entsperrt (sitzung TEXT PRIMARY KEY, konto_id TEXT NOT NULL, bis INTEGER NOT NULL);
"""


def einrichten(con):
    con.executescript(SCHEMA)
    if "stil" not in [r[1] for r in con.execute("PRAGMA table_info(bk_karten)")]:
        con.execute("ALTER TABLE bk_karten ADD COLUMN stil TEXT NOT NULL DEFAULT ''")
    con.commit()


# ---------------------------------------------------------------- Kartendesigns
# (Schlüssel, Name, Beschreibung, nur Adel, Preis in Heller – einmalig bei Ausgabe bzw. Wechsel, geht an die Reichskasse)
STILE = [
    ("reichsblau", "Reichsblau", "Tiefes Reichsblau, schlicht und zeitlos. Die Karte des Schatzamts.", False, 0),
    ("marmor", "Marmor", "Poliertes weißes Gestein mit grauer Äderung, wie die Hallen des Schatzamts.", False, 5000),
    ("onyx", "Onyx", "Tiefschwarzer Stein mit heller Maserung und goldenem Adler.", False, 5000),
    ("spiegel", "Spiegel", "Gebürstetes Silber mit wanderndem Lichtreflex.", False, 10000),
    ("gold", "Gold", "Die Goldene Karte bleibt den Inhabern eines Adelstitels vorbehalten.", True, 15000),
]
STIL = {s[0]: s for s in STILE}
# CSS-Klasse, Guilloche-Farbe, Wappen-Datei, Chip (gold|silber)
_STIL_BILD = {"reichsblau": ("bk-standard", "#8fa4d8", "wappen_gold.png", "gold"), "gold": ("bk-gold", "#7a5a14", "wappen.png", "gold"),
              "marmor": ("bk-marmor", "#9a9ca3", "wappen.png", "silber"), "onyx": ("bk-onyx", "#7d8088", "wappen_gold.png", "gold"),
              "spiegel": ("bk-spiegel", "#8b9099", "wappen.png", "silber")}


def stil_von(karte):
    """Wirksames Design einer Karte (Gold nur, solange die Kartenart Gold ist)."""
    s = (karte["stil"] if "stil" in karte.keys() else "") if hasattr(karte, "keys") else ""
    if not s or s not in STIL:
        s = "gold" if karte["art"] == "gold" else "reichsblau"
    if s == "gold" and karte["art"] != "gold":
        s = "reichsblau"
    return s


def stil_erlaubt(stil, rollen):
    return stil in STIL and (not STIL[stil][3] or ist_adel(rollen))


def preis(stil):
    return STIL[stil][4] if stil in STIL else 0


def preis_text(stil):
    return "Kostenlos" if not preis(stil) else geld.mark(preis(stil)).replace(",00", "") + " einmalig"


def design_bezahlen(con, k, stil):
    """Bucht den Designpreis vom Privatkonto an die Reichskasse (wirft geld.Fehler bei fehlender Deckung)."""
    if not preis(stil):
        return
    p = geld.privatkonto(con, k["id"], k=k)
    geld.buchen(con, p["id"], geld.sonder(con, "reichskasse")["id"], preis(stil), "gebuehr", f"Bankkarte: Design „{STIL[stil][1]}“", k, bezug="bankkarte")


# ---------------------------------------------------------------- Karten und PIN

def ist_adel(rollen):
    return bool(set(rollen or ()) & ADELSROLLEN)


def kartenart(rollen):
    return "gold" if ist_adel(rollen) else "standard"


def karte_von(con, konto_id):
    """Aktuelle Karte (aktiv oder gesperrt) des Kontos, sonst None."""
    return con.execute("SELECT * FROM bk_karten WHERE konto_id=? AND status IN ('aktiv','gesperrt') ORDER BY id DESC LIMIT 1", (konto_id,)).fetchone()


def karte_gueltig(con, konto_id):
    """Hat das Konto eine aktive, nicht abgelaufene Karte? (Voraussetzung für jede selbst veranlasste Geldbewegung)"""
    r = karte_von(con, konto_id)
    return bool(r and r["status"] == "aktiv" and r["gueltig_bis"] > time.time())


def _luhn(ziffern):
    s = 0
    for i, c in enumerate(reversed(ziffern)):
        d = int(c) * (2 if i % 2 == 0 else 1)
        s += d - 9 if d > 9 else d
    return str((10 - s % 10) % 10)


def _neue_nummer(con):
    while True:
        rumpf = BIN + "".join(str(secrets.randbelow(10)) for _ in range(11))
        nummer = rumpf + _luhn(rumpf)
        if not con.execute("SELECT 1 FROM bk_karten WHERE nummer=?", (nummer,)).fetchone():
            return nummer


def nummer_anzeige(n):
    return " ".join(n[i:i + 4] for i in range(0, len(n), 4))


def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 200_000).hex()


def pin_fehler(pin, pin2=None):
    """Prüft einen neuen PIN (4–6 Ziffern, nicht trivial); gibt den Fehlertext oder None zurück."""
    if not re.fullmatch(r"\d{4,6}", pin or ""):
        return "Der PIN muss aus 4 bis 6 Ziffern bestehen."
    if pin2 is not None and pin != pin2:
        return "Die beiden PIN-Eingaben stimmen nicht überein."
    if len(set(pin)) == 1 or pin in ("1234", "4321", "12345", "54321", "123456", "654321", "0123", "3210"):
        return "Dieser PIN ist zu einfach. Bitte wähle eine andere Ziffernfolge."
    return None


def _pin_setzen(con, karte_id, pin):
    salt = secrets.token_hex(16)
    con.execute("UPDATE bk_karten SET pin_hash=?, pin_salt=?, fehlversuche=0, gesperrt_bis=0 WHERE id=?", (_hash(pin, salt), salt, karte_id))


def beantragen(con, k, pin, pin2, stil=""):
    """Stellt dem Mitglied eine Bankkarte aus (Kartenart nach Adelstitel). Gibt (Karte, Fehler) zurück."""
    if not k["mitglied"]:
        return None, "Eine Bankkarte können nur Mitglieder unseres Discord-Servers beantragen."
    vorh = karte_von(con, k["id"])
    if vorh and vorh["status"] == "aktiv" and vorh["gueltig_bis"] > time.time():
        return None, "Du besitzt bereits eine gültige Bankkarte."
    f = pin_fehler(pin, pin2)
    if f:
        return None, f
    if stil and not stil_erlaubt(stil, k["rollen"]):
        return None, "Dieses Kartendesign steht dir nicht zur Verfügung."
    geld.privatkonto(con, k["id"], k=k)   # Privatkonto sicherstellen
    if vorh:
        con.execute("UPDATE bk_karten SET status='ersetzt' WHERE konto_id=? AND status IN ('aktiv','gesperrt')", (k["id"],))
    jetzt = datetime.now()
    bis = int((jetzt + timedelta(days=365 * GUELTIG_JAHRE)).timestamp())
    zahlen = bool(stil) and not (vorh and vorh["stil"] == stil)
    if not stil and vorh:
        stil = vorh["stil"]   # Ersatzkarte behält das Design (ohne erneute Zahlung)
    cur = con.execute("INSERT INTO bk_karten (konto_id, nummer, token, art, ausgestellt, gueltig_bis, stil) VALUES (?,?,?,?,?,?,?)",
                      (k["id"], _neue_nummer(con), secrets.token_urlsafe(18), kartenart(k["rollen"]), int(jetzt.timestamp()), bis, stil or ""))
    _pin_setzen(con, cur.lastrowid, pin)
    if zahlen:
        try:
            design_bezahlen(con, k, stil)
        except geld.Fehler as e:
            return None, f"Das Design „{STIL[stil][1]}“ kostet {preis_text(stil)}: {e}"
    geld.protokoll(con, k, "Bankkarte ausgestellt", f'{k["name"]}: {kartenart(k["rollen"])}')
    return con.execute("SELECT * FROM bk_karten WHERE id=?", (cur.lastrowid,)).fetchone(), None


def pin_pruefen(con, karte, pin):
    """('ok'|'falsch'|'gesperrt'|'kein_pin', Rest) – zählt Fehlversuche; nach MAX_VERSUCHE Sperre für SPERRE_MIN Minuten."""
    jetzt = int(time.time())
    if karte["status"] != "aktiv":
        return "gesperrt", 0
    if karte["gesperrt_bis"] > jetzt:
        return "gesperrt", karte["gesperrt_bis"] - jetzt
    if not karte["pin_hash"]:
        return "kein_pin", 0
    if secrets.compare_digest(_hash(re.sub(r"\D", "", pin or "")[:12], karte["pin_salt"]), karte["pin_hash"]):
        con.execute("UPDATE bk_karten SET fehlversuche=0, gesperrt_bis=0 WHERE id=?", (karte["id"],))
        return "ok", 0
    n = karte["fehlversuche"] + 1
    if n >= MAX_VERSUCHE:
        con.execute("UPDATE bk_karten SET fehlversuche=0, gesperrt_bis=? WHERE id=?", (jetzt + SPERRE_MIN * 60, karte["id"]))
        try:
            import benachrichtigung
            benachrichtigung.melden(con, karte["konto_id"], "bankkarte", f"🔒 Deine Bankkarte …{karte['nummer'][-4:]} ist nach {MAX_VERSUCHE} falschen PIN-Eingaben "
                                    f"für {SPERRE_MIN} Minuten gesperrt. Warst du das nicht, ändere deine PIN im Schatzamt unter „Bankkarte & PIN“.")
        except Exception:
            pass
        return "gesperrt", SPERRE_MIN * 60
    con.execute("UPDATE bk_karten SET fehlversuche=? WHERE id=?", (n, karte["id"]))
    return "falsch", MAX_VERSUCHE - n


# ---------------------------------------------------------------- Entsperrung von „Mein Geld“ (je Sitzung)

def _sitzung(request):
    t = request.cookies.get(config.SITZUNG_COOKIE)
    return db._hash(t) if t else None


def entsperrt(con, request, k, verlaengern=True):
    s = _sitzung(request)
    if not s:
        return False
    r = con.execute("SELECT * FROM bk_entsperrt WHERE sitzung=? AND konto_id=?", (s, k["id"])).fetchone()
    jetzt = int(time.time())
    if not r or r["bis"] < jetzt:
        return False
    if verlaengern:
        con.execute("UPDATE bk_entsperrt SET bis=? WHERE sitzung=?", (jetzt + ENTSPERRT_MIN * 60, s))
    return True


def entsperren(con, request, k):
    s = _sitzung(request)
    if s:
        con.execute("INSERT OR REPLACE INTO bk_entsperrt (sitzung, konto_id, bis) VALUES (?,?,?)", (s, k["id"], int(time.time()) + ENTSPERRT_MIN * 60))
        con.execute("DELETE FROM bk_entsperrt WHERE bis<?", (int(time.time()) - 86400,))


def wieder_sperren(con, request):
    s = _sitzung(request)
    if s:
        con.execute("DELETE FROM bk_entsperrt WHERE sitzung=?", (s,))


# ---------------------------------------------------------------- Zugriffsschutz „Mein Geld“

MEIN_GELD = ("steuern", "gehalt", "gewerbe")     # immer privat
DUAL = ("", "konto", "ueberweisen")               # Staatl. frei, Privat geschützt


def braucht_pin(con, request, k):
    """Gehört die Anfrage zu „Mein Geld“ (privat)? Auszüge privater Konten brauchen den PIN auch in der dienstlichen Ansicht."""
    p = request.path
    if not p.startswith(sa.PFAD) or not k or not k["mitglied"]:
        return False
    teile = p[len(sa.PFAD):].strip("/").split("/")
    erste = teile[0]
    if erste not in MEIN_GELD + DUAL:
        return False
    if erste == "konto" and len(teile) > 1 and teile[1].isdigit():
        r = geld.konto(con, teile[1])
        if r and r["art"] in sa.PRIVATARTEN:
            return True
    if erste in DUAL:
        c = sa.modus(request, k)   # Cookie oder die im Profil gewählte Startansicht
        if c in ("staat", "rp"):
            return False
    return True


@web.middleware
async def pin_sperre(request, handler):
    if request.path.startswith(sa.PFAD) and not request.path.startswith(PFAD):
        k = await anmeldung.konto(request)
        con = request.app["db"]
        import einfuehrung
        einfuehrung.pruefen(request, con, k)   # erster Besuch im Schatzamt: zuerst „Lass uns dein Erlebnis anpassen“
        import kartenwahl
        kartenwahl.pruefen(request, con, k)    # danach: ohne Bankkarte zuerst „Wähle deine Karte“
        if k and braucht_pin(con, request, k) and not entsperrt(con, request, k):
            if request.method == "GET":
                raise web.HTTPFound(f"{PFAD}entsperren?weiter={quote(request.path_qs)}")
            raise web.HTTPSeeOther(f"{PFAD}entsperren")
    return await handler(request)


# ---------------------------------------------------------------- Kartenbild

CSS = """<style>
/* Minimalistische Karte (seit 28.11.2026): nur Wortmarke, Wappen, Chip, Name und Kartenende vorn; Nummer, Gültigkeit, Konto und QR hinten */
.bk-buehne{max-width:460px;margin:8px auto 4px;perspective:1600px}
.bk-dreher{position:relative;container-type:inline-size;width:100%;aspect-ratio:85.6/54;cursor:pointer}
.bk-innen{position:absolute;inset:0;transform-style:preserve-3d;transition:transform .8s cubic-bezier(.65,.05,.36,1)}
.bk-dreher.um .bk-innen{transform:rotateY(180deg)}
.bk-seite{position:absolute;inset:0;border-radius:4.2cqw;overflow:hidden;backface-visibility:hidden;-webkit-backface-visibility:hidden;
 box-shadow:0 1.6cqw 5cqw rgba(10,15,39,.3),inset 0 0 0 .2cqw rgba(255,255,255,.06);font-family:var(--schrift,system-ui,-apple-system,"Liberation Sans",sans-serif);
 --bk-ink:#e9edf7;--bk-w:brightness(0) invert(1);color:var(--bk-ink)}
.bk-seite.hinten{transform:rotateY(180deg)}
.bk-standard{background:radial-gradient(120% 90% at 85% 0%,rgba(120,150,230,.22),transparent 55%),linear-gradient(155deg,#1d2c57,#111c3c 58%,#0c1530)}
.bk-gold{background:linear-gradient(135deg,#f5e3a3,#ddbd6c 38%,#bc8f35 72%,#e9d08a);--bk-ink:#2b2108;--bk-w:brightness(.18) sepia(1) saturate(.9)}
.bk-marmor{background:linear-gradient(135deg,rgba(255,255,255,.55),rgba(255,255,255,.12) 45%,rgba(255,255,255,.4)),url('/schatzamt/statisch/marmor.jpg') 30% 40%/240% auto,#f1f1ef;
 --bk-ink:#1d1e22;--bk-w:brightness(0)}
.bk-onyx{background:linear-gradient(135deg,rgba(255,255,255,.06),rgba(0,0,0,.3) 50%,rgba(255,255,255,.04)),url('/schatzamt/statisch/marmor_dunkel.jpg') 60% 30%/240% auto,#0d0d0f;
 --bk-ink:#eceae4;--bk-w:none}
.bk-spiegel{background:linear-gradient(120deg,#a3a8b0 0%,#eceef2 24%,#bcc1c8 42%,#f7f8fa 56%,#aab0b8 76%,#dcdfe3 100%);--bk-ink:#1f2228;--bk-w:brightness(0)}
.bk-spiegel::after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(90deg,rgba(255,255,255,.16) 0 1px,rgba(0,0,0,.035) 1px 2px);mix-blend-mode:overlay;pointer-events:none}
.bk-marke{position:absolute;left:7cqw;top:7cqw;font-size:2.7cqw;font-weight:600;letter-spacing:.32em;line-height:1;white-space:nowrap}
.bk-wappen{position:absolute;right:6.5cqw;top:5.2cqw;height:9cqw;filter:var(--bk-w);opacity:.92}
.bk-chip{position:absolute;left:7cqw;top:21.5cqw;width:11.5cqw}
.bk-nfc{position:absolute;left:20.5cqw;top:23cqw;width:5.5cqw;opacity:.6}
.bk-name{position:absolute;left:7cqw;bottom:7cqw;font-size:3cqw;font-weight:500;letter-spacing:.08em;text-transform:uppercase;max-width:58cqw;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis;opacity:.9}
.bk-ende{position:absolute;right:7cqw;bottom:7cqw;font:500 3cqw/1 "Liberation Mono","DejaVu Sans Mono",monospace;letter-spacing:.12em;opacity:.9}
.bk-glanz{position:absolute;inset:0;pointer-events:none;mix-blend-mode:soft-light;opacity:.75;
 background:linear-gradient(115deg,transparent 28%,rgba(255,255,255,.5) 42%,rgba(255,255,255,.12) 52%,transparent 66%);background-size:260% 100%;background-position:120% 0;
 animation:bk-glanz 6s ease-in-out infinite}
.bk-spiegel .bk-glanz,.bk-onyx .bk-glanz{opacity:1;mix-blend-mode:overlay}
@keyframes bk-glanz{0%,35%{background-position:120% 0}75%,100%{background-position:-30% 0}}
/* Rückseite */
.bk-streifen{position:absolute;left:0;right:0;top:7cqw;height:10.5cqw;background:rgba(0,0,0,.82)}
.bk-nummer{position:absolute;left:7cqw;top:25cqw;font:500 4.6cqw/1 "Liberation Mono","DejaVu Sans Mono",monospace;letter-spacing:.12em;white-space:nowrap}
.bk-felder{position:absolute;left:7cqw;top:34cqw;display:flex;gap:7cqw}
.bk-felder i{display:block;font-style:normal;font-size:1.8cqw;letter-spacing:.14em;text-transform:uppercase;opacity:.6;margin-bottom:.8cqw}
.bk-felder b{display:block;font:500 2.9cqw/1 "Liberation Mono","DejaVu Sans Mono",monospace;letter-spacing:.04em}
.bk-qr{position:absolute;right:7cqw;bottom:7cqw;background:#fff;border-radius:1.2cqw;padding:.8cqw;line-height:0}
.bk-qr svg{width:12cqw!important;height:12cqw!important}
.bk-vermerk{position:absolute;left:7cqw;bottom:6.5cqw;font-size:1.5cqw;opacity:.55;max-width:50cqw;line-height:1.35}
.bk-gesperrt .bk-seite::before{content:"GESPERRT";position:absolute;z-index:5;left:50%;top:50%;transform:translate(-50%,-50%) rotate(-14deg);font:800 11cqw "Liberation Sans",Arial;
 letter-spacing:.1em;color:rgba(190,20,20,.82);border:.9cqw solid rgba(190,20,20,.82);padding:.8cqw 3cqw;border-radius:1.4cqw;background:rgba(255,255,255,.35)}
.bk-hinweis{text-align:center;color:var(--grau);font-size:13px;margin:6px 0 14px}
.bk-leiste{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:10px 0}
</style>"""


def _chip_svg(gold, silber=False):
    c1, c2 = ("#eef0f3", "#9aa0a8") if silber else ("#f2e2a6", "#b98d35")
    rand = "#5d636b" if silber else "#7a5a1a"
    n = "s" if silber else "g"
    return (f'<svg class="bk-chip" viewBox="0 0 40 30" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="chg{n}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>'
            f'<rect x="1" y="1" width="38" height="28" rx="6" fill="url(#chg{n})" stroke="{rand}" stroke-width=".6"/>'
            f'<g fill="none" stroke="{rand}" stroke-width=".6" opacity=".8"><path d="M1 11h11M28 11h11M1 19h11M28 19h11M12 1v28M28 1v28"/></g></svg>')


def _nfc_svg():
    return ('<svg class="bk-nfc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" xmlns="http://www.w3.org/2000/svg">'
            '<path d="M7 5.5a9 9 0 0 1 0 13"/><path d="M11 3.2a12.5 12.5 0 0 1 0 17.6"/><path d="M15 1a16 16 0 0 1 0 22"/></svg>')


def _mrz(karte, name):
    n = karte["nummer"]
    z1 = ("BK" + passdruck.STAAT + n + passdruck.pruefziffer(n))[:30].ljust(30, "<")
    ab = datetime.fromtimestamp(karte["gueltig_bis"]).strftime("%y%m%d")
    z2 = (ab + passdruck.pruefziffer(ab) + ("G" if karte["art"] == "gold" else "S") + "<" * 3 + passdruck._mrz_name(name, 18))[:30].ljust(30, "<")
    return z1, z2


def karte_html(karte, name, kontonr, gesperrt=False):
    """Bankkarte (Vorder- und Rückseite, Klick dreht um) als HTML. karte: bk_karten-Zeile mit aktueller Art."""
    stil = stil_von(karte)
    klasse = _STIL_BILD[stil][0]
    vorn = vorderseite(karte, name, stil)
    ab = datetime.fromtimestamp(karte["gueltig_bis"]).strftime("%m/%y")
    pruef = qr.svg(f"{config.SITE_URL}{PRUEF}{karte['token']}", 17, "#000")
    hinten = (f'<div class="bk-seite hinten {klasse}"><div class="bk-streifen"></div>'
              f'<div class="bk-nummer">{esc(nummer_anzeige(karte["nummer"]))}</div>'
              f'<div class="bk-felder"><div><i>Gültig bis</i><b>{ab}</b></div><div><i>Konto</i><b>{esc(kontonr)}</b></div></div>'
              f'<div class="bk-qr">{pruef}</div><div class="bk-vermerk">Echtheit per QR-Code prüfen. Bei Verlust sofort im Schatzamt sperren.<br>'
              f'{esc(passdruck.VERMERK.replace("Ausweisdokument", "Zahlungsmittel"))}</div><div class="bk-glanz"></div></div>')
    return (f'<div class="bk-buehne"><div class="bk-dreher{" bk-gesperrt" if gesperrt else ""}" id="bk-dreher" onclick="this.classList.toggle(\'um\')" role="img" '
            f'aria-label="Bankkarte {esc(name)}, Klick dreht die Karte um"><div class="bk-innen">{vorn}{hinten}</div></div></div>')


def vorderseite(karte, name, stil=None):
    """Nur die Vorderseite (für Karte und Kartenwahl). karte braucht nummer, art, gueltig_bis. Ohne Designnamen (Nutzervorgabe)."""
    stil = stil or stil_von(karte)
    klasse, _linie, wdatei, chip = _STIL_BILD[stil]
    ende = karte["nummer"][-4:]
    ende = ende if ende.isdigit() else "••••"
    return (f'<div class="bk-seite vorn {klasse}"><div class="bk-marke">IMPERIUM GERMANICUM</div>'
            f'<img class="bk-wappen" src="{passdruck.bild(wdatei)}" alt="">{_chip_svg(stil == "gold", chip == "silber")}{_nfc_svg()}'
            f'<div class="bk-name">{esc(name)}</div><div class="bk-ende">•••• {esc(ende)}</div><div class="bk-glanz"></div></div>')

def _karteninfo(con, karte, rollen=None):
    """(Karte mit aktueller Kartenart, Anzeigename, Kontonummer)."""
    if rollen is not None and karte["art"] != kartenart(rollen):
        con.execute("UPDATE bk_karten SET art=? WHERE id=?", (kartenart(rollen), karte["id"]))
        karte = con.execute("SELECT * FROM bk_karten WHERE id=?", (karte["id"],)).fetchone()
    name = geld.anzeigename(con, karte["konto_id"])
    p = con.execute("SELECT nummer FROM gk_konten WHERE art='privat' AND inhaber_id=?", (karte["konto_id"],)).fetchone()
    return karte, name, geld.nummer_anzeige(p["nummer"]) if p else "–"


# ---------------------------------------------------------------- Seiten

def _datum(ts):
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y")


@sa.seite("mitglied")
async def seite(request, k):
    con = request.app["db"]
    karte = karte_von(con, k["id"])
    gold = ist_adel(k["rollen"])
    c = amt.csrf_feld(request)
    if karte:
        karte, name, kontonr = _karteninfo(con, karte, k["rollen"])
        con.commit()
        gesperrt = karte["status"] != "aktiv"
        abgelaufen = karte["gueltig_bis"] <= time.time()
        status = (amt.status_marke("nein", "Gesperrt") if gesperrt else amt.status_marke("nein", "Abgelaufen") if abgelaufen else amt.status_marke("ok", "Aktiv"))
        offen = entsperrt(con, request, k, verlaengern=False)
        daten = amt.daten_tabelle([("Kartenart", "Goldene Karte (Adelsstand)" if karte["art"] == "gold" else "Standardkarte"), ("Design", STIL[stil_von(karte)][1]), ("Kartennummer", nummer_anzeige(karte["nummer"])),
                                   ("Konto", kontonr), ("Ausgestellt", _datum(karte["ausgestellt"])), ("Gültig bis", _datum(karte["gueltig_bis"])), ("Status", status)])
        pin_form = ""
        if not gesperrt and not abgelaufen:
            if karte["pin_hash"]:
                pin_form = (f'<h2>Bank-PIN ändern</h2><form class="sa-formular" method="post" action="{PFAD}pin">{c}<div class="zeilen">'
                            '<div><label for="a">Bisheriger PIN</label><input type="password" id="a" name="alt" inputmode="numeric" autocomplete="off" maxlength="6" required></div>'
                            '<div><label for="n">Neuer PIN (4–6 Ziffern)</label><input type="password" id="n" name="neu" inputmode="numeric" autocomplete="off" maxlength="6" required></div>'
                            '<div><label for="n2">Neuer PIN wiederholen</label><input type="password" id="n2" name="neu2" inputmode="numeric" autocomplete="off" maxlength="6" required></div></div>'
                            f'<div class="aktionen"><button class="btn" type="submit">{amt.ic("check")}PIN ändern</button></div></form>')
            else:
                pin_form = (f'<div class="warnung">{amt.ic("triangle-alert")} Dein PIN wurde vom Schatzamt zurückgesetzt. Lege jetzt einen neuen fest, sonst bleibt „Mein Geld“ gesperrt.</div>'
                            f'<form class="sa-formular" method="post" action="{PFAD}pin">{c}<div class="zeilen">'
                            '<div><label for="n">Neuer PIN (4–6 Ziffern)</label><input type="password" id="n" name="neu" inputmode="numeric" autocomplete="off" maxlength="6" required></div>'
                            '<div><label for="n2">PIN wiederholen</label><input type="password" id="n2" name="neu2" inputmode="numeric" autocomplete="off" maxlength="6" required></div></div>'
                            f'<div class="aktionen"><button class="btn" type="submit">{amt.ic("check")}PIN festlegen</button></div></form>')
        aktionen = ""
        if not gesperrt and not abgelaufen:
            aktionen = (f'<div class="bk-leiste"><a class="btn" href="{PFAD}waehlen?aendern=1">{amt.ic("palette")}Design ändern</a>'
                        f'<a class="btn zweit" href="{PFAD}bild?seite=vorn">{amt.ic("file-down")}Vorderseite als Bild</a>'
                        f'<a class="btn zweit" href="{PFAD}bild?seite=hinten">{amt.ic("file-down")}Rückseite als Bild</a>'
                        + (f'<form method="post" action="{PFAD}abmelden" style="display:inline">{c}<button class="btn zweit" type="submit">{amt.ic("lock")}Mein Geld jetzt sperren</button></form>' if offen else
                           f'<a class="btn" href="{PFAD}entsperren">{amt.ic("lock-open")}Mein Geld entsperren</a>')
                        + '</div>')
        ersatz = ""
        if gesperrt or abgelaufen:
            ersatz = (f'<h2>Ersatzkarte beantragen</h2><p class="az">{"Die Karte ist gesperrt" if gesperrt else "Die Karte ist abgelaufen"}'
                      f'{": " + esc(karte["sperrgrund"]) if karte["sperrgrund"] else ""}. Mit einer Ersatzkarte (neue Nummer, neuer PIN) kannst du wieder Geld bewegen.</p>'
                      + _antrag_form(c, "Ersatzkarte beantragen"))
        sperr = ""
        if not gesperrt and not abgelaufen:
            sperr = (f'<h2>Karte sperren</h2><form class="sa-leiste" method="post" action="{PFAD}sperren" onsubmit="return confirm(\'Karte wirklich sperren? Danach sind keine Geldbewegungen mehr möglich, bis du eine Ersatzkarte beantragst.\')">{c}'
                     '<div><label for="g">Grund (z. B. Verlust)</label><input type="text" id="g" name="grund" maxlength="80" value="Verlust"></div>'
                     f'<button class="btn zweit gefahr" type="submit">{amt.ic("lock")}Karte sperren</button></form>')
        inhalt = (f'<h1>{amt.ic("credit-card")} Bankkarte</h1>{amt.meldung(request)}' + CSS + karte_html(karte, name, kontonr, gesperrt or abgelaufen)
                  + '<p class="bk-hinweis">Klicke auf die Karte, um sie umzudrehen.</p>' + aktionen + '<h2>Kartendaten</h2>' + daten
                  + pin_form + ersatz + sperr
                  + '<p class="sa-hinweis">Der Bank-PIN öffnet „Mein Geld“ (Konto, Überweisen, Steuern, Gehalt, Gewerbe). Ohne gültige Karte sind keine Geldbewegungen möglich.</p>')
    elif not request.query.get("m"):
        raise web.HTTPFound(PFAD + "waehlen")   # erste Karte: Design wählen (kartenwahl.py)
    else:
        inhalt = (f'<h1>{amt.ic("credit-card")} Bankkarte</h1>{amt.meldung(request)}'
                  '<p class="az">Die digitale Bankkarte ist dein Zugang zu „Mein Geld“: Ohne Karte sind keine Geldbewegungen möglich. Du beantragst sie hier beim Schatzamt und legst dabei deinen Bank-PIN fest.</p>'
                  f'<div class="sa-erkl"><b>Welche Karte erhalte ich?</b><ol><li><b>Goldene Karte</b> für Adelsstände (Inhaber eines Adelstitels).</li><li><b>Standardkarte</b> für alle anderen.</li>'
                  '<li>Die Karte gilt fünf Jahre, ist im Aufbau dem Personalausweis nachempfunden und lässt sich über den QR-Code auf Echtheit prüfen.</li></ol></div>'
                  + CSS + f'<div class="bk-vorschau">{_vorschau(k, gold)}</div>'
                  + (f'<p class="az">Deine Karte wird <b>{"golden" if gold else "eine Standardkarte"}</b>.</p>')
                  + '<h2>Karte beantragen</h2>' + _antrag_form(c, "Bankkarte beantragen"))
    return sa.ant(request, k, "Bankkarte", "sa-bankkarte", inhalt)


def _antrag_form(c, text):
    return (f'<form class="sa-formular" method="post" action="{PFAD}beantragen">{c}<div class="zeilen">'
            '<div><label for="p1">Bank-PIN festlegen (4–6 Ziffern)</label><input type="password" id="p1" name="pin" inputmode="numeric" autocomplete="new-password" maxlength="6" required></div>'
            '<div><label for="p2">PIN wiederholen</label><input type="password" id="p2" name="pin2" inputmode="numeric" autocomplete="new-password" maxlength="6" required></div></div>'
            '<p class="sa-hinweis">Merke dir den PIN gut: Er wird verschlüsselt gespeichert und kann nicht angezeigt werden. Das Schatzamt kann ihn nur zurücksetzen.</p>'
            f'<div class="aktionen"><button class="btn" type="submit">{amt.ic("check")}{esc(text)}</button></div></form>')


def _vorschau(k, gold):
    muster = {"nummer": "4907 •••• •••• ••••", "art": "gold" if gold else "standard", "gueltig_bis": int((datetime.now() + timedelta(days=365 * GUELTIG_JAHRE)).timestamp()),
              "token": "vorschau"}
    karte = dict(muster)
    return karte_html(karte, k["name"], "IG•• •••• •••• ••••")


async def beantragen_post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    karte, fehler = beantragen(con, k, str(form.get("pin", "")), str(form.get("pin2", "")))
    if fehler:
        con.rollback()
        sa.weiter(PFAD, fehler, True)
    entsperren(con, request, k)   # frisch Beantragte kommen direkt in „Mein Geld“
    con.commit()
    sa.weiter(PFAD, f'Bankkarte {"Gold" if karte["art"] == "gold" else "Standard"} ausgestellt. „Mein Geld“ ist jetzt entsperrt.')


async def pin_post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    karte = karte_von(con, k["id"])
    if not karte or karte["status"] != "aktiv":
        sa.weiter(PFAD, "Keine aktive Karte.", True)
    f = pin_fehler(str(form.get("neu", "")), str(form.get("neu2", "")))
    if f:
        sa.weiter(PFAD, f, True)
    if karte["pin_hash"]:
        res, rest = pin_pruefen(con, karte, str(form.get("alt", "")))
        con.commit()
        if res != "ok":
            sa.weiter(PFAD, "Der bisherige PIN ist falsch." if res == "falsch" else f"Die Karte ist vorübergehend gesperrt ({max(1, rest // 60)} Min.).", True)
    _pin_setzen(con, karte["id"], str(form.get("neu")))
    geld.protokoll(con, k, "Bank-PIN geändert", k["name"])
    con.commit()
    sa.weiter(PFAD, "PIN gespeichert.")


async def sperren_post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    karte = karte_von(con, k["id"])
    if karte and karte["status"] == "aktiv":
        grund = sa._f(form, "grund", 80) or "Gesperrt vom Inhaber"
        con.execute("UPDATE bk_karten SET status='gesperrt', sperrgrund=? WHERE id=?", (grund, karte["id"]))
        wieder_sperren(con, request)
        geld.protokoll(con, k, "Bankkarte gesperrt", f'{k["name"]}: {grund}')
        con.commit()
    sa.weiter(PFAD, "Karte gesperrt. Beantrage eine Ersatzkarte, um wieder Geld zu bewegen.")


async def abmelden_post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    await sa.formular(request)
    wieder_sperren(request.app["db"], request)
    request.app["db"].commit()
    sa.weiter(PFAD, "„Mein Geld“ ist wieder gesperrt.")


def _sicherer_weg(weiter):
    u = urlsplit(weiter or "")
    pfad = u.path if u.path.startswith(sa.PFAD) and not u.path.startswith(PFAD) else sa.PFAD
    return pfad + ("?" + u.query if u.query and pfad != sa.PFAD else "")


@sa.seite("mitglied")
async def entsperren_seite(request, k):
    con = request.app["db"]
    weiter = _sicherer_weg(request.query.get("weiter", ""))
    karte = karte_von(con, k["id"])
    if karte and karte["status"] == "aktiv" and karte["gueltig_bis"] > time.time() and karte["pin_hash"]:
        if entsperrt(con, request, k, verlaengern=False):
            raise web.HTTPFound(weiter)
        inhalt = (f'<h1>{amt.ic("lock")} Mein Geld</h1>{amt.meldung(request)}'
                  '<p class="az">Gib deinen Bank-PIN ein, um „Mein Geld“ zu öffnen (Konto, Überweisen, Steuern, Gehalt, Gewerbe).</p>'
                  f'<form class="sa-formular" method="post" action="{PFAD}entsperren" style="max-width:360px">{amt.csrf_feld(request)}<input type="hidden" name="weiter" value="{esc(weiter)}">'
                  '<div><label for="p">Bank-PIN</label><input type="password" id="p" name="pin" inputmode="numeric" autocomplete="off" maxlength="6" required autofocus '
                  'style="font-size:22px;letter-spacing:.4em;text-align:center"></div>'
                  f'<div class="aktionen"><button class="btn" type="submit">{amt.ic("lock-open")}Entsperren</button><a class="btn zweit" href="{PFAD}">Zur Bankkarte</a></div></form>')
    elif karte and karte["status"] == "aktiv" and karte["gueltig_bis"] > time.time():   # PIN zurückgesetzt
        inhalt = (f'<h1>{amt.ic("lock")} Mein Geld</h1><div class="warnung">{amt.ic("triangle-alert")} Dein PIN wurde zurückgesetzt. Lege unter „Bankkarte“ einen neuen fest.</div>'
                  f'<p><a class="btn" href="{PFAD}">Zur Bankkarte</a></p>')
    else:
        grund = ("Deine Bankkarte ist gesperrt oder abgelaufen." if karte else "Du hast noch keine Bankkarte.")
        inhalt = (f'<h1>{amt.ic("lock")} Mein Geld</h1><div class="warnung">{amt.ic("triangle-alert")} {grund} Ohne gültige Karte ist „Mein Geld“ gesperrt und es sind keine Geldbewegungen möglich.</div>'
                  f'<p><a class="btn" href="{PFAD}">{amt.ic("credit-card")}{"Ersatzkarte beantragen" if karte else "Bankkarte beantragen"}</a></p>')
    return sa.ant(request, k, "Mein Geld", "sa-bankkarte", inhalt)


async def entsperren_post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    weiter = _sicherer_weg(str(form.get("weiter", "")))
    karte = karte_von(con, k["id"])
    ziel = f"{PFAD}entsperren?weiter={quote(weiter)}"
    if not karte:
        sa.weiter(ziel, "Du hast noch keine Bankkarte.", True)
    res, rest = pin_pruefen(con, karte, str(form.get("pin", "")))
    con.commit()
    if res == "ok":
        entsperren(con, request, k)
        con.commit()
        raise web.HTTPSeeOther(weiter)
    sa.weiter(ziel, {"falsch": f"Falscher PIN. Noch {rest} Versuch(e).", "gesperrt": f"Zu viele Fehlversuche bzw. Karte gesperrt – bitte in {max(1, rest // 60)} Min. erneut versuchen.",
                     "kein_pin": "Für diese Karte ist kein PIN gesetzt. Bitte unter „Bankkarte“ einen festlegen."}[res], True)


# ---------------------------------------------------------------- Bild und Prüfseite

async def bild(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    con = request.app["db"]
    karte = karte_von(con, k["id"])
    if not karte or karte["status"] != "aktiv":
        raise web.HTTPNotFound(text="Keine aktive Karte.")
    karte, name, kontonr = _karteninfo(con, karte, k["rollen"])
    hinten = request.query.get("seite") == "hinten"
    from playwright.async_api import async_playwright
    import bild as bildmod  # noqa: F401  (setzt PLAYWRIGHT_BROWSERS_PATH)
    kh = karte_html(karte, name, kontonr)
    if hinten:
        kh = kh.replace('class="bk-dreher', 'class="bk-dreher um', 1)
    html = ('<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;background:transparent;font-family:"Liberation Sans",Arial,sans-serif}'
            '.bk-innen{transition:none!important}.bk-glanz{animation:none!important}.bk-seite{box-shadow:none!important}</style>' + CSS
            + f'</head><body><div style="width:856px">{kh}</div></body></html>')
    for datei in ("marmor_dunkel.jpg", "marmor.jpg"):   # Playwright lädt keine relativen Pfade
        pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "statisch", datei)
        html = html.replace(f"/schatzamt/statisch/{datei}", "data:image/jpeg;base64," + base64.b64encode(open(pfad, "rb").read()).decode())
    async with amt._pdf_sperre:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            try:
                pg = await b.new_page(viewport={"width": 900, "height": 600}, device_scale_factor=2)
                await pg.set_content(html)
                await pg.wait_for_timeout(150)
                png = await pg.locator("#bk-dreher").screenshot(omit_background=True)
            finally:
                await b.close()
    return web.Response(body=png, content_type="image/png",
                        headers={"Content-Disposition": f'attachment; filename="bankkarte-{"rueckseite" if hinten else "vorderseite"}.png"', "Cache-Control": "no-store"})


async def pruefen(request):
    """Öffentliche Echtheitsprüfung (QR-Code): zeigt Gültigkeit, Inhaber und Kartenart, keine Konto- oder Kartennummer."""
    con = request.app["db"]
    karte = con.execute("SELECT * FROM bk_karten WHERE token=?", (request.match_info["token"],)).fetchone()
    if karte:
        jetzt = time.time()
        zustand = ("ungueltig", "Gesperrt") if karte["status"] == "gesperrt" else ("ungueltig", "Ersetzt") if karte["status"] == "ersetzt" else \
                  ("ungueltig", "Abgelaufen") if karte["gueltig_bis"] <= jetzt else ("gueltig", "Gültig")
        name = geld.anzeigename(con, karte["konto_id"])
        zeilen = (f'<dl><dt>Karteninhaber</dt><dd>{esc(name)}</dd><dt>Kartenart</dt><dd>{"Goldene Karte (Adelsstand)" if karte["art"] == "gold" else "Standardkarte"}</dd>'
                  f'<dt>Karte endet auf</dt><dd>•••• {esc(karte["nummer"][-4:])}</dd><dt>Gültig bis</dt><dd>{_datum(karte["gueltig_bis"])}</dd>'
                  f'<dt>Ausgestellt von</dt><dd>Kaiserliches Schatz- und Währungsamt</dd></dl>')
    else:
        zustand, zeilen = ("ungueltig", "Unbekannt"), "<p>Zu diesem Code gibt es keine Bankkarte.</p>"
    farbe = "#1d6b34" if zustand[0] == "gueltig" else "#9b1c1c"
    text = (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">'
            f'<title>Bankkarte prüfen – Imperium Germanicum</title><style>body{{margin:0;font:16px/1.5 system-ui,sans-serif;background:#f5f6f8;color:#16171a}}main{{max-width:460px;margin:8vh auto;background:#fff;'
            f'border:1px solid #e3e4e8;border-radius:14px;padding:26px 28px}}h1{{font-size:20px;margin:0 0 4px}}.s{{display:inline-block;margin:10px 0 14px;padding:4px 14px;border-radius:999px;'
            f'font-weight:700;color:#fff;background:{farbe}}}dl{{display:grid;grid-template-columns:auto 1fr;gap:6px 16px;margin:0}}dt{{color:#6b6f76}}dd{{margin:0;font-weight:600}}'
            f'small{{display:block;margin-top:18px;color:#6b6f76}}</style></head><body><main><h1>Bankkarte prüfen</h1><div class="s">{zustand[1]}</div>{zeilen}'
            f'<small>Rollenspieldokument des Imperium Germanicum · Kaiserliches Schatz- und Währungsamt</small></main></body></html>')
    return web.Response(text=text, content_type="text/html", headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- Verwaltung (Schatzamt)

@sa.seite("beamter")
async def verwaltung(request, k):
    con = request.app["db"]
    c = amt.csrf_feld(request)
    q = " ".join(request.query.get("q", "").split())[:40]
    rows = con.execute("SELECT * FROM bk_karten WHERE status IN ('aktiv','gesperrt') ORDER BY id DESC").fetchall()
    zeilen = []
    for r in rows:
        name = geld.anzeigename(con, r["konto_id"])
        if q and q.lower() not in name.lower() and q not in r["nummer"]:
            continue
        status = ("Gesperrt" if r["status"] == "gesperrt" else "Abgelaufen" if r["gueltig_bis"] <= time.time() else "Aktiv")
        akt = (f'<form method="post" action="{PFAD}verwalten" style="display:inline">{c}<input type="hidden" name="id" value="{r["id"]}">'
               + (f'<button class="btn zweit klein" name="aktion" value="freigeben" type="submit">Freigeben</button> ' if r["status"] == "gesperrt" else
                  f'<button class="btn zweit klein gefahr" name="aktion" value="sperren" type="submit">Sperren</button> ')
               + f'<button class="btn zweit klein" name="aktion" value="pin" type="submit" onclick="return confirm(\'PIN zurücksetzen? Der Inhaber legt danach einen neuen fest.\')">PIN zurücksetzen</button></form>')
        zeilen.append((esc(name), "Gold" if r["art"] == "gold" else "Standard", f'<span class="sa-nr">…{esc(r["nummer"][-4:])}</span>', _datum(r["ausgestellt"]),
                       amt.status_marke("ok" if status == "Aktiv" else "nein", status) + ("" if r["pin_hash"] else " " + amt.status_marke("warn", "PIN offen")), akt))
    ohne = con.execute("SELECT COUNT(*) FROM gk_konten WHERE art='privat' AND inhaber_id NOT IN (SELECT konto_id FROM bk_karten WHERE status='aktiv')").fetchone()[0]
    inhalt = (f'<h1>{amt.ic("credit-card")} Bankkarten</h1>{amt.meldung(request)}'
              f'<div class="kennzahlen"><div><b>{sum(1 for r in rows if r["status"] == "aktiv")}</b>Aktive Karten</div><div><b>{sum(1 for r in rows if r["art"] == "gold" and r["status"] == "aktiv")}</b>davon Gold</div>'
              f'<div><b>{sum(1 for r in rows if r["status"] == "gesperrt")}</b>Gesperrt</div><div><b>{ohne}</b>Privatkonten ohne Karte</div></div>'
              f'<form class="sa-leiste" method="get"><div><label for="q">Name oder Kartenende</label><input type="search" id="q" name="q" value="{esc(q)}"></div>'
              f'<button class="btn zweit" type="submit">{amt.ic("search")}Suchen</button></form>'
              + amt.tabelle(["Inhaber", "Art", "Karte", "Ausgestellt", "Status", ""], zeilen, "Keine Karten.")
              + '<p class="sa-hinweis">Ohne gültige Karte sind für den Inhaber keine Geldbewegungen möglich. Zurückgesetzte PINs legt der Inhaber unter „Bankkarte“ neu fest.</p>')
    return sa.ant(request, k, "Bankkarten", "sa-amt-bankkarten", inhalt)


async def verwalten_post(request):
    k = await anmeldung.konto(request)
    if not geld.ist_beamter(k):
        raise web.HTTPForbidden()
    form = await sa.formular(request)
    con = request.app["db"]
    r = con.execute("SELECT * FROM bk_karten WHERE id=?", (int(form["id"]),)).fetchone() if str(form.get("id", "")).isdigit() else None
    if not r:
        raise web.HTTPNotFound()
    aktion = form.get("aktion")
    name = geld.anzeigename(con, r["konto_id"])
    if aktion == "sperren":
        con.execute("UPDATE bk_karten SET status='gesperrt', sperrgrund='Gesperrt durch das Schatzamt' WHERE id=?", (r["id"],))
        text = "gesperrt"
    elif aktion == "freigeben":
        con.execute("UPDATE bk_karten SET status='aktiv', sperrgrund='', fehlversuche=0, gesperrt_bis=0 WHERE id=?", (r["id"],))
        text = "freigegeben"
    elif aktion == "pin":
        con.execute("UPDATE bk_karten SET pin_hash='', pin_salt='', fehlversuche=0, gesperrt_bis=0 WHERE id=?", (r["id"],))
        con.execute("DELETE FROM bk_entsperrt WHERE konto_id=?", (r["konto_id"],))
        text = "PIN zurückgesetzt"
    else:
        raise web.HTTPBadRequest()
    geld.protokoll(con, k, "Bankkarte " + text, f'{name} (…{r["nummer"][-4:]})')
    con.commit()
    sa.weiter(f"{sa.PFAD}amt/bankkarten/", f"Karte von {name}: {text}.")


def registrieren(app):
    einrichten(app["db"])
    amt.ICONS.setdefault("credit-card", '<rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/>')
    amt.ICONS.setdefault("lock-open", '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/>')
    r = app.router
    r.add_get(PFAD, seite)
    r.add_post(PFAD + "beantragen", beantragen_post)
    r.add_post(PFAD + "pin", pin_post)
    r.add_post(PFAD + "sperren", sperren_post)
    r.add_post(PFAD + "abmelden", abmelden_post)
    r.add_get(PFAD + "entsperren", entsperren_seite)
    r.add_post(PFAD + "entsperren", entsperren_post)
    r.add_get(PFAD + "bild", bild)
    r.add_post(PFAD + "verwalten", verwalten_post)
    r.add_get(sa.PFAD + "amt/bankkarten/", verwaltung)
    r.add_get(PRUEF + "{token}", pruefen)
