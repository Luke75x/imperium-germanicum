"""Wikitext → HTML für das Imperium-Wiki (Teilmenge der MediaWiki-Syntax, sicher für fremde Eingaben).

Unterstützt: == Überschriften == (mit Inhaltsverzeichnis und Abschnittsbearbeitung), '''fett''', ''kursiv'', [[Links|Text]] (rote Links),
[[Kategorie:…]], [[Datei:…|mini|rechts|250px|Text]], [https://… Text], [/pfad Text] (eigene Website), Listen (* # ; :), Tabellen ({| … |}),
<ref>/<references/>, <gallery>, <blockquote>, <nowiki>, <pre>, ----, Vorlagen {{Name|a|b=c}} (eingebaut: Infoboxen, Hinweise, Navigationsleisten;
sonst Seiten im Namensraum Vorlage mit {{{1}}}/{{{name|vorgabe}}}), Parserfunktionen #if/#ifeq/#switch, Zauberwörter.

Alles wird zuerst HTML-maskiert; nur ausdrücklich erlaubte Tags ohne Attribute werden wieder freigegeben. Erzeugtes HTML wandert als Platzhalter
(\\x00n\\x00) durch die weiteren Schritte, damit spätere Regeln es nicht mehr verändern.
"""
import html
import re
from datetime import datetime
from urllib.parse import quote

# ---------------------------------------------------------------- Titel und Namensräume

NAMENSRAEUME = ["", "Diskussion", "Benutzer", "Benutzer Diskussion", "Wiki", "Wiki Diskussion", "Datei", "Datei Diskussion",
                "Vorlage", "Vorlage Diskussion", "Hilfe", "Hilfe Diskussion", "Kategorie", "Kategorie Diskussion", "Portal", "Portal Diskussion"]
NS_NAMEN = {"": "Artikel", "Diskussion": "Diskussion", "Benutzer": "Benutzer", "Wiki": "Projektseite", "Datei": "Datei", "Vorlage": "Vorlage",
            "Hilfe": "Hilfeseite", "Kategorie": "Kategorie", "Portal": "Portal"}
ALIAS = {"bild": "Datei", "file": "Datei", "image": "Datei", "category": "Kategorie", "template": "Vorlage", "user": "Benutzer",
         "talk": "Diskussion", "help": "Hilfe", "special": "Spezial", "spezial": "Spezial", "imperium-wiki": "Wiki", "project": "Wiki"}
_NS_KLEIN = {n.lower(): n for n in NAMENSRAEUME if n}
UNGUELTIG = re.compile(r"[#<>\[\]|{}\x00-\x1f]")


def normalisieren(titel):
    """'imperium_germanicum' → ('', 'Imperium Germanicum'); 'kategorie:teilstaat' → ('Kategorie', 'Teilstaat'). Ungültig → None."""
    t = re.sub(r"[\s_]+", " ", html.unescape(str(titel or ""))).strip().lstrip(":").strip()
    if not t:
        return None
    ns = ""
    if ":" in t:
        vor, rest = t.split(":", 1)
        v = vor.strip().lower()
        if v in _NS_KLEIN or v in ALIAS:
            ns = _NS_KLEIN.get(v) or ALIAS[v]
            t = rest.strip()
    if UNGUELTIG.search(t) or len(t) > 200 or (not t and ns != "Spezial"):
        return None
    if t.startswith("_") or t in (".", ".."):
        return None
    t = t[:1].upper() + t[1:]
    return ns, t


def voll(ns, titel):
    return f"{ns}:{titel}" if ns else titel


def url(vollname, **params):
    u = "/wiki/" + quote(vollname.replace(" ", "_"), safe=":/(),'!*-._~")
    if params:
        u += "?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items() if v is not None)
    return u


def diskussion_von(ns, titel):
    """Seite ↔ Diskussionsseite."""
    if ns == "Spezial":
        return None
    if ns == "":
        return ("Diskussion", titel)
    if ns == "Diskussion":
        return ("", titel)
    if ns.endswith(" Diskussion"):
        return (ns[:-len(" Diskussion")], titel)
    return (ns + " Diskussion", titel)


def ist_diskussion(ns):
    return ns == "Diskussion" or ns.endswith(" Diskussion")


def anker(text):
    a = re.sub(r"\s+", "_", text.strip())
    return a or "Abschnitt"


esc = html.escape


# ---------------------------------------------------------------- Hilfen

def _klammer_ende(text, start, auf="{{", zu="}}"):
    """Index hinter der passenden schließenden Klammer zu text[start:start+2] == auf, sonst -1."""
    tiefe, i, n = 0, start, len(text)
    while i < n:
        if text.startswith(auf, i):
            tiefe += 1
            i += 2
        elif text.startswith(zu, i):
            tiefe -= 1
            i += 2
            if tiefe == 0:
                return i
        else:
            i += 1
    return -1


def teilen(inhalt):
    """Vorlagenparameter an | der obersten Ebene teilen (nicht in [[…]] oder {{…}})."""
    teile, tiefe_e, tiefe_g, akt, i = [], 0, 0, [], 0
    while i < len(inhalt):
        z2 = inhalt[i:i + 2]
        if z2 == "[[":
            tiefe_e += 1; akt.append(z2); i += 2; continue
        if z2 == "]]" and tiefe_e:
            tiefe_e -= 1; akt.append(z2); i += 2; continue
        if z2 == "{{":
            tiefe_g += 1; akt.append(z2); i += 2; continue
        if z2 == "}}" and tiefe_g:
            tiefe_g -= 1; akt.append(z2); i += 2; continue
        c = inhalt[i]
        if c == "|" and not tiefe_e and not tiefe_g:
            teile.append("".join(akt)); akt = []
        else:
            akt.append(c)
        i += 1
    teile.append("".join(akt))
    return teile


def parameter(teile):
    """['a', 'x = y', 'b'] → {'1': 'a', 'x': 'y', '2': 'b'} (Reihenfolge bleibt erhalten)."""
    p, n = {}, 0
    for t in teile:
        m = re.match(r"^\s*([^=\[\]{}|]+?)\s*=(.*)$", t, re.S)
        if m:
            p[m.group(1).strip()] = m.group(2).strip()
        else:
            n += 1
            p[str(n)] = t.strip()
    return p


def schluessel(k):
    k = k.strip().lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[\s\-]+", "_", k)


def klartext(text):
    """Grob den Lesetext aus Wikitext ziehen (Suche, Kurzbeschreibungen)."""
    t = re.sub(r"<!--.*?-->", "", text or "", flags=re.S)
    t = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", t, flags=re.S | re.I)
    for _ in range(4):
        t = re.sub(r"\{\{[^{}]*\}\}", " ", t)
    t = re.sub(r"\{\|.*?\|\}", " ", t, flags=re.S)
    t = re.sub(r"\[\[(?:Datei|Bild|File|Kategorie|Category):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", " ", t, flags=re.I)
    t = re.sub(r"\[\[([^\]|]*\|)?([^\]]*)\]\]", r"\2", t)
    t = re.sub(r"\[(?:https?://|/)\S*\s([^\]]*)\]", r"\1", t)
    t = re.sub(r"'{2,}", "", t)
    t = re.sub(r"^=+\s*(.*?)\s*=+\s*$", r"\1", t, flags=re.M)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"__[A-ZÄÖÜ]+__", "", t)
    t = re.sub(r"^[*#:;]+\s*", "", t, flags=re.M)
    return re.sub(r"[ \t]+", " ", t).strip()


def einleitung(text, n=320):
    """Erster echter Absatz als Kurztext."""
    for absatz in re.split(r"\n\s*\n", klartext(text)):
        a = absatz.strip().replace("\n", " ")
        if len(a) > 40 and not a.startswith(("|", "!", "{")):
            return a if len(a) <= n else a[:n].rsplit(" ", 1)[0] + " …"
    return ""


def weiterleitung(text):
    m = re.match(r"^\s*#(?:WEITERLEITUNG|REDIRECT)\s*:?\s*\[\[([^\]|]+)(?:\|[^\]]*)?\]\]", text or "", re.I)
    return m.group(1).strip() if m else None


# ---------------------------------------------------------------- Abschnitte (für die Abschnittsbearbeitung)

UEBERSCHRIFT = re.compile(r"^(={1,6})[ \t]*(.+?)[ \t]*\1[ \t]*$", re.M)


def _ueberschriften(text):
    """Überschriften außerhalb von <nowiki>/<pre>/Kommentaren: [(start, ende, ebene, titel)]."""
    maske = re.sub(r"<!--.*?-->|<nowiki>.*?</nowiki>|<pre>.*?</pre>",
                   lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S | re.I)
    return [(m.start(), m.end(), len(m.group(1)), m.group(2)) for m in UEBERSCHRIFT.finditer(maske)]


def abschnitt_bereich(text, nr):
    """(start, ende, titel) des Abschnitts nr (0 = Einleitung), inklusive Unterabschnitte."""
    h = _ueberschriften(text)
    if nr == 0:
        return 0, (h[0][0] if h else len(text)), ""
    if nr < 1 or nr > len(h):
        return None
    s, _e, ebene, titel = h[nr - 1]
    ende = len(text)
    for s2, _e2, eb2, _t2 in h[nr:]:
        if eb2 <= ebene:
            ende = s2
            break
    return s, ende, titel


def abschnitt_lesen(text, nr):
    b = abschnitt_bereich(text, nr)
    return None if b is None else text[b[0]:b[1]].strip("\n")


def abschnitt_ersetzen(text, nr, neu):
    b = abschnitt_bereich(text, nr)
    if b is None:
        return None
    vor, nach = text[:b[0]], text[b[1]:]
    neu = neu.strip("\n")
    teile = [vor.rstrip("\n"), neu, nach.lstrip("\n")]
    if not teile[0]:
        return (neu + ("\n\n" + teile[2] if teile[2] else "")).strip("\n") + "\n"
    return (teile[0] + "\n\n" + neu + ("\n\n" + teile[2] if teile[2] else "")).strip("\n") + "\n"


# ---------------------------------------------------------------- Signaturen (vor dem Speichern)

def signaturen(text, name, jetzt=None):
    jetzt = jetzt or datetime.now()
    zeit = jetzt.strftime("%H:%M, %d.%m.%Y")
    benutzer = f"[[Benutzer:{name}|{name}]]"
    disk = f"([[Benutzer Diskussion:{name}|Diskussion]])"
    teile = re.split(r"(<nowiki>.*?</nowiki>|<pre>.*?</pre>)", text, flags=re.S | re.I)
    for i in range(0, len(teile), 2):
        t = teile[i]
        t = t.replace("~~~~~", zeit).replace("~~~~", f"{benutzer} {disk} {zeit}").replace("~~~", benutzer)
        teile[i] = t
    return "".join(teile)


# ---------------------------------------------------------------- Eingebaute Vorlagen: Infoboxen

def _bild_wert(r, wert, breite, rahmenlos=True):
    """Bildfeld einer Infobox: 'Datei:x.png', 'x.png' oder schon [[Datei:…]]."""
    w = wert.strip()
    if not w:
        return ""
    if "[[" in w:
        return r.inline_block(w)
    m = re.match(r"^(?:(?:Datei|Bild|File):)?\s*(.+?)\s*$", w, re.I)
    return r.bild_html(m.group(1), {"breite": breite, "art": "rahmenlos" if rahmenlos else "", "ausrichtung": "zentriert"}, "", block=False)


INFOBOXEN = {
    "staat": {
        "kopf": "amtlicher_name", "unter": "name", "bilder": [("flagge", "Flagge"), ("wappen", "Wappen")],
        "felder": [("wahlspruch", "Wahlspruch"), ("amtssprache", "Amtssprache"), ("hauptstadt", "Hauptstadt"), ("staatsform", "Staatsform"),
                   ("regierungssystem", "Regierungssystem"), ("verfassung", "Verfassung"), ("staatsoberhaupt", "Staatsoberhaupt"),
                   ("regierungschef", "Regierungschef"), ("legislative", "Legislative"), ("senat", "Senat"), ("judikative", "Oberstes Gericht"),
                   ("flaeche", "Fläche"), ("einwohner", "Einwohnerzahl"), ("dichte", "Bevölkerungsdichte"), ("bip", "Bruttoinlandsprodukt"),
                   ("bip_pro_kopf", "BIP je Einwohner"), ("hdi", "Index der menschlichen Entwicklung"), ("waehrung", "Währung"),
                   ("gruendung", "Gründung"), ("teilstaaten", "Gliederung"), ("hymne", "Nationalhymne"), ("feiertag", "Nationalfeiertag"),
                   ("zeitzone", "Zeitzone"), ("kfz", "Kfz-Kennzeichen"), ("tld", "Internet-TLD"), ("vorwahl", "Telefonvorwahl")],
        "karte": ("karte", "karte_text"),
    },
    "teilstaat": {
        "kopf": "name", "unter": "art", "bilder": [("flagge", "Flagge"), ("wappen", "Wappen")],
        "felder": [("wahlspruch", "Wahlspruch"), ("hauptstadt", "Hauptstadt"), ("staatsform", "Staatsform"), ("oberhaupt", "Oberhaupt"),
                   ("titel", "Titel des Oberhaupts"), ("kurwuerde", "Kurwürde"), ("reichstag", "Vertretung im Reichstag"),
                   ("flaeche", "Fläche"), ("einwohner", "Einwohner"), ("dichte", "Bevölkerungsdichte"), ("gruendung", "Gründung"),
                   ("beitritt", "Teil des Reiches seit"), ("waehrung", "Währung"), ("kennung", "Kennung")],
        "karte": ("karte", "karte_text"),
    },
    "person": {
        "kopf": "name", "bild": ("bild", "bildtext"),
        "felder": [("titel", "Titel"), ("amt", "Amt"), ("amtszeit", "Amtszeit"), ("vorgaenger", "Vorgänger"), ("nachfolger", "Nachfolger"),
                   ("geboren", "Geboren"), ("gestorben", "Gestorben"), ("haus", "Haus"), ("teilstaat", "Teilstaat"), ("fraktion", "Fraktion"),
                   ("ehepartner", "Ehepartner"), ("kinder", "Kinder"), ("religion", "Religion"), ("wahlspruch", "Wahlspruch"),
                   ("auszeichnungen", "Auszeichnungen")],
    },
    "organisation": {
        "kopf": "name", "bild": ("logo", "logotext"), "bild2": ("bild", "bildtext"),
        "felder": [("art", "Art"), ("gewalt", "Gewalt"), ("rechtsgrundlage", "Rechtsgrundlage"), ("sitz", "Sitz"), ("leitung", "Leitung"),
                   ("stellvertretung", "Stellvertretung"), ("mitglieder", "Mitglieder"), ("amtszeit", "Amtszeit"), ("aufsicht", "Aufsicht"),
                   ("uebergeordnet", "Übergeordnet"), ("gruendung", "Gründung"), ("mitarbeiter", "Bedienstete"), ("haushalt", "Haushalt"),
                   ("website", "Website")],
    },
    "ort": {
        "kopf": "name", "unter": "art", "bilder": [("wappen", "Wappen")], "bild": ("bild", "bildtext"),
        "felder": [("teilstaat", "Teilstaat"), ("status", "Status"), ("einwohner", "Einwohner"), ("flaeche", "Fläche"), ("hoehe", "Höhe"),
                   ("oberhaupt", "Oberhaupt"), ("gruendung", "Gründung"), ("sehenswuerdigkeiten", "Sehenswürdigkeiten")],
        "karte": ("karte", "karte_text"),
    },
    "gebaeude": {
        "kopf": "name", "bild": ("bild", "bildtext"),
        "felder": [("ort", "Ort"), ("nutzung", "Nutzung"), ("bauherr", "Bauherr"), ("baujahr", "Baujahr"), ("architekt", "Architekt"),
                   ("stil", "Baustil"), ("eigentuemer", "Eigentümer")],
    },
    "einheit": {
        "kopf": "name", "bild": ("bild", "bildtext"),
        "felder": [("teilstreitkraft", "Teilstreitkraft"), ("art", "Art"), ("staerke", "Stärke"), ("unterstellung", "Unterstellung"),
                   ("standort", "Standort"), ("kommandeur", "Kommandeur"), ("wahlspruch", "Wahlspruch"), ("gruendung", "Aufgestellt")],
    },
    "waehrung": {
        "kopf": "name", "bild": ("bild", "bildtext"),
        "felder": [("land", "Land"), ("unterteilung", "Unterteilung"), ("kuerzel", "Kürzel"), ("kurs", "Wechselkurs"),
                   ("ausgabe", "Ausgegeben von"), ("einfuehrung", "Einführung")],
    },
    "ereignis": {
        "kopf": "name", "bild": ("bild", "bildtext"),
        "felder": [("datum", "Datum"), ("ort", "Ort"), ("ursache", "Ursache"), ("teilnehmer", "Beteiligte"), ("ergebnis", "Ergebnis"),
                   ("folgen", "Folgen")],
    },
}
INFOBOX_NAMEN = {"infobox staat": "staat", "infobox teilstaat": "teilstaat", "infobox person": "person", "infobox herrscher": "person",
                 "infobox organisation": "organisation", "infobox behörde": "organisation", "infobox organ": "organisation",
                 "infobox institution": "organisation", "infobox ort": "ort", "infobox stadt": "ort", "infobox gebäude": "gebaeude",
                 "infobox einheit": "einheit", "infobox militär": "einheit", "infobox währung": "waehrung", "infobox ereignis": "ereignis",
                 "infobox": None}
_SONDERFELDER = {"name", "amtlicher_name", "titel", "art", "bild", "bildtext", "logo", "logotext", "karte", "karte_text", "flagge", "wappen",
                 "farbe", "breite"}


def infobox(r, art, p):
    q = {schluessel(k): v for k, v in p.items() if not k.isdigit()}
    d = INFOBOXEN.get(art) or {"kopf": "titel", "bild": ("bild", "bildtext"), "felder": []}
    kopf = q.get(d.get("kopf", "titel")) or q.get("name") or q.get("titel") or r.seitentitel
    teile = [f'<table class="infobox infobox-{esc(art or "allgemein")}"><caption class="ib-kopf">{r.inline(kopf)}']
    if d.get("unter") and q.get(d["unter"]) and q.get(d["unter"]) != kopf:
        teile.append(f'<span class="ib-unter">{r.inline(q[d["unter"]])}</span>')
    teile.append("</caption><tbody>")
    if d.get("bilder"):
        zellen = [(lbl, q.get(k, "")) for k, lbl in d["bilder"] if q.get(k, "").strip()]
        if zellen:
            breite = 120 if len(zellen) > 1 else 200
            teile.append('<tr><td colspan="2" class="ib-bilder"><div class="ib-bilderreihe">' + "".join(
                f'<figure class="ib-{"flagge" if lbl == "Flagge" else "zeichen"}">{_bild_wert(r, w, breite)}<figcaption>{esc(lbl)}</figcaption></figure>' for lbl, w in zellen) + "</div></td></tr>")
    for schl in ("bild", "bild2"):
        if d.get(schl):
            b, bt = d[schl]
            if q.get(b, "").strip():
                teile.append(f'<tr><td colspan="2" class="ib-bild ib-{b}">{_bild_wert(r, q[b], 250 if schl == "bild" else 230)}'
                             f'{f"<div class=ib-bildtext>{r.inline(q[bt])}</div>" if q.get(bt) else ""}</td></tr>')
    bekannt = set(_SONDERFELDER)
    for k, lbl in d["felder"]:
        bekannt.add(k)
        if q.get(k, "").strip():
            teile.append(f'<tr><th scope="row">{esc(lbl)}</th><td>{r.inline_block(q[k])}</td></tr>')
    # alle weiteren Felder in der Reihenfolge der Eingabe; „abschnittN“/„kopfN“ = Zwischenüberschrift
    for k_roh, v in p.items():
        k = schluessel(k_roh)
        if k_roh.isdigit() or k in bekannt or not v.strip():
            continue
        if re.match(r"^(abschnitt|kopf|ueberschrift)\d*$", k):
            teile.append(f'<tr><th colspan="2" class="ib-abschnitt">{r.inline(v)}</th></tr>')
        else:
            lbl = k_roh.strip().replace("_", " ")
            teile.append(f'<tr><th scope="row">{esc(lbl[:1].upper() + lbl[1:])}</th><td>{r.inline_block(v)}</td></tr>')
    if d.get("karte") and q.get(d["karte"][0], "").strip():
        k, kt = d["karte"]
        teile.append(f'<tr><td colspan="2" class="ib-karte">{_bild_wert(r, q[k], 260)}'
                     f'{f"<div class=ib-bildtext>{r.inline(q[kt])}</div>" if q.get(kt) else ""}</td></tr>')
    teile.append("</tbody></table>")
    return "".join(teile)


# ---------------------------------------------------------------- Eingebaute Vorlagen: übrige

BAUSTEINE = {
    "lückenhaft": ("hinweis", "Dieser Artikel oder Abschnitt ist lückenhaft.", "Wiki:Lückenhaft"),
    "belege fehlen": ("hinweis", "Diesem Artikel fehlen Belege. Hilf mit, ihn mit Einzelnachweisen zu ergänzen.", "Wiki:Belege fehlen"),
    "überarbeiten": ("hinweis", "Dieser Artikel sollte überarbeitet werden.", "Wiki:Überarbeiten"),
    "veraltet": ("hinweis", "Die Angaben in diesem Artikel sind möglicherweise nicht mehr aktuell.", "Wiki:Veraltet"),
    "baustelle": ("baustelle", "Dieser Artikel wird gerade umfassend bearbeitet. Bitte vorerst nur kleine Änderungen vornehmen.", "Wiki:Baustelle"),
    "löschantrag": ("loeschen", "Für diese Seite wurde die Löschung beantragt.", "Wiki:Löschkandidat"),
    "ooc": ("ooc", "Dieser Abschnitt beschreibt Spielregeln außerhalb des Rollenspiels (OOC).", None),
    "begriffsklärung": ("bkl", "Dies ist eine Begriffsklärungsseite zur Unterscheidung mehrerer mit demselben Wort bezeichneter Begriffe.",
                        "Begriffsklärung"),
}


def _hatnote(r, inhalt):
    return f'<div class="hatnote"><span class="hatnote-zeichen" aria-hidden="true">→</span> {inhalt}</div>'


def _seiten_liste(r, werte):
    links = [r.inline(f"[[{w}]]") for w in werte if w.strip()]
    if len(links) <= 1:
        return "".join(links)
    return ", ".join(links[:-1]) + " und " + links[-1]


def eingebaut(r, name, p):
    """HTML einer eingebauten Vorlage oder None."""
    n = name.strip().lower()
    nummern = [p[k] for k in sorted((k for k in p if k.isdigit()), key=int)]
    if n in INFOBOX_NAMEN:
        return infobox(r, INFOBOX_NAMEN[n], p), True
    if n == "hauptartikel":
        return _hatnote(r, ("Hauptartikel: " if len(nummern) < 2 else "Hauptartikel: ") + _seiten_liste(r, nummern)), True
    if n == "siehe auch":
        return _hatnote(r, "Siehe auch: " + _seiten_liste(r, nummern)), True
    if n in ("dieser artikel", "begriffsklärungshinweis", "hinweis oben"):
        text = nummern[0] if nummern else "Dieser Artikel behandelt das Thema dieser Seite."
        return f'<div class="hatnote hatnote-kursiv">{r.inline(text)}</div>', True
    if n == "zitat":
        text = p.get("text") or (nummern[0] if nummern else "")
        autor = p.get("autor") or (nummern[1] if len(nummern) > 1 else "")
        quelle = p.get("quelle") or (nummern[2] if len(nummern) > 2 else "")
        fuss = " – ".join(x for x in (r.inline(autor) if autor else "", r.inline(quelle) if quelle else "") if x)
        return (f'<blockquote class="zitat"><p>{r.inline_block(text)}</p>'
                f'{f"<footer>{fuss}</footer>" if fuss else ""}</blockquote>'), True
    if n in BAUSTEINE:
        art, text, kat = BAUSTEINE[n]
        if kat:
            r.kategorien.setdefault(kat, "")
        zus = f" <span class=baustein-grund>{r.inline(nummern[0])}</span>" if nummern and nummern[0] else ""
        return f'<div class="baustein baustein-{art}" role="note"><b>{esc(text)}</b>{zus}</div>', True
    if n == "navigationsleiste":
        titel = p.get("titel") or (nummern[0] if nummern else "Navigation")
        inhalt = p.get("inhalt") or (nummern[1] if len(nummern) > 1 else "")
        return (f'<details class="navleiste" open><summary>{r.inline(titel)}</summary>'
                f'<div class="navleiste-inhalt">{r.inline_block(inhalt)}</div></details>'), True
    if n in ("charta",):
        abschnitt = (nummern[0] if nummern else "").strip()
        para = (nummern[1] if len(nummern) > 1 else "").strip()
        ziel = "/informationen/imperiale-charta/" + (f"#abschnitt-{quote(abschnitt.lower())}" if abschnitt else "")
        text = "Imperiale Charta" + (f", Abschnitt {abschnitt}" if abschnitt else "") + (f" § {para}" if para else "")
        return f'<a class="extern-intern" href="{esc(ziel)}">{esc(text)}</a>', False
    if n in ("einzelnachweise", "references", "reflist"):
        return r.referenzen_html(), True
    if n in ("hauptseite kasten", "kasten"):
        titel = p.get("titel") or (nummern[0] if nummern else "")
        inhalt = p.get("inhalt") or (nummern[1] if len(nummern) > 1 else "")
        farbe = schluessel(p.get("farbe", "")) if p.get("farbe") else ""
        return (f'<section class="hs-kasten{" hs-" + esc(farbe) if farbe else ""}">'
                f'{f"<h2 class=hs-kopf>{r.inline(titel)}</h2>" if titel else ""}<div class="hs-inhalt">{r.inline_block(inhalt)}</div></section>'), True
    if n in ("spalten", "zwei spalten"):
        return ('<div class="hs-spalten">' + "".join(f'<div class="hs-spalte">{r.inline_block(s)}</div>' for s in nummern) + "</div>"), True
    if r.ctx and hasattr(r.ctx, "sondervorlage"):
        erg = r.ctx.sondervorlage(r, n, p)
        if erg is not None:
            return erg
    return None


def eingebaut_namen():
    return sorted(set(list(INFOBOX_NAMEN) + ["hauptartikel", "siehe auch", "dieser artikel", "zitat", "navigationsleiste", "charta",
                                               "einzelnachweise", "kasten", "spalten"] + list(BAUSTEINE)))


# ---------------------------------------------------------------- Renderer

ERLAUBTE_TAGS = ("b", "i", "u", "s", "del", "ins", "small", "big", "sub", "sup", "code", "kbd", "var", "mark", "q", "cite", "abbr", "tt")
BLOCK_TAGS = {"center"}


class Ergebnis:
    def __init__(self):
        self.html = ""
        self.inhalt = []        # [(ebene, nummer, text, anker, abschnitt)]
        self.kategorien = {}    # Name → Sortierschlüssel
        self.links = set()      # volle Titel
        self.vorlagen = set()
        self.dateien = set()
        self.notoc = False


class Renderer:
    def __init__(self, ctx, seitentitel="", ns="", vorlagen_tiefe=0):
        self.ctx = ctx
        self.seitentitel = seitentitel
        self.ns = ns
        self.marken = []
        self.block_marken = set()
        self.refs = []          # [(nummer, name, html)]
        self.ref_namen = {}
        self.ref_aufrufe = {}
        self.refs_ausgegeben = False
        self.kategorien = {}
        self.links, self.vorlagen, self.dateien = set(), set(), set()
        self.ueberschriften = []
        self.anker_vergeben = {}
        self.expansionen = 0
        self.notoc = False
        self.toc_erzwingen = False
        self.abschnitt_nr = 0
        self.vorlagen_tiefe = vorlagen_tiefe
        self.extern_nr = 0

    # ------------- Platzhalter
    def marke(self, html_, block=False):
        self.marken.append(html_)
        m = f"\x00{len(self.marken) - 1}\x00"
        if block:
            self.block_marken.add(m)
        return m

    def einsetzen(self, text):
        for _ in range(12):
            neu = re.sub(r"\x00(\d+)\x00", lambda m: self.marken[int(m.group(1))], text)
            if neu == text:
                break
            text = neu
        return text

    # ------------- Haupteinstieg
    def render(self, text):
        text = (text or "").replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
        text = self._schuetzen(text)
        text = self._zauberwoerter(text)
        text = self.expandieren(text, 0)
        text = self._refs(text)
        text = self._bilder(text)
        text = self._sonderbloecke(text)
        html_ = self._bloecke(text, oberste=True)
        if self.refs and not self.refs_ausgegeben:
            anker_ = self._anker_frei("Einzelnachweise")
            self.ueberschriften.append((2, "Einzelnachweise", anker_, None))
            html_ += (f'<div class="abschnitt-kopf"><h2 id="{esc(anker_)}">Einzelnachweise</h2></div>' + self.referenzen_html())
        e = Ergebnis()
        e.html = self.einsetzen(html_)
        e.kategorien, e.links, e.vorlagen, e.dateien = self.kategorien, self.links, self.vorlagen, self.dateien
        e.notoc = self.notoc
        e.inhalt = self._inhaltsverzeichnis()
        if self.toc_erzwingen:
            e.notoc = False
        return e

    def _inhaltsverzeichnis(self):
        zaehler, aus = [0] * 7, []
        basis = min((u[0] for u in self.ueberschriften), default=2)
        for ebene, text, anker_, abschnitt in self.ueberschriften:
            tiefe = max(1, ebene - basis + 1)
            zaehler[tiefe] += 1
            for j in range(tiefe + 1, 7):
                zaehler[j] = 0
            nummer = ".".join(str(zaehler[j]) for j in range(1, tiefe + 1) if zaehler[j])
            aus.append((tiefe, nummer, text, anker_, abschnitt))
        return aus

    # ------------- Vorverarbeitung
    def _schuetzen(self, text):
        text = re.sub(r"<!--.*?(-->|$)", "", text, flags=re.S)
        text = re.sub(r"<nowiki>(.*?)</nowiki>", lambda m: self.marke(esc(m.group(1))), text, flags=re.S | re.I)
        text = re.sub(r"<nowiki\s*/>", "", text, flags=re.I)
        text = re.sub(r"<pre>(.*?)</pre>", lambda m: self.marke(f"<pre>{esc(m.group(1).strip(chr(10)))}</pre>", True), text, flags=re.S | re.I)
        text = re.sub(r"<syntaxhighlight[^>]*>(.*?)</syntaxhighlight>", lambda m: self.marke(f"<pre>{esc(m.group(1).strip(chr(10)))}</pre>", True),
                      text, flags=re.S | re.I)
        # Vorlagenseiten: beim Ansehen der Vorlage selbst gilt <noinclude>, beim Einbinden <includeonly>
        if self.ns == "Vorlage" and self.vorlagen_tiefe == 0:
            text = re.sub(r"<includeonly>.*?</includeonly>", "", text, flags=re.S | re.I)
            text = re.sub(r"</?noinclude>|</?onlyinclude>", "", text, flags=re.I)
        return text

    def _zauberwoerter(self, text):
        def weg(m):
            w = m.group(1).upper()
            if w in ("NOTOC", "KEININHALTSVERZEICHNIS"):
                self.notoc = True
            elif w in ("TOC", "FORCETOC", "INHALTSVERZEICHNIS"):
                self.toc_erzwingen = True
            return ""
        return re.sub(r"__([A-ZÄÖÜa-zäöü]+)__", lambda m: weg(m) if m.group(1).upper() in (
            "NOTOC", "KEININHALTSVERZEICHNIS", "TOC", "FORCETOC", "INHALTSVERZEICHNIS", "NOEDITSECTION", "NEWSECTIONLINK",
            "KEINEBEARBEITUNG", "INDEX", "NOINDEX") else m.group(0), text)

    # ------------- Vorlagen
    def expandieren(self, text, tiefe):
        if "{{" not in text:
            return text
        aus, i = [], 0
        while True:
            j = text.find("{{", i)
            if j < 0:
                aus.append(text[i:])
                break
            # {{{param}}} außerhalb von Vorlagen bleibt stehen
            if text.startswith("{{{", j):
                e = _klammer_ende(text, j + 1)
                if e < 0 or not text.startswith("}", e):
                    aus.append(text[i:j + 3]); i = j + 3; continue
                aus.append(text[i:e + 1]); i = e + 1; continue
            e = _klammer_ende(text, j)
            if e < 0:
                aus.append(text[i:])
                break
            aus.append(text[i:j])
            aus.append(self._vorlage(text[j + 2:e - 2], tiefe))
            i = e
        return "".join(aus)

    def _vorlage(self, inhalt, tiefe):
        self.expansionen += 1
        if self.expansionen > 400 or tiefe > 8:
            return self.marke('<span class="fehler">Zu viele Vorlagen verschachtelt.</span>')
        teile = teilen(inhalt)
        kopf = teile[0].strip()
        # Parserfunktionen und Zauberwörter
        if kopf.startswith("#") and ":" in kopf:
            fn, erstes = kopf[1:].split(":", 1)
            args = [erstes] + teile[1:]
            return self._parserfunktion(fn.strip().lower(), args, tiefe)
        if ":" in kopf and kopf.split(":", 1)[0].strip().lower() in ("lc", "uc", "lcfirst", "ucfirst", "urlencode"):
            fn, wert = kopf.split(":", 1)
            wert = self.expandieren(wert, tiefe + 1).strip()
            fn = fn.strip().lower()
            return {"lc": wert.lower(), "uc": wert.upper(), "lcfirst": wert[:1].lower() + wert[1:],
                    "ucfirst": wert[:1].upper() + wert[1:], "urlencode": quote(wert)}[fn]
        zw = self._zauberwort(kopf)
        if zw is not None:
            return zw
        name = self.expandieren(kopf, tiefe + 1).strip()
        if not name:
            return ""
        # benannt oder nummeriert wird VOR dem Expandieren entschieden (wie MediaWiki), Werte danach expandiert
        p, nr = {}, 0
        for t in teile[1:]:
            m = re.match(r"^\s*([^=\[\]{}|]+?)\s*=(.*)$", t, re.S)
            if m:
                p[self.expandieren(m.group(1), tiefe + 1).strip()] = self.expandieren(m.group(2), tiefe + 1).strip()
            else:
                nr += 1
                p[str(nr)] = self.expandieren(t, tiefe + 1).strip()
        erg = eingebaut(self, name, p)
        if erg is not None:
            html_, block = erg
            return self.marke(html_, block)
        n = normalisieren(name if ":" in name and name.split(":", 1)[0].strip().lower() in ("vorlage", "template") else "Vorlage:" + name)
        if not n:
            return self.marke(f'<span class="fehler">Ungültiger Vorlagenname: {esc(name)}</span>')
        vname = voll(*n)
        self.vorlagen.add(vname)
        quelle = self.ctx.vorlage(vname) if self.ctx else None
        if quelle is None:
            return self.marke(f'<a class="neu" href="{esc(url(vname, aktion="bearbeiten"))}" title="{esc(vname)} (Seite nicht vorhanden)">{esc(vname)}</a>')
        quelle = re.sub(r"<noinclude>.*?(</noinclude>|$)", "", quelle, flags=re.S | re.I)
        m = re.search(r"<onlyinclude>(.*?)</onlyinclude>", quelle, re.S | re.I)
        if m:
            quelle = m.group(1)
        quelle = re.sub(r"</?includeonly>", "", quelle, flags=re.I)
        quelle = re.sub(r"<!--.*?-->", "", quelle, flags=re.S)
        quelle = self._parameter_einsetzen(quelle, p)
        return self.expandieren(quelle, tiefe + 1)

    def _parameter_einsetzen(self, text, p):
        muster = re.compile(r"\{\{\{([^{}|]*)(?:\|([^{}]*))?\}\}\}")
        for _ in range(20):
            neu = muster.sub(lambda m: p.get(m.group(1).strip(), m.group(2) if m.group(2) is not None else m.group(0)), text)
            if neu == text:
                break
            text = neu
        return text

    def _zauberwort(self, kopf):
        k = kopf.strip().upper()
        jetzt = datetime.now()
        monate = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
        werte = {"SEITENNAME": self.seitentitel, "PAGENAME": self.seitentitel, "NAMENSRAUM": self.ns, "NAMESPACE": self.ns,
                 "VOLLER_SEITENNAME": voll(self.ns, self.seitentitel), "FULLPAGENAME": voll(self.ns, self.seitentitel),
                 "AKTUELLESJAHR": str(jetzt.year), "CURRENTYEAR": str(jetzt.year), "JAHR": str(jetzt.year),
                 "AKTUELLERMONATSNAME": monate[jetzt.month - 1], "CURRENTMONTHNAME": monate[jetzt.month - 1],
                 "AKTUELLERTAG": str(jetzt.day), "CURRENTDAY": str(jetzt.day),
                 "HEUTE": f"{jetzt.day}. {monate[jetzt.month - 1]} {jetzt.year}", "SITENAME": "Imperium-Wiki", "PROJEKTNAME": "Imperium-Wiki",
                 "!": "|", "=": "="}
        if k in werte:
            return werte[k]
        if k in ("ANZAHLARTIKEL", "NUMBEROFARTICLES", "ANZAHLSEITEN", "NUMBEROFPAGES", "ANZAHLDATEIEN", "NUMBEROFFILES",
                 "ANZAHLBEARBEITUNGEN", "NUMBEROFEDITS", "ANZAHLBENUTZER", "NUMBEROFUSERS") and self.ctx:
            return f"{self.ctx.statistik(k):,}".replace(",", ".")
        return None

    def _parserfunktion(self, fn, args, tiefe):
        x = lambda i: self.expandieren(args[i], tiefe + 1).strip() if i < len(args) else ""
        if fn == "if":
            return x(1) if x(0) else x(2)
        if fn == "ifeq":
            return x(2) if x(0) == x(1) else x(3)
        if fn == "switch":
            wert, vorgabe, treffer = x(0), "", False
            for a in args[1:]:
                a = self.expandieren(a, tiefe + 1)
                if "=" in a:
                    k, v = a.split("=", 1)
                    if treffer or k.strip() == wert:
                        return v.strip()
                    if k.strip() == "#default":
                        vorgabe = v.strip()
                elif a.strip() == wert:
                    treffer = True
                else:
                    vorgabe = a.strip()
            return vorgabe
        if fn in ("ifexist",):
            n = normalisieren(x(0))
            return x(1) if n and self.ctx and self.ctx.existiert(voll(*n)) else x(2)
        if fn in ("expr",):
            ausdruck = x(0)
            if re.fullmatch(r"[\d\s.+\-*/()%]+", ausdruck or "x") and len(ausdruck) < 80:
                try:
                    wert = eval(ausdruck, {"__builtins__": {}}, {})   # nur Ziffern und Rechenzeichen (oben geprüft)
                    return str(round(wert, 6)).rstrip("0").rstrip(".") if isinstance(wert, float) else str(wert)
                except Exception:
                    pass
            return self.marke('<span class="fehler">Ausdrucksfehler</span>')
        if fn in ("tag", "zeit", "time", "datum"):
            return datetime.now().strftime("%d.%m.%Y")
        return self.marke(f'<span class="fehler">Unbekannte Parserfunktion #{esc(fn)}</span>')

    # ------------- Sonderblöcke
    def _sonderbloecke(self, text):
        def galerie(m):
            figs = []
            for zeile in m.group(1).split("\n"):
                zeile = zeile.strip()
                if not zeile:
                    continue
                name, _, text_ = zeile.partition("|")
                n = re.sub(r"^(Datei|Bild|File|Image):", "", name.strip(), flags=re.I).strip()
                figs.append(f'<li class="galerie-bild">{self.bild_html(n, {"breite": 180, "art": "rahmenlos", "ausrichtung": "zentriert", "hoehe": 150}, "", block=False)}'
                            f'<div class="galerie-text">{self.inline(text_)}</div></li>')
            return self.marke(f'<ul class="galerie">{"".join(figs)}</ul>', True)
        text = re.sub(r"<gallery[^>]*>(.*?)</gallery>", galerie, text, flags=re.S | re.I)
        text = re.sub(r"<blockquote>(.*?)</blockquote>",
                      lambda m: self.marke(f"<blockquote>{self._bloecke(m.group(1))}</blockquote>", True), text, flags=re.S | re.I)
        text = re.sub(r"<center>(.*?)</center>",
                      lambda m: self.marke(f'<div class="zentriert">{self._bloecke(m.group(1))}</div>', True), text, flags=re.S | re.I)
        text = re.sub(r"<references\s*/?>(\s*</references>)?", lambda m: self.marke(self._ref_platz(), True), text, flags=re.I)
        return text

    # ------------- Einzelnachweise
    def _refs(self, text):
        def eintragen(attrs, inhalt):
            nm = re.search(r'name\s*=\s*"?([^"/>]+?)"?\s*(?:/|$)', (attrs or "") + " ")
            name = nm.group(1).strip() if nm else None
            if name and name in self.ref_namen:
                nr = self.ref_namen[name]
                if inhalt and inhalt.strip() and not self.refs[nr - 1][2]:
                    self.refs[nr - 1] = (nr, name, self.inline_block(inhalt.strip()))
            else:
                nr = len(self.refs) + 1
                self.refs.append((nr, name, self.inline_block(inhalt.strip()) if inhalt else ""))
                if name:
                    self.ref_namen[name] = nr
            self.ref_aufrufe[nr] = self.ref_aufrufe.get(nr, 0) + 1
            rid = f"ref-{nr}-{self.ref_aufrufe[nr]}"
            return self.marke(f'<sup class="ref" id="{rid}"><a href="#nachweis-{nr}">[{nr}]</a></sup>')
        return re.sub(r"<ref(\s[^>]*?)?(?:/>|>(.*?)</ref>)", lambda m: eintragen(m.group(1), m.group(2)), text, flags=re.S | re.I)

    def _ref_platz(self):
        self.refs_ausgegeben = True
        return "\x01REFS\x01"

    def referenzen_html(self):
        self.refs_ausgegeben = True
        if not self.refs:
            return ""
        zeilen = []
        for nr, _name, inhalt in self.refs:
            zurueck = " ".join(f'<a href="#ref-{nr}-{i}">{"^" if self.ref_aufrufe.get(nr, 1) == 1 else chr(96 + i)}</a>'
                               for i in range(1, self.ref_aufrufe.get(nr, 1) + 1))
            zeilen.append(f'<li id="nachweis-{nr}"><span class="ref-zurueck">{zurueck}</span> {inhalt or "<span class=fehler>Einzelnachweis ohne Inhalt</span>"}</li>')
        return f'<ol class="einzelnachweise">{"".join(zeilen)}</ol>'

    # ------------- Bilder
    def _bilder(self, text):
        aus, i = [], 0
        muster = re.compile(r"\[\[\s*(Datei|Bild|File|Image)\s*:", re.I)
        while True:
            m = muster.search(text, i)
            if not m:
                aus.append(text[i:])
                break
            e = _klammer_ende(text, m.start(), "[[", "]]")
            if e < 0:
                aus.append(text[i:])
                break
            aus.append(text[i:m.start()])
            teile = teilen(text[m.end():e - 2])
            name = teile[0].strip()
            opts, beschriftung = {"breite": None, "art": "", "ausrichtung": ""}, ""
            for t in teile[1:]:
                tt = t.strip()
                tl = tt.lower()
                if tl in ("mini", "miniatur", "thumb", "hochkant", "upright"):
                    opts["art"] = "mini"
                    if tl in ("hochkant", "upright"):
                        opts["breite"] = opts["breite"] or 170
                elif tl in ("rahmen", "frame", "rahmenlos", "frameless", "border"):
                    opts["art"] = opts["art"] or ("rahmenlos" if tl in ("rahmenlos", "frameless") else "mini")
                elif tl in ("links", "left", "rechts", "right", "zentriert", "center", "centre", "ohne", "none"):
                    opts["ausrichtung"] = {"left": "links", "right": "rechts", "center": "zentriert", "centre": "zentriert", "none": "ohne"}.get(tl, tl)
                elif re.fullmatch(r"(\d{1,4})?(x\d{1,4})?\s*px", tl):
                    mm = re.fullmatch(r"(\d{1,4})?(?:x(\d{1,4}))?\s*px", tl)
                    if mm.group(1):
                        opts["breite"] = min(int(mm.group(1)), 1200)
                    if mm.group(2):
                        opts["hoehe"] = min(int(mm.group(2)), 1200)
                elif tl.startswith("alt="):
                    opts["alt"] = tt[4:]
                elif tl.startswith(("link=", "verweis=")):
                    opts["link"] = tt.split("=", 1)[1]
                else:
                    beschriftung = tt
            block = opts["art"] == "mini" or opts["ausrichtung"] in ("links", "rechts", "zentriert")
            aus.append(self.marke(self.bild_html(name, opts, beschriftung, block=block), block))
            i = e
        return "".join(aus)

    def bild_html(self, name, opts, beschriftung, block=True):
        n = normalisieren("Datei:" + name)
        if not n:
            return f'<span class="fehler">Ungültiger Dateiname: {esc(name)}</span>'
        vname = voll(*n)
        self.dateien.add(vname)
        info = self.ctx.datei(n[1]) if self.ctx else None
        if not info:
            return f'<a class="neu" href="{esc(url("Spezial:Hochladen", ziel=n[1]))}" title="Datei hochladen">{esc(vname)}</a>'
        art, ausr = opts.get("art", ""), opts.get("ausrichtung", "")
        b = opts.get("breite") or (250 if art == "mini" else None)
        h = opts.get("hoehe")
        bw, bh = info["breite"], info["hoehe"]
        if b is None and h is None:
            b = min(bw, 800)
        if h and bh:
            b = min(b or 10 ** 6, int(bw * h / bh))
        b = max(16, min(b, bw if bw else b))
        hoehe = int(bh * b / bw) if bw else None
        src = self.ctx.datei_url(n[1], b)
        src2 = self.ctx.datei_url(n[1], min(b * 2, bw)) if bw and bw > b * 1.3 else None
        alt = opts.get("alt") or klartext(beschriftung) or n[1]
        ziel = url(vname)
        if opts.get("link") is not None:
            ln = normalisieren(opts["link"]) if opts["link"] else None
            ziel = url(voll(*ln)) if ln else None
        img = (f'<img src="{esc(src)}"{f" srcset={chr(34)}{esc(src2)} 2x{chr(34)}" if src2 else ""} width="{b}"'
               f'{f" height={chr(34)}{hoehe}{chr(34)}" if hoehe else ""} alt="{esc(alt)}" loading="lazy" decoding="async">')
        if ziel:
            img = f'<a href="{esc(ziel)}" class="bild-link">{img}</a>'
        if art == "mini":
            ausr = ausr or "rechts"
            lupe = f'<a href="{esc(url(vname))}" class="lupe" title="vergrößern" aria-label="vergrößern"></a>'
            return (f'<figure class="mini mini-{esc(ausr)}" style="width:{b + 8}px">{img}'
                    f'<figcaption>{lupe}{self.inline(beschriftung) if beschriftung else ""}</figcaption></figure>')
        if block and ausr:
            return f'<div class="bild-{esc(ausr)}">{img}</div>'
        return img

    # ------------- Blöcke
    def _anker_frei(self, text):
        a = anker(text)
        n = self.anker_vergeben.get(a, 0)
        self.anker_vergeben[a] = n + 1
        return a if n == 0 else f"{a}_{n + 1}"

    def _bloecke(self, text, oberste=False):
        zeilen = text.split("\n")
        aus, absatz, listen = [], [], ""
        i = 0

        def absatz_schliessen():
            if absatz:
                inhalt = "\n".join(absatz).strip()
                absatz.clear()
                if not inhalt:
                    return
                # Block-Platzhalter (Bilder, Infoboxen, Tabellen …) nie in <p> packen: Absatz an ihnen teilen
                text_teil = []
                for stueck in re.split(r"(\x00\d+\x00)", inhalt) + [None]:
                    if stueck is None or stueck in self.block_marken:
                        t_ = "".join(text_teil).strip()
                        if t_:
                            aus.append(f"<p>{self.inline(t_)}</p>")
                        text_teil = []
                        if stueck:
                            aus.append(stueck)
                    else:
                        text_teil.append(stueck)

        def listen_wechsel(neu):
            nonlocal listen
            gemeinsam = 0
            while gemeinsam < len(listen) and gemeinsam < len(neu) and _listen_art(listen[gemeinsam]) == _listen_art(neu[gemeinsam]):
                gemeinsam += 1
            for z in reversed(listen[gemeinsam:]):
                aus.append(_listen_ende(z))
            if gemeinsam and gemeinsam == len(neu) and gemeinsam <= len(listen):
                # gleiches Niveau: nächster Eintrag
                aus.append(_eintrag_ende(listen[gemeinsam - 1]) + _eintrag_start(neu[gemeinsam - 1]))
            for z in neu[gemeinsam:]:
                aus.append(_listen_start(z) + _eintrag_start(z))
            listen = neu

        while i < len(zeilen):
            z = zeilen[i]
            s = z.strip()
            # Tabelle
            if s.startswith("{|"):
                absatz_schliessen()
                if listen:
                    listen_wechsel("")
                ende, tiefe = i, 0
                while ende < len(zeilen):
                    t = zeilen[ende].strip()
                    if t.startswith("{|"):
                        tiefe += 1
                    elif t.startswith("|}"):
                        tiefe -= 1
                        if tiefe == 0:
                            break
                    ende += 1
                aus.append(self._tabelle(zeilen[i:ende + 1]))
                i = ende + 1
                continue
            m = UEBERSCHRIFT.match(z)
            if m:
                absatz_schliessen()
                if listen:
                    listen_wechsel("")
                ebene = max(2, len(m.group(1)))
                roh = m.group(2)
                text_html = self.inline(roh)
                text_klar = re.sub(r"<[^>]+>", "", self.einsetzen(text_html))
                text_klar = html.unescape(text_klar).strip()
                a = self._anker_frei(text_klar)
                abschnitt = None
                if oberste and self.vorlagen_tiefe == 0:
                    self.abschnitt_nr += 1
                    abschnitt = self.abschnitt_nr
                self.ueberschriften.append((ebene, text_klar, a, abschnitt))
                aus.append(f'\x02H{len(self.ueberschriften) - 1}\x02<h{ebene} id="{esc(a)}">{text_html}</h{ebene}>\x03')
                i += 1
                continue
            if re.match(r"^-{4,}\s*$", s):
                absatz_schliessen()
                if listen:
                    listen_wechsel("")
                aus.append("<hr>")
                i += 1
                continue
            m = re.match(r"^([*#:;]+)\s?(.*)$", z)
            if m:
                absatz_schliessen()
                praefix, inhalt = m.group(1), m.group(2)
                if praefix.endswith(";") and ":" in inhalt:
                    # ; Begriff : Erklärung
                    begriff, _, erkl = inhalt.partition(":")
                    listen_wechsel(praefix)
                    aus.append(self.inline(begriff.strip()))
                    listen_wechsel(praefix[:-1] + ":")
                    aus.append(self.inline(erkl.strip()))
                else:
                    listen_wechsel(praefix)
                    aus.append(self.inline(inhalt.strip()))
                i += 1
                continue
            if listen:
                listen_wechsel("")
            if not s:
                absatz_schliessen()
                i += 1
                continue
            absatz.append(z)
            i += 1
        absatz_schliessen()
        if listen:
            listen_wechsel("")
        return "\n".join(aus)

    # ------------- Tabellen
    def _attr(self, roh):
        """Sichere Attribute für Tabellen/Zellen: class (Buchstaben), colspan, rowspan, align, style (nur text-align/width/Farben)."""
        erg = []
        for m in re.finditer(r'(\w+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|(\S+))', roh or ""):
            k, v = m.group(1).lower(), (m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4))
            if k == "class" and re.fullmatch(r"[\w\- ]{1,80}", v):
                erg.append(f'class="{esc(v)}"')
            elif k in ("colspan", "rowspan") and v.isdigit() and 0 < int(v) < 100:
                erg.append(f'{k}="{v}"')
            elif k == "align" and v.lower() in ("left", "right", "center"):
                erg.append(f'style="text-align:{v.lower()}"')
            elif k == "style":
                sicher = []
                for decl in v.split(";"):
                    if ":" not in decl:
                        continue
                    p_, w = (x.strip().lower() for x in decl.split(":", 1))
                    if p_ in ("text-align",) and w in ("left", "right", "center"):
                        sicher.append(f"{p_}:{w}")
                    elif p_ in ("width", "min-width", "max-width") and re.fullmatch(r"\d{1,4}(px|%|em)", w):
                        sicher.append(f"{p_}:{w}")
                    elif p_ in ("background", "background-color", "color") and re.fullmatch(r"#[0-9a-f]{3,6}|[a-z]{3,20}", w):
                        sicher.append(f"{p_}:{w}")
                    elif p_ == "white-space" and w in ("nowrap", "normal"):
                        sicher.append(f"{p_}:{w}")
                    elif p_ == "vertical-align" and w in ("top", "middle", "bottom"):
                        sicher.append(f"{p_}:{w}")
                if sicher:
                    erg.append(f'style="{esc(";".join(sicher))}"')
        return (" " + " ".join(erg)) if erg else ""

    def _zelle(self, roh, tag):
        # „attribute | inhalt“ – nur wenn links echte Attribute stehen
        teile = teilen(roh)
        if len(teile) > 1 and re.fullmatch(r'\s*(\w+\s*=\s*("[^"]*"|\'[^\']*\'|\S+)\s*)+', teile[0]):
            attr, inhalt = self._attr(teile[0]), "|".join(teile[1:])
        else:
            attr, inhalt = "", roh
        inhalt = inhalt.strip()
        if "\n" in inhalt:
            return f"<{tag}{attr}>{self._bloecke(inhalt)}</{tag}>"
        return f"<{tag}{attr}>{self.inline(inhalt)}</{tag}>"

    def _tabelle(self, zeilen):
        kopf = zeilen[0].strip()[2:]
        attr = self._attr(kopf)
        if "class=" not in attr:
            attr = ' class="wikitable"' + attr
        reihen, akt, titel, zelle = [], None, "", None
        verschachtelt, puffer = 0, []

        def zelle_fertig():
            nonlocal zelle
            if zelle is not None:
                if not reihen:
                    reihen.append([])
                reihen[-1].append(self._zelle(zelle[1], zelle[0]))
                zelle = None

        for z in zeilen[1:]:
            s = z.strip()
            if verschachtelt:
                puffer.append(z)
                if s.startswith("{|"):
                    verschachtelt += 1
                elif s.startswith("|}"):
                    verschachtelt -= 1
                    if verschachtelt == 0:
                        inner = self.marke(self._tabelle(puffer), True)
                        if zelle is not None:
                            zelle = (zelle[0], zelle[1] + "\n" + inner)
                        puffer = []
                continue
            if s.startswith("{|"):
                verschachtelt, puffer = 1, [z]
                continue
            if s.startswith("|}"):
                zelle_fertig()
                break
            if s.startswith("|+"):
                titel = self.inline(s[2:].strip())
                continue
            if s.startswith("|-"):
                zelle_fertig()
                reihen.append([])
                akt = True
                continue
            if s.startswith("!") or s.startswith("|"):
                zelle_fertig()
                if not reihen:
                    reihen.append([])
                    akt = True
                tag = "th" if s.startswith("!") else "td"
                rest = s[1:]
                trenner = r"!!|\|\|" if tag == "th" else r"\|\|"
                stuecke = re.split(trenner, rest)
                for st in stuecke[:-1]:
                    reihen[-1].append(self._zelle(st, tag))
                zelle = (tag, stuecke[-1])
                continue
            if zelle is not None:
                zelle = (zelle[0], zelle[1] + "\n" + z)
        zelle_fertig()
        html_ = [f"<div class=\"tabelle-rahmen\"><table{attr}>"]
        if titel:
            html_.append(f"<caption>{titel}</caption>")
        for r in reihen:
            if r:
                html_.append("<tr>" + "".join(r) + "</tr>")
        html_.append("</table></div>")
        return self.marke("".join(html_), True)

    # ------------- Inline
    def inline_block(self, text):
        """Parameterwert: mehrzeilig → Blöcke, sonst inline."""
        text = (text or "").strip()
        if not text:
            return ""
        text = self._sonderbloecke(self._bilder(self._refs(text)))
        if "\n" in text and re.search(r"^\s*([*#:;]|\{\||==)|\n\s*\n", text, re.M):
            return self.einsetzen(self._bloecke(text))
        return self.einsetzen(self.inline(text.replace("\n", " ")))

    def inline(self, text):
        if not text:
            return ""
        t = esc(text, quote=False)
        # interne Links
        t = re.sub(r"\[\[([^\[\]|]+?)(?:\|((?:[^\[\]]|\[(?!\[)|\](?!\]))*))?\]\]([a-zäöüß]*)", self._link, t)
        # externe Links
        t = re.sub(r"\[((?:https?://|mailto:)[^\s\]<>\"]+)(?:\s+([^\]]*))?\]", self._extern, t)
        t = re.sub(r"\[(/[^\s\]<>\"]*)\s+([^\]]+)\]", self._lokal, t)
        t = re.sub(r"(?<![\w/\"'=])(https?://[^\s<>\[\]\"\x00]+[^\s<>\[\]\"\x00.,;:!?)])", self._nackt, t)
        # fett/kursiv
        t = re.sub(r"'''''(.+?)'''''", r"<b><i>\1</i></b>", t)
        t = re.sub(r"'''(.+?)'''", r"<b>\1</b>", t)
        t = re.sub(r"''(.+?)''", r"<i>\1</i>", t)
        # erlaubte Tags ohne Attribute
        t = re.sub(r"&lt;br\s*/?&gt;", "<br>", t, flags=re.I)
        t = re.sub(r"&lt;(/?)(" + "|".join(ERLAUBTE_TAGS) + r")&gt;", lambda m: f"<{m.group(1)}{m.group(2).lower()}>", t, flags=re.I)
        t = re.sub(r"&amp;(nbsp|ndash|mdash|shy|thinsp|hellip|copy|reg|middot|bull|rarr|larr|laquo|raquo|bdquo|ldquo|rdquo|sect|para|deg|times|euro|#\d{1,6});",
                   r"&\1;", t)
        return _ausgleichen(t)

    def _link(self, m):
        ziel_roh, text_roh, anhang = m.group(1), m.group(2), m.group(3) or ""
        ziel = html.unescape(ziel_roh).strip()
        doppelpunkt = ziel.startswith(":")
        abschnitt = ""
        if "#" in ziel:
            ziel, abschnitt = ziel.split("#", 1)
        if not ziel.strip() and abschnitt:
            text = text_roh if text_roh is not None else esc(abschnitt)
            return self.marke(f'<a href="#{esc(quote(anker(abschnitt)))}">{self.inline(html.unescape(text)) if text_roh else text}{anhang}</a>')
        n = normalisieren(ziel)
        if not n:
            return m.group(0)
        ns, titel = n
        if ns == "Kategorie" and not doppelpunkt:
            self.kategorien[titel] = html.unescape(text_roh or "").strip()
            return ""
        vn = voll(ns, titel)
        if text_roh is not None and text_roh.strip() == "" and ns:
            text_html = esc(titel)   # [[Kategorie:X|]] → „X“ (Pipe-Trick)
        elif text_roh is not None:
            text_html = self.inline(html.unescape(text_roh))
        else:
            text_html = esc(ziel.lstrip(":").strip() + (("#" + abschnitt) if abschnitt else ""))
        text_html += anhang
        if ns == "Spezial":
            return self.marke(f'<a href="{esc(url(vn))}">{text_html}</a>')
        self.links.add(vn)
        da = self.ctx.existiert(vn) if self.ctx else True
        if vn == voll(self.ns, self.seitentitel) and not abschnitt:
            return self.marke(f'<a class="selbst">{text_html}</a>')
        if not da:
            return self.marke(f'<a class="neu" href="{esc(url(vn, aktion="bearbeiten", rot=1))}" title="{esc(vn)} (Seite nicht vorhanden)">{text_html}</a>')
        h = url(vn) + (f"#{quote(anker(abschnitt))}" if abschnitt else "")
        return self.marke(f'<a href="{esc(h)}" title="{esc(vn)}">{text_html}</a>')

    def _extern(self, m):
        ziel, text = html.unescape(m.group(1)), m.group(2)
        if not text:
            self.extern_nr += 1
            text = f"[{self.extern_nr}]"
            klasse = "extern extern-nr"
        else:
            klasse = "extern"
            text = self.inline(html.unescape(text))
        return self.marke(f'<a class="{klasse}" href="{esc(ziel)}" rel="nofollow noopener" target="_blank">{text}</a>')

    def _lokal(self, m):
        ziel, text = html.unescape(m.group(1)), m.group(2)
        if ziel.startswith("//") or "\\" in ziel:
            return m.group(0)
        return self.marke(f'<a class="extern-intern" href="{esc(ziel)}">{self.inline(html.unescape(text))}</a>')

    def _nackt(self, m):
        ziel = html.unescape(m.group(1))
        return self.marke(f'<a class="extern" href="{esc(ziel)}" rel="nofollow noopener" target="_blank">{esc(ziel)}</a>')


def _listen_art(z):
    return {"*": "ul", "#": "ol", ";": "dl", ":": "dl"}[z]


def _listen_start(z):
    return {"*": "<ul>", "#": "<ol>", ";": "<dl>", ":": "<dl>"}[z]


def _listen_ende(z):
    return {"*": "</li></ul>", "#": "</li></ol>", ";": "</dt></dl>", ":": "</dd></dl>"}[z]


def _eintrag_start(z):
    return {"*": "<li>", "#": "<li>", ";": "<dt>", ":": "<dd>"}[z]


def _eintrag_ende(z):
    return {"*": "</li>", "#": "</li>", ";": "</dt>", ":": "</dd>"}[z]


def _ausgleichen(t):
    """Offene erlaubte Inline-Tags schließen, verwaiste schließende entfernen."""
    stapel, aus = [], []
    for teil in re.split(r"(</?(?:" + "|".join(ERLAUBTE_TAGS) + r")>)", t):
        m = re.fullmatch(r"<(/?)(\w+)>", teil)
        if m and m.group(2) in ERLAUBTE_TAGS:
            if m.group(1):
                if m.group(2) in stapel:
                    while stapel:
                        x = stapel.pop()
                        aus.append(f"</{x}>")
                        if x == m.group(2):
                            break
                continue
            stapel.append(m.group(2))
        aus.append(teil)
    while stapel:
        aus.append(f"</{stapel.pop()}>")
    return "".join(aus)


def rendern(text, ctx, ns="", titel=""):
    r = Renderer(ctx, titel, ns)
    e = r.render(text)
    # Abschnitts-Platzhalter (\x02Hn\x02 … \x03): Bearbeiten-Links einsetzen
    def kopf(m):
        idx = int(m.group(1))
        ebene, _t, _a, abschnitt = r.ueberschriften[idx]
        if abschnitt is None or not getattr(ctx, "abschnitt_links", False):
            return f'<div class="abschnitt-kopf abschnitt-h{ebene}">{m.group(2)}</div>'
        bearb = url(voll(ns, titel), aktion="bearbeiten", abschnitt=abschnitt)
        return (f'<div class="abschnitt-kopf abschnitt-h{ebene}">{m.group(2)}<span class="abschnitt-bearbeiten">'
                f'<a href="{esc(bearb)}" title="Abschnitt bearbeiten: {esc(_t)}">Bearbeiten</a></span></div>')
    e.html = re.sub(r"\x02H(\d+)\x02(.*?)\x03", kopf, e.html, flags=re.S)
    e.html = e.html.replace("\x01REFS\x01", r.referenzen_html())
    return e
