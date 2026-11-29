"""Bildergalerie der Reichsregierung unter /regierung/galerie/ (gebaut am 28.11.2026).

Öffentlich:
  /regierung/galerie/              Raster aller Bilder; Suche (Titel, Beschreibung, Ort, Personen, Fotograf) und Filter nach Person, Ort, Ministerium, Jahr
  /regierung/galerie/<id>/         Einzelbild groß mit Angaben; Personen, Ort und Ministerium sind Filter-Links; vorheriges/nächstes Bild
  /regierung/galerie/datei/<id>-<g|k>.jpg   Bilddatei (g = groß bis 2400 px, k = Vorschau bis 720 px)
Redaktion (Kaiser, Kronkanzler, OOC-Admins und die Leitung eines Ministeriums für dessen Bilder):
  /regierung/galerie/hochladen/    mehrere Bilder auf einmal mit gemeinsamen Angaben (nginx-Ausnahme client_max_body_size 200m)
  /regierung/galerie/<id>/bearbeiten/, …/loeschen
Bilder werden mit Pillow gedreht (EXIF), verkleinert und als JPEG OHNE Metadaten gespeichert (keine GPS-Daten aus Handyfotos).
Dateien: daten/regierung_galerie/, Tabellen regierung_galerie und regierung_galerie_personen.
"""
import io
import json
import os
import re
import time
from urllib.parse import urlencode

from aiohttp import web

import amt
import anmeldung
import config
import regierung as R

esc = R.esc
ic = R.ic
PFAD = R.PFAD + "galerie/"
ORDNER = os.path.join(config.HIER, "daten", "regierung_galerie")
MAX_DATEI = 25 * 1024 * 1024          # je Bild
MAX_ANFRAGE = 200 * 1024 * 1024       # ganze Anfrage beim Hochladen (nginx-Ausnahme passend)
MAX_BILDER = 20                       # je Hochladen
GROSS, KLEIN = 2400, 720
JE_SEITE = 36

for _n, _p in {
    "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
    "map-pin": '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    "camera": '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
    "move": '<path d="M12 2v20"/><path d="m15 19-3 3-3-3"/><path d="m19 9 3 3-3 3"/><path d="M2 12h20"/><path d="m5 9-3 3 3 3"/><path d="m9 5 3-3 3 3"/>',
    "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
}.items():
    amt.ICONS.setdefault(_n, _p)

SCHEMA = """
CREATE TABLE IF NOT EXISTS regierung_galerie (
    id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL DEFAULT '', beschreibung TEXT NOT NULL DEFAULT '', ort TEXT NOT NULL DEFAULT '',
    aufgenommen TEXT NOT NULL DEFAULT '', ressort TEXT NOT NULL DEFAULT '', fotograf TEXT NOT NULL DEFAULT '', breite INTEGER NOT NULL DEFAULT 0,
    hoehe INTEGER NOT NULL DEFAULT 0, sichtbar INTEGER NOT NULL DEFAULT 1, erstellt INTEGER NOT NULL, autor_id TEXT, autor_name TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS regierung_galerie_personen (
    bild_id INTEGER NOT NULL, name TEXT NOT NULL, konto_id TEXT, PRIMARY KEY (bild_id, name));
CREATE INDEX IF NOT EXISTS regierung_galerie_personen_name ON regierung_galerie_personen(name);
"""

CSS = """<style>
.gl-filter{display:grid;grid-template-columns:minmax(0,2fr) repeat(4,minmax(0,1fr)) auto;gap:10px;align-items:end;margin:0 0 18px;max-width:none}
@media(max-width:900px){.gl-filter{grid-template-columns:1fr 1fr}.gl-filter label:first-child{grid-column:1/-1}}
.gl-aktiv{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 18px;font-size:14px;color:var(--grau)}
.gl-pille{display:inline-flex;gap:6px;align-items:center;border:1px solid var(--linie);border-radius:999px;padding:3px 6px 3px 11px;background:#fff;color:var(--ink);text-decoration:none;font-size:13.5px}
.gl-pille .icon{width:14px;height:14px;color:var(--grau)}.gl-pille:hover{border-color:#c6ccd6}
.gl-raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,220px),1fr));gap:14px;margin:0 0 26px}
.gl-kachel{display:flex;flex-direction:column;border:1px solid var(--linie);border-radius:var(--r);overflow:hidden;background:#fff;text-decoration:none;color:var(--ink);
 transition:box-shadow .2s,transform .2s}
.gl-kachel:hover,.gl-kachel:focus-visible{box-shadow:0 14px 30px -18px rgba(16,24,40,.45);transform:translateY(-2px)}
.gl-kachel .gl-bild{aspect-ratio:4/3;background:#eef0f3;overflow:hidden}
.gl-kachel img{display:block;width:100%;height:100%;object-fit:cover}
.gl-kachel .gl-text{padding:10px 12px 12px;display:grid;gap:3px}
.gl-kachel b{font-size:14.5px;line-height:1.3}.gl-kachel small{color:var(--grau);font-size:12.5px}
.gl-kachel.versteckt{opacity:.55}
.gl-gross{margin:0 0 20px;border-radius:var(--r);overflow:hidden;background:#111;display:grid;place-items:center}
.gl-gross img{display:block;max-width:100%;max-height:78vh;width:auto;height:auto}
.gl-detail{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,320px);gap:clamp(18px,3vw,36px);align-items:start}
@media(max-width:860px){.gl-detail{grid-template-columns:1fr}}
.gl-angaben{display:grid;gap:12px;border:1px solid var(--linie);border-radius:var(--r);padding:16px 18px;background:#fff}
.gl-angaben dt{font-size:12px;color:var(--grau);text-transform:uppercase;letter-spacing:.06em;font-weight:650}
.gl-angaben dd{margin:2px 0 0;display:flex;flex-wrap:wrap;gap:6px}
.gl-blaettern{display:flex;justify-content:space-between;gap:10px;margin:14px 0 0}
.gl-seiten{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:0 0 20px}
.gl-seiten a,.gl-seiten span{min-width:34px;text-align:center;padding:5px 10px;border:1px solid var(--linie);border-radius:8px;text-decoration:none;color:var(--ink);background:#fff}
.gl-seiten span{background:var(--kopf);color:#fff;border-color:var(--kopf)}
.gl-vorschau{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:8px;margin:4px 0 0}
.gl-vorschau img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:6px;border:1px solid var(--linie)}
.gl-hilfe{font-size:13px;color:var(--grau);font-weight:400}
</style>"""


def einrichten(con):
    os.makedirs(ORDNER, exist_ok=True)
    con.executescript(SCHEMA)
    spalten = [r[1] for r in con.execute("PRAGMA table_info(regierung_galerie)")]
    for sp in ("aus_x", "aus_y", "aus_b", "aus_h"):     # Ausschnitt der Vorschau (4:3) als Anteil am Original, beim Hochladen platziert
        if sp not in spalten:
            con.execute(f"ALTER TABLE regierung_galerie ADD COLUMN {sp} REAL")
    con.commit()


# ---------------------------------------------------------------- Rechte

def leitungs_ressorts(k):
    """Ministerien, für die k Bilder einstellen darf ('' = Reichsregierung, nur Redaktion)."""
    alle, _ = R.ressorts()
    if R.ist_redaktion(k):
        return [""] + [b["schl"] for b in alle] + list(R.ORGANE)
    return [s for s in [b["schl"] for b in alle] + list(R.ORGANE) if R.darf_schreiben(k, s)]


def darf_hochladen(k):
    return bool(k) and bool(k["mitglied"]) and bool(leitungs_ressorts(k))


def darf_bearbeiten(k, z):
    if not k or not k["mitglied"]:
        return False
    return R.ist_redaktion(k) or (z["ressort"] and R.darf_schreiben(k, z["ressort"])) or (z["autor_id"] and z["autor_id"] == k["id"])


# ---------------------------------------------------------------- Daten

def _personen(con, ids):
    out = {i: [] for i in ids}
    if ids:
        for r in con.execute(f"SELECT bild_id, name FROM regierung_galerie_personen WHERE bild_id IN ({','.join('?' * len(ids))}) ORDER BY name", list(ids)):
            out[r[0]].append(r[1])
    return out


def _bild(con, bid):
    z = con.execute("SELECT * FROM regierung_galerie WHERE id=?", (bid,)).fetchone()
    return dict(z) if z else None


def _ressort_namen():
    alle, _ = R.ressorts()
    return {"": "Die Reichsregierung", **{b["schl"]: b["name"] for b in alle}, **{s: o["name"] for s, o in R.ORGANE.items()}}


def suchen(con, f, mit_versteckten=False):
    """Bilder nach Filtern f = {q, person, ort, ressort, jahr}; neueste zuerst (Aufnahmedatum, dann Eingang)."""
    wo, par = [], []
    if not mit_versteckten:
        wo.append("g.sichtbar=1")
    if f.get("person"):
        wo.append("g.id IN (SELECT bild_id FROM regierung_galerie_personen WHERE name=?)")
        par.append(f["person"])
    if f.get("ort"):
        wo.append("g.ort=?")
        par.append(f["ort"])
    if f.get("ressort") is not None and f.get("ressort") != "*":
        wo.append("g.ressort=?")
        par.append(f["ressort"])
    if f.get("jahr"):
        wo.append("substr(g.aufgenommen,1,4)=?")
        par.append(f["jahr"])
    if f.get("q"):
        for wort in f["q"].lower().split()[:6]:
            wo.append("(lower(g.titel||' '||g.beschreibung||' '||g.ort||' '||g.fotograf) LIKE ? OR g.id IN "
                      "(SELECT bild_id FROM regierung_galerie_personen WHERE lower(name) LIKE ?))")
            par += [f"%{wort}%", f"%{wort}%"]
    sql = "SELECT g.* FROM regierung_galerie g" + (" WHERE " + " AND ".join(wo) if wo else "") + \
          " ORDER BY CASE WHEN g.aufgenommen='' THEN date(g.erstellt,'unixepoch') ELSE g.aufgenommen END DESC, g.id DESC"
    return [dict(r) for r in con.execute(sql, par)]


def _filter_aus(request):
    q = request.query
    r = q.get("ressort") or None
    r = "" if r == "regierung" else r            # "regierung" = Bilder der Reichsregierung selbst (ressort '')
    return {"q": (q.get("q") or "").strip()[:80], "person": (q.get("person") or "").strip()[:80], "ort": (q.get("ort") or "").strip()[:80],
            "ressort": r, "jahr": q.get("jahr") if re.fullmatch(r"\d{4}", q.get("jahr") or "") else ""}


def _url(f, **neu):
    f = {**f, "ressort": "regierung" if f.get("ressort") == "" else f.get("ressort")}
    if neu.get("ressort") == "":
        neu["ressort"] = "regierung"
    d = {**{a: b for a, b in f.items() if b not in (None, "")}, **neu}
    d = {a: b for a, b in d.items() if b not in (None, "")}
    return PFAD + ("?" + urlencode(d) if d else "")


def datei_url(z, groesse="k"):
    """Adresse der Bilddatei; ?v= folgt dem Dateistand, damit ein neuer Ausschnitt sofort überall erscheint."""
    try:
        v = int(os.path.getmtime(_pfad(z["id"], groesse)))
    except OSError:
        v = z.get("erstellt", 0)
    return f'{PFAD}datei/{z["id"]}-{groesse}.jpg?v={v}'


def _datum(t):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t or ""):
        j, m, d = t.split("-")
        return f"{int(d)}.{int(m)}.{j}"
    return ""


def kachel(z, personen=(), versteckt=False):
    unter = " · ".join(x for x in (_datum(z["aufgenommen"]), z["ort"]) if x)
    return (f'<a class="gl-kachel{" versteckt" if versteckt else ""}" href="{PFAD}{z["id"]}/">'
            f'<span class="gl-bild"><img src="{datei_url(z)}" alt="{esc(z["titel"] or "Bild")}" loading="lazy" decoding="async"></span>'
            f'<span class="gl-text"><b>{esc(z["titel"] or "Ohne Titel")}</b>{f"<small>{esc(unter)}</small>" if unter else ""}'
            + (f'<small>{esc(", ".join(personen[:3]))}{" …" if len(personen) > 3 else ""}</small>' if personen else "") + "</span></a>")


# ---------------------------------------------------------------- Bildverarbeitung

VORSCHAU = (960, 720)   # Kachel 4:3


def ausschnitt_lesen(text):
    """'x,y,b,h' (Anteile 0…1 am gedrehten Original) → Tupel oder None."""
    try:
        x, y, b, h = (float(t) for t in str(text).split(","))
    except (TypeError, ValueError):
        return None
    if not (0 < b <= 1.0001 and 0 < h <= 1.0001 and -0.0001 <= x <= 1 and -0.0001 <= y <= 1):
        return None
    return max(0.0, x), max(0.0, y), min(b, 1.0), min(h, 1.0)


def _vorschau_box(breite, hoehe, aus):
    """Pixelbox 4:3 innerhalb des Bildes aus dem Ausschnitt (None = mittig)."""
    if aus:
        x, y, b, h = aus
        cx, cy = (x + b / 2) * breite, (y + h / 2) * hoehe
        bw = max(b * breite, h * hoehe * 4 / 3)
    else:
        cx, cy, bw = breite / 2, hoehe / 2, breite
    bw = min(bw, breite, hoehe * 4 / 3)
    bh = bw * 3 / 4
    l = min(max(cx - bw / 2, 0), breite - bw)
    o = min(max(cy - bh / 2, 0), hoehe - bh)
    return round(l), round(o), round(l + bw), round(o + bh)


def _aufbereiten(roh, aus=None):
    """→ (groß JPEG, Vorschau JPEG 4:3 aus dem Ausschnitt, breite, hoehe) oder None. Ohne EXIF/GPS gespeichert."""
    from PIL import Image, ImageOps
    try:
        im = Image.open(io.BytesIO(roh))
        im.load()
    except Exception:
        return None
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        grund = Image.new("RGB", im.size, (255, 255, 255))
        grund.paste(im, mask=im.split()[-1])
        im = grund
    else:
        im = im.convert("RGB")
    if min(im.size) < 80:
        return None

    def jpeg(bild, seite, q):
        b = bild.copy()
        b.thumbnail((seite, seite), Image.LANCZOS)
        aus = io.BytesIO()
        b.save(aus, "JPEG", quality=q, optimize=True, progressive=True)
        return aus.getvalue(), b.size
    gross, (w, h) = jpeg(im, GROSS, 86)
    v = im.crop(_vorschau_box(im.size[0], im.size[1], aus)).resize(VORSCHAU, Image.LANCZOS)
    aus_ = io.BytesIO()
    v.save(aus_, "JPEG", quality=82, optimize=True, progressive=True)
    return gross, aus_.getvalue(), w, h


def _pfad(bid, g):
    return os.path.join(ORDNER, f"{int(bid)}-{g}.jpg")


# ---------------------------------------------------------------- Seiten

async def _personenliste(request):
    """IC-Namen aller Mitglieder (für Vorschläge) als {name: konto_id}."""
    try:
        con = request.app["db"]
        return {R.ic_name(con, m["id"], m["name"]): m["id"] for m in await request.app["discord"].mitglieder()}
    except Exception:
        return {}


async def uebersicht(request):
    k = await anmeldung.konto(request)
    con = request.app["db"]
    f = _filter_aus(request)
    bearb = darf_hochladen(k)
    treffer = suchen(con, f, mit_versteckten=bearb)
    if bearb and not R.ist_redaktion(k):   # Versteckte nur für die, die sie bearbeiten dürfen
        treffer = [z for z in treffer if z["sichtbar"] or darf_bearbeiten(k, z)]
    try:
        seite = max(1, int(request.query.get("seite", "1")))
    except ValueError:
        seite = 1
    n_seiten = max(1, (len(treffer) + JE_SEITE - 1) // JE_SEITE)
    seite = min(seite, n_seiten)
    ausschnitt = treffer[(seite - 1) * JE_SEITE: seite * JE_SEITE]
    pers = _personen(con, [z["id"] for z in ausschnitt])

    namen = _ressort_namen()
    sichtbar = "" if bearb else " WHERE g.sichtbar=1"
    alle_personen = [r[0] for r in con.execute(f"SELECT DISTINCT p.name FROM regierung_galerie_personen p JOIN regierung_galerie g ON g.id=p.bild_id{sichtbar} ORDER BY p.name")]
    alle_orte = [r[0] for r in con.execute(f"SELECT DISTINCT g.ort FROM regierung_galerie g{sichtbar}{' AND' if sichtbar else ' WHERE'} g.ort<>'' ORDER BY g.ort")]
    jahre = [r[0] for r in con.execute(f"SELECT DISTINCT substr(g.aufgenommen,1,4) j FROM regierung_galerie g{sichtbar}{' AND' if sichtbar else ' WHERE'} g.aufgenommen<>'' ORDER BY j DESC")]
    ress = [r[0] for r in con.execute(f"SELECT DISTINCT g.ressort FROM regierung_galerie g{sichtbar}")]

    def auswahl(name, werte, aktuell, leer):
        return (f'<select name="{name}"><option value="">{esc(leer)}</option>'
                + "".join(f'<option value="{esc(w)}"{" selected" if w == aktuell else ""}>{esc(t)}</option>' for w, t in werte) + "</select>")
    form = (f'<form class="rg-form gl-filter" action="{PFAD}" role="search">'
            f'<label>Suchen<input type="search" name="q" value="{esc(f["q"])}" placeholder="Titel, Person, Ort …"></label>'
            f'<label>Person{auswahl("person", [(p, p) for p in alle_personen], f["person"], "Alle Personen")}</label>'
            f'<label>Ort{auswahl("ort", [(o, o) for o in alle_orte], f["ort"], "Alle Orte")}</label>'
            f'<label>Ministerium{auswahl("ressort", [(r or "regierung", namen.get(r, r)) for r in sorted(ress, key=lambda x: namen.get(x, x))], "regierung" if f["ressort"] == "" else (f["ressort"] or ""), "Alle")}</label>'
            f'<label>Jahr{auswahl("jahr", [(j, j) for j in jahre], f["jahr"], "Alle Jahre")}</label>'
            f'<button class="btn" type="submit">{ic("search")}Suchen</button></form>')
    pillen = []
    for schl, sym, text in (("q", "search", f"„{f['q']}“"), ("person", "user", f["person"]), ("ort", "map-pin", f["ort"]),
                            ("ressort", "landmark", namen.get(f["ressort"] or "", "") if f["ressort"] is not None else ""), ("jahr", "calendar", f["jahr"])):
        if f.get(schl) not in (None, ""):
            pillen.append(f'<a class="gl-pille" href="{esc(_url(f, **{schl: None}))}" title="Filter entfernen">{ic(sym)}{esc(text)}{ic("x")}</a>')
    aktiv = (f'<div class="gl-aktiv">{len(treffer)} {"Bild" if len(treffer) == 1 else "Bilder"} · {"".join(pillen)}'
             f'<a href="{PFAD}">Alle Filter entfernen</a></div>') if pillen else ""
    knopf = (f'<p>{R.modal_knopf("gl-hochladen", "Bilder hochladen", "upload", "btn")}</p>'
             + hochladen_sheet(request, k, await _personenliste(request))) if bearb else ""
    if ausschnitt:
        raster = '<div class="gl-raster">' + "".join(kachel(z, pers[z["id"]], not z["sichtbar"]) for z in ausschnitt) + "</div>"
    else:
        raster = '<p class="leer">' + ("Keine Bilder zu dieser Suche." if pillen else "Noch keine Bilder in der Galerie.") + "</p>"
    blatt = ""
    if n_seiten > 1:
        blatt = '<nav class="gl-seiten" aria-label="Seiten">' + "".join(
            f"<span>{i}</span>" if i == seite else f'<a href="{esc(_url(f, seite=i))}">{i}</a>' for i in range(1, n_seiten + 1)) + "</nav>"
    inhalt = (CSS + R.kopf("Bildergalerie", "Bilder der Reichsregierung und ihrer Ministerien: Termine, Besuche, Zeremonien und Amtsgeschäfte. "
                                            "Suchen Sie nach Personen, Orten, Ministerien oder Jahren.", "Die Reichsregierung")
              + knopf + form + aktiv + raster + blatt)
    return R.rahmen(request, k, "Bildergalerie", "r-galerie", inhalt, cache="private, no-cache", q=f["q"])


def _darf_sehen(k, z):
    return bool(z) and (z["sichtbar"] or darf_bearbeiten(k, z))


async def ansicht(request):
    k = await anmeldung.konto(request)
    con = request.app["db"]
    z = _bild(con, int(request.match_info["id"]))
    if not _darf_sehen(k, z):
        raise web.HTTPNotFound(text="Bild nicht gefunden.")
    personen = _personen(con, [z["id"]])[z["id"]]
    namen = _ressort_namen()
    reihe = [x["id"] for x in suchen(con, {}, mit_versteckten=False)]
    vor = nach = None
    if z["id"] in reihe:
        i = reihe.index(z["id"])
        vor = reihe[i - 1] if i > 0 else None
        nach = reihe[i + 1] if i + 1 < len(reihe) else None
    angaben = []
    if z["aufgenommen"]:
        angaben.append(("Aufgenommen", f'<a class="gl-pille" href="{esc(_url({}, jahr=z["aufgenommen"][:4]))}">{ic("calendar")}{esc(_datum(z["aufgenommen"]))}</a>'))
    if z["ort"]:
        angaben.append(("Ort", f'<a class="gl-pille" href="{esc(_url({}, ort=z["ort"]))}">{ic("map-pin")}{esc(z["ort"])}</a>'))
    if personen:
        angaben.append(("Personen", "".join(f'<a class="gl-pille" href="{esc(_url({}, person=p))}">{ic("user")}{esc(p)}</a>' for p in personen)))
    angaben.append(("Ministerium", f'<a class="gl-pille" href="{esc(_url({}, ressort=z["ressort"]))}">{ic("landmark")}{esc(namen.get(z["ressort"], z["ressort"]))}</a>'))
    if z["fotograf"]:
        angaben.append(("Foto", f'<span>{ic("camera")} {esc(z["fotograf"])}</span>'))
    dl = '<dl class="gl-angaben">' + "".join(f"<div><dt>{a}</dt><dd>{w}</dd></div>" for a, w in angaben) + "</dl>"
    werkzeuge = ""
    if darf_bearbeiten(k, z):
        werkzeuge = (f'<div class="rg-knoepfe" style="margin-top:14px"><a class="btn zweit" href="{PFAD}{z["id"]}/bearbeiten/">{ic("pencil")}Bearbeiten</a>'
                     + ("" if z["sichtbar"] else '<span class="gl-hilfe">Versteckt – nur für die Redaktion sichtbar</span>') + "</div>")
    blaettern = ('<div class="gl-blaettern">'
                 + (f'<a class="btn zweit" href="{PFAD}{vor}/">{ic("arrow-left")}Vorheriges</a>' if vor else "<span></span>")
                 + f'<a class="btn zweit" href="{PFAD}">{ic("layout-grid")}Alle Bilder</a>'
                 + (f'<a class="btn zweit" href="{PFAD}{nach}/">Nächstes{ic("arrow-right")}</a>' if nach else "<span></span>") + "</div>")
    beschr = "".join(f"<p>{esc(a)}</p>" for a in z["beschreibung"].split("\n\n") if a.strip())
    inhalt = (CSS + R.kopf(z["titel"] or "Ohne Titel")
              + f'<div class="gl-detail"><div><a class="gl-gross" href="{datei_url(z, "g")}" target="_blank" rel="noopener">'
              f'<img src="{datei_url(z, "g")}" alt="{esc(z["titel"] or "Bild")}" width="{z["breite"]}" height="{z["hoehe"]}"></a>'
              f'{f"<div class=rg-text>{beschr}</div>" if beschr else ""}{blaettern}</div><aside>{dl}{werkzeuge}</aside></div>')
    return R.rahmen(request, k, z["titel"] or "Bild", "r-galerie", inhalt, krumen=[("Bildergalerie", PFAD), (z["titel"] or "Bild", None)],
                    cache="private, no-cache")


async def datei(request):
    bid, g = request.match_info["id"], request.match_info["g"]
    con = request.app["db"]
    z = _bild(con, int(bid))
    if not z:
        raise web.HTTPNotFound()
    if not z["sichtbar"]:
        k = await anmeldung.konto(request)
        if not darf_bearbeiten(k, z):
            raise web.HTTPNotFound()
    p = _pfad(bid, g)
    if not os.path.isfile(p):
        raise web.HTTPNotFound()
    return web.FileResponse(p, headers={"Cache-Control": "public, max-age=604800" if z["sichtbar"] else "private, no-store"})


# ---------------------------------------------------------------- Redaktion

def _ressort_auswahl(k, aktuell):
    namen = _ressort_namen()
    rs = leitungs_ressorts(k)
    if aktuell is not None and aktuell not in rs:
        rs = [aktuell] + rs
    return "".join(f'<option value="{esc(r)}"{" selected" if r == aktuell else ""}>{esc(namen.get(r, r))}</option>' for r in rs)


def _angaben_felder(request, k, z, liste):
    w = lambda f, d="": (z[f] if z else d)
    pers = ", ".join(_personen(request.app["db"], [z["id"]])[z["id"]]) if z else ""
    vorschlaege = "".join(f'<option value="{esc(n)}">' for n in sorted(liste))
    return (f'<label>Titel<input name="titel" maxlength="160" value="{esc(w("titel"))}" placeholder="z. B. Empfang im Kronkanzleramt"></label>'
            f'<label>Beschreibung<textarea name="beschreibung" maxlength="4000" style="min-height:110px">{esc(w("beschreibung"))}</textarea></label>'
            f'<label>Personen <span class="gl-hilfe">– mit Komma trennen; Vorschläge aus dem Server</span>'
            f'<input name="personen" maxlength="1000" value="{esc(pers)}" list="gl-personen" autocomplete="off" placeholder="Name, Name …"></label>'
            f'<datalist id="gl-personen">{vorschlaege}</datalist>'
            f'<label>Ort<input name="ort" maxlength="120" value="{esc(w("ort"))}" placeholder="z. B. Kronkanzleramt, Groß-Berlin"></label>'
            f'<label>Aufnahmedatum<input type="date" name="aufgenommen" value="{esc(w("aufgenommen"))}"></label>'
            f'<label>Ministerium<select name="ressort">{_ressort_auswahl(k, z["ressort"] if z else None)}</select></label>'
            f'<label>Foto von<input name="fotograf" maxlength="120" value="{esc(w("fotograf"))}"></label>'
            f'<label style="display:flex;gap:8px;align-items:center;font-weight:400"><input type="checkbox" name="versteckt" value="1"'
            f'{" checked" if z and not z["sichtbar"] else ""} style="width:auto"> Verstecken (nur für die Redaktion sichtbar)</label>')


def _angaben_lesen(form, k, liste, bisher=None):
    ressort = str(form.get("ressort", ""))
    if ressort not in leitungs_ressorts(k) and ressort != bisher:
        raise web.HTTPForbidden(text="Für dieses Ministerium darfst du keine Bilder einstellen.")
    datum = str(form.get("aufgenommen", "")).strip()
    personen = []
    for n in str(form.get("personen", "")).split(","):
        n = " ".join(n.split())[:80]
        if n and n not in personen:
            personen.append(n)
    return {"titel": str(form.get("titel", "")).strip()[:160], "beschreibung": str(form.get("beschreibung", "")).strip()[:4000],
            "ort": " ".join(str(form.get("ort", "")).split())[:120], "aufgenommen": datum if re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum) else "",
            "ressort": ressort, "fotograf": " ".join(str(form.get("fotograf", "")).split())[:120],
            "sichtbar": 0 if form.get("versteckt") else 1}, [(n, liste.get(n)) for n in personen[:30]]


def _personen_setzen(con, bid, personen):
    con.execute("DELETE FROM regierung_galerie_personen WHERE bild_id=?", (bid,))
    con.executemany("INSERT OR IGNORE INTO regierung_galerie_personen (bild_id, name, konto_id) VALUES (?,?,?)", [(bid, n, kid) for n, kid in personen])


SHEET_CSS = """<style>
/* Hochladen als iOS-Sheet (Liquid Glass wie rp_glas): Navigationsleiste Abbrechen | Titel | Hochladen, gruppierte Listen, Schalter */
html:root dialog.gl-sheet{width:min(560px,calc(100vw - 24px));max-height:min(860px,calc(100vh - 40px));border-radius:28px;padding:0;overflow:hidden;
 background:rgba(242,242,247,.9);-webkit-backdrop-filter:saturate(180%) blur(28px);backdrop-filter:saturate(180%) blur(28px);border:1px solid rgba(255,255,255,.7);
 box-shadow:0 30px 80px rgba(16,24,40,.3),inset 0 1px 0 rgba(255,255,255,.9);color:var(--ink)}
html:root dialog.gl-sheet::backdrop{background:rgba(15,17,21,.24);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px)}
html:root dialog.gl-sheet[open]{animation:gl-auf .42s cubic-bezier(.2,.9,.25,1.12) both}
html:root dialog.gl-sheet.zu{animation:gl-ab .22s ease-in both}
@keyframes gl-auf{from{opacity:0;transform:translateY(22px) scale(.96)}to{opacity:1;transform:none}}
@keyframes gl-ab{to{opacity:0;transform:translateY(16px) scale(.97)}}
.gl-sheet form{display:flex;flex-direction:column;max-height:inherit;margin:0}
.gl-navbar{position:relative;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;padding:14px 16px 12px;
 border-bottom:.5px solid rgba(60,60,67,.18);background:rgba(249,249,251,.72);touch-action:none}
.gl-navbar h2{margin:0;padding:0;border:0;font-size:17px;font-weight:600;letter-spacing:-.01em;text-transform:none;color:var(--ink);text-align:center}
.gl-navbar .gl-griff{display:none}
html:root .gl-nav-text{all:unset;cursor:pointer;font-size:17px;color:#0a64d8;padding:4px 2px;border-radius:8px;-webkit-tap-highlight-color:transparent}
html:root .gl-nav-text.stark{font-weight:600;justify-self:end}
html:root .gl-nav-text:disabled{color:rgba(60,60,67,.3);cursor:default}
html:root .gl-nav-text:not(:disabled):active{opacity:.45}
html:root .gl-nav-text:focus-visible{outline:2px solid #0a64d8;outline-offset:2px}
.gl-sheet-inhalt{overflow:auto;padding:18px 16px calc(22px + env(safe-area-inset-bottom));-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
.gl-picker{display:grid;place-items:center;gap:6px;text-align:center;padding:26px 16px;border-radius:14px;background:#fff;cursor:pointer;
 border:1.5px dashed rgba(60,60,67,.22);transition:border-color .2s,background .2s,transform .25s cubic-bezier(.2,.9,.25,1.12)}
.gl-picker:hover,.gl-sheet.ziehen .gl-picker{border-color:#0a64d8;background:#f5f9ff}
.gl-picker:active{transform:scale(.985)}
.gl-picker .gl-picker-ic{width:52px;height:52px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(180deg,#3b8cff,#0a64d8);color:#fff;
 box-shadow:0 6px 16px rgba(10,100,216,.3)}
.gl-picker .gl-picker-ic .icon{width:26px;height:26px}
.gl-picker b{font-size:16px;font-weight:600}.gl-picker small{font-size:13px;color:rgba(60,60,67,.6)}
.gl-sheet.hat-fotos .gl-picker{display:none}
.gl-fotos{display:none;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;border-radius:14px;overflow:hidden}
.gl-sheet.hat-fotos .gl-fotos{display:grid}
.gl-foto{position:relative;aspect-ratio:1;background:#e5e5ea;overflow:hidden;animation:gl-rein .3s cubic-bezier(.2,.9,.25,1.12) both}
@keyframes gl-rein{from{opacity:0;transform:scale(.85)}to{opacity:1;transform:none}}
.gl-foto img{width:100%;height:100%;object-fit:cover;display:block}
html:root .gl-foto .gl-weg{all:unset;position:absolute;top:5px;right:5px;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;cursor:pointer;
 background:rgba(0,0,0,.55);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);color:#fff;box-shadow:0 0 0 1.5px rgba(255,255,255,.85)}
html:root .gl-foto .gl-weg .icon{width:13px;height:13px;stroke-width:3}
.gl-foto img{cursor:pointer}
html:root .gl-foto .gl-marke{all:unset;position:absolute;left:5px;bottom:5px;display:inline-flex;gap:4px;align-items:center;padding:3px 9px 3px 6px;border-radius:999px;
 font-size:11.5px;font-weight:600;color:#fff;background:rgba(255,149,0,.95);cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.2)}
html:root .gl-foto .gl-marke .icon{width:12px;height:12px;stroke-width:2.6}
html:root .gl-foto.fertig .gl-marke{background:rgba(52,199,89,.95)}
.gl-foto.offen::before{content:"";position:absolute;inset:0;box-shadow:inset 0 0 0 3px rgba(255,149,0,.9);pointer-events:none;z-index:1}
/* Platzieren (wie iOS „Bewegen und skalieren“) */
.gl-platz{position:absolute;inset:0;z-index:3;display:flex;flex-direction:column;background:#f2f2f7;animation:gl-rein-r .32s cubic-bezier(.2,.9,.25,1.05) both}
.gl-platz[hidden]{display:none}
.gl-platz.allein{position:static;animation:none;max-height:inherit}
html:root dialog.gl-ausschnitt{width:min(620px,calc(100vw - 24px))}
@keyframes gl-rein-r{from{transform:translateX(36px);opacity:0}to{transform:none;opacity:1}}
.gl-platz-inhalt{overflow:auto;padding:16px 16px calc(22px + env(safe-area-inset-bottom))}
.gl-platz-zahl{margin:0 4px 10px;font-size:13px;color:rgba(60,60,67,.6);text-transform:uppercase;letter-spacing:.02em}
.gl-rahmen{position:relative;aspect-ratio:4/3;border-radius:14px;overflow:hidden;background:#1c1c1e;touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none;outline:none}
.gl-rahmen:focus-visible{box-shadow:0 0 0 3px #0a64d8}
.gl-rahmen.zieht{cursor:grabbing}
html:root .gl-rahmen img{position:absolute;left:0;top:0;max-width:none;max-height:none;width:auto;height:auto;transform-origin:0 0;pointer-events:none;will-change:transform}
.gl-linien{position:absolute;inset:0;pointer-events:none;opacity:.35;transition:opacity .2s}
.gl-rahmen.zieht .gl-linien{opacity:1}
.gl-linien::before,.gl-linien::after{content:"";position:absolute;border:0 solid rgba(255,255,255,.8)}
.gl-linien::before{top:0;bottom:0;left:33.333%;right:33.333%;border-left-width:1px;border-right-width:1px}
.gl-linien::after{left:0;right:0;top:33.333%;bottom:33.333%;border-top-width:1px;border-bottom-width:1px}
.gl-zoom{display:flex;align-items:center;gap:12px;margin:16px 6px 0;color:rgba(60,60,67,.55)}
.gl-zoom .icon{flex:0 0 auto;width:16px;height:16px}.gl-zoom .icon.gross{width:22px;height:22px}
html:root dialog.gl-sheet .gl-zoom input{flex:1;accent-color:#0a64d8;margin:0;height:28px}
.gl-platz-hilfe{margin:14px 6px 0;font-size:13.5px;line-height:1.45;color:rgba(60,60,67,.65)}
html:root .gl-zentrieren{all:unset;display:block;margin:16px auto 0;padding:9px 18px;border-radius:999px;background:#fff;color:#0a64d8;font-size:15px;font-weight:500;cursor:pointer;
 box-shadow:0 1px 3px rgba(0,0,0,.08)}
html:root .gl-zentrieren:active{opacity:.6}
.gl-foto.unlesbar::after{content:"nicht lesbar";position:absolute;inset:auto 0 0 0;padding:3px;background:rgba(255,59,48,.9);color:#fff;font-size:11px;text-align:center}
.gl-foto.unlesbar img{opacity:0}.gl-foto.unlesbar .gl-marke{display:none}
.gl-foto.zu-gross::after{content:"zu groß";position:absolute;inset:auto 0 0 0;padding:3px;background:rgba(255,59,48,.9);color:#fff;font-size:11px;text-align:center}
html:root .gl-mehr{all:unset;aspect-ratio:1;display:grid;place-items:center;background:#fff;color:#0a64d8;cursor:pointer}
html:root .gl-mehr .icon{width:26px;height:26px}
.gl-zahl{margin:8px 16px 0;font-size:13px;color:rgba(60,60,67,.6)}
.gl-gruppe-titel{margin:22px 16px 6px;font-size:13px;color:rgba(60,60,67,.6);text-transform:uppercase;letter-spacing:.02em}
.gl-gruppe{background:#fff;border-radius:14px;overflow:hidden}
.gl-zeile{position:relative;display:flex;align-items:center;gap:12px;min-height:46px;padding:0 16px;font-size:16px;cursor:text}
.gl-zeile+.gl-zeile::before{content:"";position:absolute;top:0;left:16px;right:0;border-top:.5px solid rgba(60,60,67,.2)}
.gl-zeile>span:first-child{flex:0 0 auto;color:var(--ink);min-width:104px}
.gl-zeile>span small{display:block;font-size:12.5px;color:rgba(60,60,67,.6);margin-top:1px}
html:root dialog.gl-sheet .gl-zeile input,html:root dialog.gl-sheet .gl-zeile select,html:root dialog.gl-sheet textarea,html:root dialog.gl-sheet .gl-chips input{
 all:unset;box-sizing:border-box;flex:1;min-width:0;font-size:16px;color:var(--ink);text-align:right;padding:12px 0;background:transparent}
html:root dialog.gl-sheet .gl-zeile input::placeholder,html:root dialog.gl-sheet textarea::placeholder,html:root dialog.gl-sheet .gl-chips input::placeholder{color:rgba(60,60,67,.3)}
html:root dialog.gl-sheet .gl-zeile select{position:absolute;inset:0;opacity:0;cursor:pointer;padding:0;font-size:16px}
.gl-zeile>.gl-wert{flex:1;min-width:0;text-align:right;color:rgba(60,60,67,.6);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:12px 2px 12px 0}
.gl-wahl{cursor:pointer}.gl-wahl:has(select:focus-visible){box-shadow:inset 0 0 0 2px #0a64d8}
.gl-zeile .gl-chevron{flex:0 0 auto;display:grid;place-items:center;margin-left:-6px;color:rgba(60,60,67,.3);pointer-events:none}
.gl-zeile .gl-chevron .icon{width:16px;height:16px}
html:root dialog.gl-sheet input[type=date]{min-height:22px}
html:root dialog.gl-sheet textarea{display:block;width:100%;text-align:left;padding:12px 16px;min-height:96px;resize:vertical;line-height:1.4}
.gl-chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 12px;min-height:46px;cursor:text}
html:root dialog.gl-sheet .gl-chips input{text-align:left;flex:1 0 140px;padding:6px 4px}
.gl-chip{display:inline-flex;align-items:center;gap:4px;padding:5px 6px 5px 11px;border-radius:999px;background:rgba(10,100,216,.1);color:#0a4fa8;font-size:14.5px;
 animation:gl-rein .25s cubic-bezier(.2,.9,.25,1.12) both}
html:root .gl-chip button{all:unset;width:18px;height:18px;border-radius:50%;display:grid;place-items:center;cursor:pointer;background:rgba(10,100,216,.16)}
html:root .gl-chip button .icon{width:11px;height:11px;stroke-width:3}
/* iOS-Schalter */
html:root dialog.gl-sheet .gl-schalter input{all:unset;-webkit-appearance:none;appearance:none;display:block;flex:0 0 51px;position:relative;width:51px;height:31px;border-radius:999px;background:rgba(120,120,128,.16);
 cursor:pointer;transition:background .25s;padding:0}
html:root dialog.gl-sheet .gl-schalter input::after{content:"";position:absolute;top:2px;left:2px;width:27px;height:27px;border-radius:50%;background:#fff;
 box-shadow:0 3px 8px rgba(0,0,0,.15),0 3px 1px rgba(0,0,0,.06);transition:transform .3s cubic-bezier(.2,.9,.25,1.12)}
html:root dialog.gl-sheet .gl-schalter input:checked{background:#34c759}
html:root dialog.gl-sheet .gl-schalter input:checked::after{transform:translateX(20px)}
html:root dialog.gl-sheet .gl-schalter input:focus-visible{outline:2px solid #0a64d8;outline-offset:2px}
.gl-schalter{justify-content:space-between;cursor:pointer;padding-top:11px;padding-bottom:11px}
.gl-fuss-hinweis{margin:10px 16px 0;font-size:13px;color:rgba(60,60,67,.6);line-height:1.4}
.gl-fehler{margin:0 0 14px;padding:11px 14px;border-radius:12px;background:rgba(255,59,48,.1);color:#c4271d;font-size:14.5px}
.gl-fehler:empty{display:none}
.gl-laeuft{position:absolute;inset:0;display:none;place-items:center;background:rgba(242,242,247,.72);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);z-index:2}
.gl-sheet.sendet .gl-laeuft{display:grid}
.gl-laeuft>div{width:min(280px,80%);text-align:center;display:grid;gap:12px;font-size:15px;color:var(--ink)}
.gl-balken{height:6px;border-radius:3px;background:rgba(120,120,128,.2);overflow:hidden}
.gl-balken i{display:block;height:100%;width:0;border-radius:inherit;background:#0a64d8;transition:width .2s}
@media(max-width:640px){
 html:root dialog.gl-sheet{margin:auto 0 0;width:100vw;max-width:100vw;max-height:94vh;border-radius:28px 28px 0 0;border-bottom:0}
 html:root dialog.gl-sheet[open]{animation:gl-hoch .45s cubic-bezier(.2,.9,.25,1.05) both}
 html:root dialog.gl-sheet.zu{animation:gl-runter .25s ease-in both}
 .gl-navbar{padding-top:22px}
 .gl-navbar .gl-griff{display:block;position:absolute;top:7px;left:50%;width:38px;height:5px;margin-left:-19px;border-radius:3px;background:rgba(60,60,67,.3)}
 .gl-fotos{grid-template-columns:repeat(3,minmax(0,1fr))}
 .gl-zeile>span:first-child{min-width:92px}
}
@keyframes gl-hoch{from{transform:translateY(100%)}to{transform:none}}
@keyframes gl-runter{to{transform:translateY(100%)}}
@media(prefers-reduced-motion:reduce){html:root dialog.gl-sheet[open],html:root dialog.gl-sheet.zu,.gl-foto,.gl-chip{animation:none}}
</style>"""

SHEET_JS = """<script>(function(){
var d=document.getElementById('gl-hochladen');if(!d)return;
var f=d.querySelector('form'),inp=d.querySelector('#gl-dateien'),raster=d.querySelector('.gl-fotos'),mehr=d.querySelector('.gl-mehr'),
 senden=d.querySelector('#gl-senden'),zahl=d.querySelector('.gl-zahl'),fehler=d.querySelector('.gl-fehler'),MAX=+d.dataset.max,GROSS=+d.dataset.gross;
var fotos=[];   /* {datei,url,img,el,w,h,aus} */
function passt(x){return x.datei.size<=GROSS&&!x.kaputt}
function auffrischen(){d.classList.toggle('hat-fotos',fotos.length>0);var ok=fotos.filter(passt),offen=ok.filter(function(x){return !x.aus}).length;
 senden.disabled=!ok.length||offen>0;
 zahl.textContent=fotos.length?(fotos.length===1?'1 Foto':fotos.length+' Fotos')+(ok.length?(offen?' · '+offen+' noch platzieren':' · alle platziert'):'')
  +(fotos.some(function(x){return x.datei.size>GROSS})?' · '+fotos.filter(function(x){return x.datei.size>GROSS}).length+' zu groß':'')+(fotos.some(function(x){return x.kaputt})?' · '+fotos.filter(function(x){return x.kaputt}).length+' nicht lesbar':''):'';
 mehr.style.display=fotos.length>=MAX?'none':''}
function laden(x,cb){if(x.w)cb();else x.img.addEventListener('load',function(){x.w=x.img.naturalWidth;x.h=x.img.naturalHeight;cb()},{once:true})}
function marke(x){var m=x.el.querySelector('.gl-marke');x.el.classList.toggle('offen',!x.aus&&passt(x));x.el.classList.toggle('fertig',!!x.aus);
 m.innerHTML=(x.aus?d.dataset.icheck:d.dataset.imove)+'<span>'+(x.aus?'Platziert':'Platzieren')+'</span>';
 if(x.aus)x.img.style.objectPosition=Math.round((x.aus.x+x.aus.w/2)*100)+'% '+Math.round((x.aus.y+x.aus.h/2)*100)+'%'}
function dazu(liste){var neu=[];[].slice.call(liste).forEach(function(datei){if(fotos.length>=MAX||!/^image\\//.test(datei.type))return;
 var x={datei:datei,url:URL.createObjectURL(datei),aus:null};fotos.push(x);neu.push(x);
 var t=document.createElement('div');t.className='gl-foto'+(datei.size>GROSS?' zu-gross':'');var i=new Image();i.alt='';i.src=x.url;x.img=i;x.el=t;
 i.addEventListener('load',function(){x.w=i.naturalWidth;x.h=i.naturalHeight},{once:true});i.addEventListener('error',function(){x.kaputt=true;t.classList.add('unlesbar');marke(x);auffrischen();var n=fotos.filter(function(y){return passt(y)&&!y.aus})[0];if(!PL.offen()&&n)platzieren(n)},{once:true});t.appendChild(i);
 var m=document.createElement('button');m.type='button';m.className='gl-marke';m.setAttribute('aria-label','Foto platzieren');
 m.onclick=function(){if(passt(x))platzieren(x)};i.onclick=m.onclick;t.appendChild(m);
 var w=document.createElement('button');w.type='button';w.className='gl-weg';w.setAttribute('aria-label','Foto entfernen');w.innerHTML=d.dataset.ix;
 w.onclick=function(){fotos.splice(fotos.indexOf(x),1);URL.revokeObjectURL(x.url);t.remove();auffrischen()};t.appendChild(w);
 raster.insertBefore(t,mehr);marke(x)});auffrischen();var erstes=neu.filter(passt)[0];if(erstes)platzieren(erstes)}
/* Platzieren (Pflicht vor dem Hochladen): Baustein GlPlatz aus PLATZ_JS */
var PL=GlPlatz(d.querySelector('.gl-platz'));
function platzieren(x){laden(x,function(){var ok=fotos.filter(passt);
 PL.oeffnen(x,'Foto '+(ok.indexOf(x)+1)+' von '+ok.length,function(aus){x.aus=aus;marke(x);auffrischen();
  var naechstes=fotos.filter(function(y){return passt(y)&&!y.aus})[0];if(naechstes)platzieren(naechstes);else PL.zu()})})}
inp.addEventListener('change',function(){dazu(inp.files);inp.value=''});
mehr.addEventListener('click',function(){inp.click()});
['dragenter','dragover'].forEach(function(n){d.addEventListener(n,function(e){if(e.dataTransfer&&[].indexOf.call(e.dataTransfer.types,'Files')>=0){e.preventDefault();d.classList.add('ziehen')}})});
d.addEventListener('dragleave',function(e){if(e.target===d)d.classList.remove('ziehen')});
d.addEventListener('drop',function(e){if(e.dataTransfer&&e.dataTransfer.files.length){e.preventDefault();d.classList.remove('ziehen');dazu(e.dataTransfer.files)}});
d.querySelectorAll('.gl-wahl').forEach(function(z){var s=z.querySelector('select'),w=z.querySelector('.gl-wert');
 function zeigen(){w.textContent=s.options[s.selectedIndex]?s.options[s.selectedIndex].text:''}s.addEventListener('change',zeigen);zeigen()});
/* Personen als Chips */
var chips=d.querySelector('.gl-chips'),pin=chips.querySelector('input'),pversteckt=d.querySelector('input[name=personen]'),namen=[];
function pschreiben(){pversteckt.value=namen.join(', ')}
function chip(n){n=n.replace(/\\s+/g,' ').trim();if(!n||namen.indexOf(n)>=0)return;namen.push(n);var c=document.createElement('span');c.className='gl-chip';c.textContent=n;
 var x=document.createElement('button');x.type='button';x.setAttribute('aria-label',n+' entfernen');x.innerHTML=d.dataset.ix;
 x.onclick=function(){namen.splice(namen.indexOf(n),1);c.remove();pschreiben()};c.appendChild(x);chips.insertBefore(c,pin);pschreiben()}
f.addEventListener('keydown',function(e){if(e.key==='Enter'&&e.target.tagName==='INPUT')e.preventDefault()});   /* Enter schickt nie ab, nur der Knopf */
pin.addEventListener('keydown',function(e){if((e.key==='Enter'||e.key===',')&&pin.value.trim()){e.preventDefault();chip(pin.value);pin.value=''}
 else if(e.key==='Backspace'&&!pin.value&&namen.length){chips.querySelectorAll('.gl-chip')[namen.length-1].querySelector('button').click()}});
pin.addEventListener('input',function(){var o=d.querySelector('#gl-personen option[value="'+pin.value.replace(/"/g,'\\\\"')+'"]');if(o){chip(pin.value);pin.value=''}});
pin.addEventListener('blur',function(){if(pin.value.trim()){chip(pin.value);pin.value=''}});
chips.addEventListener('click',function(e){if(e.target===chips)pin.focus()});
/* Schließen mit Animation (Abbrechen, Esc, Wischen nach unten) */
function zu(){if(d.classList.contains('sendet'))return;d.classList.add('zu');setTimeout(function(){d.classList.remove('zu');d.style.transform='';d.close()},230)}
d.querySelector('[data-gl-zu]').addEventListener('click',function(e){e.stopPropagation();zu()});
d.addEventListener('cancel',function(e){e.preventDefault();if(PL.offen()){PL.zu();return}zu()});
d.addEventListener('click',function(e){if(e.target!==d)return;var r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom){e.stopPropagation();zu()}},true);
var leiste=d.querySelector('.gl-navbar'),y0=null,dy=0;
leiste.addEventListener('touchstart',function(e){if(e.target.closest('button'))return;y0=e.touches[0].clientY;dy=0;d.style.transition='none'},{passive:true});
leiste.addEventListener('touchmove',function(e){if(y0===null)return;dy=Math.max(0,e.touches[0].clientY-y0);d.style.transform='translateY('+dy+'px)'},{passive:true});
leiste.addEventListener('touchend',function(){if(y0===null)return;y0=null;d.style.transition='transform .3s cubic-bezier(.2,.9,.25,1.05)';
 if(dy>110){d.style.transform='translateY(100%)';setTimeout(function(){d.style.transition='';d.style.transform='';d.close()},280)}else{d.style.transform=''}});
/* Senden mit Fortschritt */
f.addEventListener('submit',function(e){if(!window.FormData||!window.XMLHttpRequest)return;e.preventDefault();if(pin.value.trim()){chip(pin.value);pin.value=''}
 var ok=fotos.filter(passt);if(!ok.length)return;var offen=ok.filter(function(x){return !x.aus})[0];if(offen){platzieren(offen);return}fehler.textContent='';
 var fd=new FormData(f);fd.delete('bilder');ok.forEach(function(x){fd.append('bilder',x.datei,x.datei.name);
  fd.append('ausschnitt',[x.aus.x,x.aus.y,x.aus.w,x.aus.h].map(function(n){return n.toFixed(5)}).join(','))});
 var x=new XMLHttpRequest(),balken=d.querySelector('.gl-balken i'),text=d.querySelector('.gl-laeuft span');x.open('POST',f.action);
 x.upload.onprogress=function(ev){if(ev.lengthComputable){var p=Math.round(ev.loaded/ev.total*100);balken.style.width=p+'%';text.textContent=p<100?'Wird hochgeladen … '+p+' %':'Wird verarbeitet …'}};
 x.onload=function(){if(x.status>=200&&x.status<400&&x.responseURL&&!/[?&]f=/.test(x.responseURL)){location.href=x.responseURL;return}
  d.classList.remove('sendet');var m=/[?&]f=([^&#]*)/.exec(x.responseURL||'');
  fehler.textContent=m?decodeURIComponent(m[1]):(x.status===413?'Die Bilder sind zusammen zu groß.':'Das Hochladen hat nicht geklappt ('+x.status+').');d.querySelector('.gl-sheet-inhalt').scrollTop=0};
 x.onerror=function(){d.classList.remove('sendet');fehler.textContent='Keine Verbindung – bitte erneut versuchen.'};
 d.classList.add('sendet');balken.style.width='0';text.textContent='Wird hochgeladen …';x.send(fd)});
auffrischen()})()</script>"""


PLATZ_JS = """<script>/* Ausschnitt platzieren wie iOS „Bewegen und skalieren“: Foto im 4:3-Rahmen verschieben (Ziehen, Pfeiltasten) und zoomen
   (zwei Finger, Mausrad, Regler 1–4×). GlPlatz(P).oeffnen({url,w,h,aus}, Überschrift, fertig(aus)) – aus = {x,y,w,h} als Anteile am Bild. */
window.GlPlatz=window.GlPlatz||function(P){
var RA=P.querySelector('.gl-rahmen'),PI=RA.querySelector('img'),ZO=P.querySelector('.gl-zoom input'),akt=null,fertig=null,s0=1,z=1,tx=0,ty=0,zeiger={};
function box(){var r=RA.getBoundingClientRect();return {width:RA.clientWidth,height:RA.clientHeight,left:r.left,top:r.top}}   /* Layoutgröße, nicht die gerade animierte */
function grenzen(){var r=box(),s=s0*z;tx=Math.min(0,Math.max(r.width-akt.w*s,tx));ty=Math.min(0,Math.max(r.height-akt.h*s,ty))}
function zeichnen(){PI.style.transform='translate('+tx+'px,'+ty+'px) scale('+(s0*z)+')'}
function zoomen(nz,px,py){if(!akt)return;var r=box();if(px==null){px=r.width/2;py=r.height/2}var alt=s0*z;nz=Math.max(1,Math.min(4,nz));var neu=s0*nz;
 tx=px-(px-tx)*neu/alt;ty=py-(py-ty)*neu/alt;z=nz;ZO.value=z;grenzen();zeichnen()}
function mitte(){if(!akt)return;var r=box(),s=s0*z;tx=(r.width-akt.w*s)/2;ty=(r.height-akt.h*s)/2;grenzen();zeichnen()}
function oeffnen(x,titel,cb){akt=x;fertig=cb;PI.src=x.url;PI.style.width=x.w+'px';PI.style.height=x.h+'px';P.hidden=false;
 P.querySelector('.gl-platz-zahl').textContent=titel||'';
 requestAnimationFrame(function(){var r=box();s0=Math.max(r.width/x.w,r.height/x.h);
  if(x.aus){z=Math.max(1,Math.min(4,r.width/(x.aus.w*x.w)/s0));var s=s0*z;tx=-x.aus.x*x.w*s;ty=-x.aus.y*x.h*s;ZO.value=z;grenzen();zeichnen()}
  else{z=1;ZO.value=1;mitte()}RA.focus({preventScroll:true})})}
function zu(){P.hidden=true;akt=null;zeiger={}}
P.querySelector('[data-platz-zu]').addEventListener('click',zu);
P.querySelector('[data-platz-ok]').addEventListener('click',function(){if(!akt)return;var r=box(),s=s0*z,x=akt;
 fertig({x:-tx/s/x.w,y:-ty/s/x.h,w:r.width/s/x.w,h:r.height/s/x.h})});
P.querySelector('.gl-zentrieren').addEventListener('click',mitte);
ZO.addEventListener('input',function(){zoomen(+ZO.value)});
RA.addEventListener('pointerdown',function(e){RA.setPointerCapture(e.pointerId);zeiger[e.pointerId]={x:e.clientX,y:e.clientY};RA.classList.add('zieht')});
RA.addEventListener('pointermove',function(e){var p=zeiger[e.pointerId];if(!p||!akt)return;var ids=Object.keys(zeiger);
 if(ids.length===1){tx+=e.clientX-p.x;ty+=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;grenzen();zeichnen()}
 else{var a=zeiger[ids[0]],b=zeiger[ids[1]],d0=Math.hypot(a.x-b.x,a.y-b.y);p.x=e.clientX;p.y=e.clientY;var d1=Math.hypot(a.x-b.x,a.y-b.y),r=box();
  if(d0>0)zoomen(z*d1/d0,(a.x+b.x)/2-r.left,(a.y+b.y)/2-r.top)}});
function los(e){delete zeiger[e.pointerId];if(!Object.keys(zeiger).length)RA.classList.remove('zieht')}
RA.addEventListener('pointerup',los);RA.addEventListener('pointercancel',los);
RA.addEventListener('wheel',function(e){if(!akt)return;e.preventDefault();var r=box();zoomen(z*Math.exp(-e.deltaY*0.0015),e.clientX-r.left,e.clientY-r.top)},{passive:false});
RA.addEventListener('keydown',function(e){if(!akt)return;var k={ArrowLeft:[12,0],ArrowRight:[-12,0],ArrowUp:[0,12],ArrowDown:[0,-12]}[e.key];
 if(k){e.preventDefault();tx+=k[0];ty+=k[1];grenzen();zeichnen()}else if(e.key==='+'||e.key==='='){e.preventDefault();zoomen(z*1.1)}else if(e.key==='-'){e.preventDefault();zoomen(z/1.1)}});
addEventListener('resize',function(){if(akt&&!P.hidden){var r=box(),alt=s0;s0=Math.max(r.width/akt.w,r.height/akt.h);tx*=s0/alt;ty*=s0/alt;grenzen();zeichnen()}});
return {oeffnen:oeffnen,zu:zu,offen:function(){return !P.hidden}}};</script>"""


def platz_html(titel="Platzieren", ok="Fertig", hilfe="", versteckt=True, klasse=""):
    """Ansicht „Platzieren“ (Rahmen 4:3, Zoomregler, Zentrieren) – für das Hochladen-Sheet und „Ausschnitt ändern“."""
    gross = ic("image").replace('"icon"', '"icon gross"')
    return (f'<div class="gl-platz{" " + klasse if klasse else ""}"{" hidden" if versteckt else ""} role="group" aria-labelledby="gl-platz-t-{klasse or "neu"}">'
            f'<header class="gl-navbar"><span class="gl-griff" aria-hidden="true"></span><button type="button" class="gl-nav-text" data-platz-zu>Abbrechen</button>'
            f'<h2 id="gl-platz-t-{klasse or "neu"}">{esc(titel)}</h2><button type="button" class="gl-nav-text stark" data-platz-ok>{esc(ok)}</button></header>'
            '<div class="gl-platz-inhalt"><p class="gl-platz-zahl"></p>'
            '<div class="gl-rahmen" tabindex="0" aria-label="Ausschnitt: ziehen zum Verschieben, Pfeiltasten verschieben, Plus und Minus zoomen">'
            '<img alt="" draggable="false"><div class="gl-linien"></div></div>'
            f'<div class="gl-zoom">{ic("image")}<input type="range" min="1" max="4" step="0.01" value="1" aria-label="Zoom">{gross}</div>'
            f'<p class="gl-platz-hilfe">Ziehe das Foto, bis der Ausschnitt sitzt; zoomen mit zwei Fingern, dem Mausrad oder dem Regler. {esc(hilfe)}</p>'
            '<button type="button" class="gl-zentrieren">Zentrieren</button></div></div>')


def hochladen_sheet(request, k, liste):
    """Hochladen als iOS-Sheet (<dialog id=gl-hochladen>), geöffnet über modal_knopf oder ?modal=gl-hochladen; öffnet sich nach einem Fehler (?f=) von selbst."""
    vorschlaege = "".join(f'<option value="{esc(n)}">' for n in sorted(liste))
    chevron = f'<span class="gl-chevron">{ic("chevron-right")}</span>'
    f = request.query.get("f") if request.query.get("modal") == "gl-hochladen" else ""
    return (SHEET_CSS
            + f'<dialog class="rw-modal gl-sheet" id="gl-hochladen" data-bei-fehler aria-labelledby="gl-hochladen-t" data-max="{MAX_BILDER}" '
            f'data-gross="{MAX_DATEI}" data-ix="{esc(ic("x"))}" data-imove="{esc(ic("move"))}" data-icheck="{esc(ic("check"))}">'
            f'<form method="post" action="{PFAD}hochladen/" enctype="multipart/form-data">{R.csrf_feld(request)}'
            '<header class="gl-navbar"><span class="gl-griff" aria-hidden="true"></span>'
            '<button type="button" class="gl-nav-text" data-gl-zu>Abbrechen</button><h2 id="gl-hochladen-t">Neue Bilder</h2>'
            '<button type="submit" class="gl-nav-text stark" id="gl-senden" disabled>Hochladen</button></header>'
            '<div class="gl-sheet-inhalt">'
            f'<div class="gl-fehler" role="alert">{esc(f or "")}</div>'
            f'<label class="gl-picker" for="gl-dateien"><span class="gl-picker-ic">{ic("image")}</span><b>Fotos auswählen</b>'
            f'<small>oder hierher ziehen · bis zu {MAX_BILDER} Fotos, je höchstens 25 MB</small></label>'
            '<input type="file" name="bilder" id="gl-dateien" accept="image/jpeg,image/png,image/webp" multiple style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none" tabindex="-1">'
            f'<div class="gl-fotos"><button type="button" class="gl-mehr" aria-label="Weitere Fotos">{ic("plus")}</button></div>'
            '<p class="gl-zahl" aria-live="polite"></p>'
            '<p class="gl-gruppe-titel">Angaben für alle Fotos</p><div class="gl-gruppe">'
            '<label class="gl-zeile"><span>Titel</span><input name="titel" maxlength="160" placeholder="Optional"></label>'
            '<label class="gl-zeile"><span>Ort</span><input name="ort" maxlength="120" placeholder="z. B. Kronkanzleramt"></label>'
            '<label class="gl-zeile"><span>Datum</span><input type="date" name="aufgenommen"></label>'
            f'<label class="gl-zeile gl-wahl"><span>Ministerium</span><span class="gl-wert"></span><select name="ressort" aria-label="Ministerium">{_ressort_auswahl(k, None)}</select>{chevron}</label>'
            '<label class="gl-zeile"><span>Foto von</span><input name="fotograf" maxlength="120" placeholder="Optional"></label></div>'
            '<p class="gl-gruppe-titel">Personen auf den Fotos</p><div class="gl-gruppe"><div class="gl-chips">'
            '<input list="gl-personen" autocomplete="off" placeholder="Name eingeben …" aria-label="Person hinzufügen"></div></div>'
            f'<input type="hidden" name="personen"><datalist id="gl-personen">{vorschlaege}</datalist>'
            '<p class="gl-gruppe-titel">Beschreibung</p><div class="gl-gruppe">'
            '<textarea name="beschreibung" maxlength="4000" placeholder="Was ist zu sehen?" aria-label="Beschreibung"></textarea></div>'
            '<div class="gl-gruppe" style="margin-top:22px"><label class="gl-zeile gl-schalter"><span>Verstecken<small>Nur für die Redaktion sichtbar</small></span>'
            '<input type="checkbox" name="versteckt" value="1" role="switch"></label></div>'
            '<p class="gl-fuss-hinweis">Jedes Foto musst du vor dem Hochladen platzieren: Der Ausschnitt bestimmt, wie es in der Galerie und auf den Seiten '
            'der Ministerien erscheint. Fotos werden verkleinert und ohne Standortdaten gespeichert.</p>'
            '</div>'
            + platz_html(hilfe="So erscheint es in der Galerie. In der Großansicht bleibt das ganze Foto sichtbar.")
            + '<div class="gl-laeuft" aria-live="polite"><div><span>Wird hochgeladen …</span><div class="gl-balken"><i></i></div></div></div>'
            "</form></dialog>" + PLATZ_JS + SHEET_JS)


async def hochladen_seite(request):
    """Alte Adresse: öffnet die Galerie mit dem Hochladen-Sheet."""
    raise web.HTTPFound(PFAD + "?modal=gl-hochladen")


async def hochladen(request):
    request._client_max_size = MAX_ANFRAGE   # nur hier große Uploads zulassen (nginx: location = /regierung/galerie/hochladen/)
    k, form = await R.post_pruefen(request, darf_hochladen)
    con = request.app["db"]
    liste = await _personenliste(request)
    angaben, personen = _angaben_lesen(form, k, liste)
    dateien = [d for d in form.getall("bilder", []) if hasattr(d, "file")][:MAX_BILDER]
    if not dateien:
        R.weiter(PFAD + "?modal=gl-hochladen", f="Bitte mindestens ein Bild auswählen.")
    ausschnitte = [ausschnitt_lesen(a) for a in form.getall("ausschnitt", [])]
    if len(ausschnitte) != len(dateien) or not all(ausschnitte):
        R.weiter(PFAD + "?modal=gl-hochladen", f="Bitte jedes Foto platzieren, bevor du es hochlädst.")
    neu, fehler = [], []
    for d, aus in zip(dateien, ausschnitte):
        roh = d.file.read(MAX_DATEI + 1)
        if len(roh) > MAX_DATEI:
            fehler.append(f"{d.filename}: zu groß")
            continue
        erg = _aufbereiten(roh, aus)
        if not erg:
            fehler.append(f"{d.filename}: kein lesbares Bild")
            continue
        gross, klein, w, h = erg
        titel = angaben["titel"] or os.path.splitext(os.path.basename(d.filename or ""))[0][:160]
        cur = con.execute("INSERT INTO regierung_galerie (titel, beschreibung, ort, aufgenommen, ressort, fotograf, breite, hoehe, sichtbar, erstellt, autor_id, autor_name, "
                          "aus_x, aus_y, aus_b, aus_h) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (titel, angaben["beschreibung"], angaben["ort"], angaben["aufgenommen"], angaben["ressort"], angaben["fotograf"], w, h,
                           angaben["sichtbar"], int(time.time()), k["id"], k["name"], *aus))
        bid = cur.lastrowid
        with open(_pfad(bid, "g"), "wb") as fh:
            fh.write(gross)
        with open(_pfad(bid, "k"), "wb") as fh:
            fh.write(klein)
        _personen_setzen(con, bid, personen)
        neu.append(bid)
    con.commit()
    if not neu:
        R.weiter(PFAD + "?modal=gl-hochladen", f="Nichts hochgeladen. " + "; ".join(fehler))
    text = f"{len(neu)} {'Bild' if len(neu) == 1 else 'Bilder'} hochgeladen." + (" Nicht übernommen: " + "; ".join(fehler) if fehler else "")
    R.weiter(f"{PFAD}{neu[0]}/" if len(neu) == 1 else PFAD, m=text)


async def bearbeiten_seite(request):
    k = await R.konto_oder_login(request)
    con = request.app["db"]
    z = _bild(con, int(request.match_info["id"]))
    if not z or not darf_bearbeiten(k, z):
        raise web.HTTPForbidden(text="Dieses Bild darfst du nicht bearbeiten.")
    liste = await _personenliste(request)
    form = (f'<div class="gl-detail"><form class="rg-form" method="post" action="{PFAD}{z["id"]}/bearbeiten/">{R.csrf_feld(request)}'
            + _angaben_felder(request, k, z, liste)
            + f'<div class="rg-knoepfe"><button class="btn" type="submit">Speichern</button><a class="btn zweit" href="{PFAD}{z["id"]}/">Abbrechen</a></div></form>'
            f'<aside>{_ausschnitt_block(request, z)}'
            f'<form method="post" action="{PFAD}{z["id"]}/loeschen" onsubmit="return confirm(\'Bild endgültig löschen?\')" style="margin-top:14px">{R.csrf_feld(request)}'
            f'<button class="btn gefahr" type="submit">{ic("trash-2")}Bild löschen</button></form></aside></div>')
    return R.rahmen(request, k, "Bild bearbeiten", "r-galerie", CSS + R.kopf("Bild bearbeiten", "", "Bildergalerie") + form,
                    krumen=[("Bildergalerie", PFAD), (z["titel"] or "Bild", f'{PFAD}{z["id"]}/'), ("Bearbeiten", None)])


def _ausschnitt_block(request, z):
    """Vorschau in der Galerie + „Ausschnitt ändern“ (iOS-Sheet mit Platzieren); speichert über POST <id>/ausschnitt."""
    platziert = z.get("aus_x") is not None
    aus = (f'{{"x":{z["aus_x"]},"y":{z["aus_y"]},"w":{z["aus_b"]},"h":{z["aus_h"]}}}' if platziert else "null")
    return (SHEET_CSS
            + f'<p class="gl-hilfe" style="margin:0 0 6px">Vorschau in der Galerie{"" if platziert else " – noch nicht platziert"}</p>'
            f'<img src="{datei_url(z)}" alt="" style="width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:var(--r)">'
            f'<p style="margin:10px 0 0"><button type="button" class="btn{" zweit" if platziert else ""}" id="gl-aus-auf">{ic("move")}Ausschnitt ändern</button></p>'
            f'<dialog class="rw-modal gl-sheet gl-ausschnitt" id="gl-ausschnitt" aria-labelledby="gl-platz-t-allein">'
            f'<form method="post" action="{PFAD}{z["id"]}/ausschnitt">{R.csrf_feld(request)}<input type="hidden" name="ausschnitt">'
            + platz_html("Ausschnitt", "Sichern", "So erscheint das Foto in der Galerie und auf den Seiten der Ministerien.", versteckt=False, klasse="allein")
            + "</form></dialog>" + PLATZ_JS
            + '<script>(function(){var d=document.getElementById("gl-ausschnitt"),f=d.querySelector("form"),PL=GlPlatz(d.querySelector(".gl-platz"));'
            f'var bild={{url:{json.dumps(datei_url(z, "g"))},w:{int(z["breite"])},h:{int(z["hoehe"])},aus:{aus}}};'
            'function zu(){d.classList.add("zu");setTimeout(function(){d.classList.remove("zu");d.close()},230)}'
            'document.getElementById("gl-aus-auf").addEventListener("click",function(){d.showModal();'
            'PL.oeffnen(bild,"",function(a){f.ausschnitt.value=[a.x,a.y,a.w,a.h].map(function(n){return n.toFixed(5)}).join(",");f.submit()})});'
            'd.querySelector("[data-platz-zu]").addEventListener("click",function(e){e.stopPropagation();zu()});'
            'd.addEventListener("cancel",function(e){e.preventDefault();zu()});'
            'd.addEventListener("click",function(e){if(e.target===d){e.stopPropagation();zu()}},true);'
            'if(/[?&]ausschnitt=1/.test(location.search))document.getElementById("gl-aus-auf").click()})()</script>')


async def ausschnitt_speichern(request):
    k, form = await R.post_pruefen(request)
    con = request.app["db"]
    z = _bild(con, int(request.match_info["id"]))
    if not z or not darf_bearbeiten(k, z):
        raise web.HTTPForbidden(text="Dieses Bild darfst du nicht bearbeiten.")
    aus = ausschnitt_lesen(form.get("ausschnitt", ""))
    ziel = f'{PFAD}{z["id"]}/bearbeiten/'
    if not aus:
        R.weiter(ziel, f="Der Ausschnitt fehlt – bitte erneut platzieren.")
    from PIL import Image
    try:
        im = Image.open(_pfad(z["id"], "g"))
        im.load()
    except OSError:
        R.weiter(ziel, f="Die Bilddatei fehlt.")
    v = im.convert("RGB").crop(_vorschau_box(im.size[0], im.size[1], aus)).resize(VORSCHAU, Image.LANCZOS)
    v.save(_pfad(z["id"], "k"), "JPEG", quality=82, optimize=True, progressive=True)
    con.execute("UPDATE regierung_galerie SET aus_x=?, aus_y=?, aus_b=?, aus_h=? WHERE id=?", (*aus, z["id"]))
    con.commit()
    R.weiter(ziel, m="Ausschnitt gespeichert.")


async def bearbeiten(request):
    k, form = await R.post_pruefen(request)
    con = request.app["db"]
    z = _bild(con, int(request.match_info["id"]))
    if not z or not darf_bearbeiten(k, z):
        raise web.HTTPForbidden(text="Dieses Bild darfst du nicht bearbeiten.")
    liste = await _personenliste(request)
    angaben, personen = _angaben_lesen(form, k, liste, bisher=z["ressort"])   # das bisherige Ministerium bleibt wählbar
    con.execute("UPDATE regierung_galerie SET titel=?, beschreibung=?, ort=?, aufgenommen=?, ressort=?, fotograf=?, sichtbar=? WHERE id=?",
                (angaben["titel"], angaben["beschreibung"], angaben["ort"], angaben["aufgenommen"], angaben["ressort"], angaben["fotograf"],
                 angaben["sichtbar"], z["id"]))
    _personen_setzen(con, z["id"], personen)
    con.commit()
    R.weiter(f'{PFAD}{z["id"]}/', m="Gespeichert.")


async def loeschen(request):
    k, form = await R.post_pruefen(request)
    con = request.app["db"]
    z = _bild(con, int(request.match_info["id"]))
    if not z or not darf_bearbeiten(k, z):
        raise web.HTTPForbidden(text="Dieses Bild darfst du nicht löschen.")
    con.execute("DELETE FROM regierung_galerie_personen WHERE bild_id=?", (z["id"],))
    con.execute("DELETE FROM regierung_galerie WHERE id=?", (z["id"],))
    con.commit()
    for g in ("g", "k"):
        try:
            os.remove(_pfad(z["id"], g))
        except OSError:
            pass
    R.weiter(PFAD, m="Bild gelöscht.")


# ---------------------------------------------------------------- Anbindung an die Reichsregierung

def _suche(con, q):
    return [("Bild", z["titel"] or "Bild", f'{PFAD}{z["id"]}/') for z in suchen(con, {"q": q})[:20]]


def bilder_von(con, ressort, n=4):
    """Neueste sichtbare Bilder eines Ministeriums (für dessen Startseite)."""
    return suchen(con, {"ressort": ressort})[:n]


def abschnitt(con, ressort):
    zs = bilder_von(con, ressort)
    if not zs:
        return ""
    pers = _personen(con, [z["id"] for z in zs])
    return (CSS + f'<section class="rg-abschnitt"><h2>Bilder <a href="{esc(_url({}, ressort=ressort))}">Alle Bilder</a></h2>'
            f'<div class="gl-raster">{"".join(kachel(z, pers[z["id"]]) for z in zs)}</div></section>')


def registrieren(app):
    """VOR regierung.registrieren_ministerien aufrufen, sonst fängt /regierung/{schl}/ die Galerie ab."""
    einrichten(app["db"])
    r = app.router
    r.add_get(PFAD, uebersicht)
    r.add_get(PFAD + "hochladen/", hochladen_seite)
    r.add_post(PFAD + "hochladen/", hochladen)
    r.add_get(PFAD + "datei/{id:\\d+}-{g:[gk]}.jpg", datei)
    r.add_get(PFAD + "{id:\\d+}/", ansicht)
    r.add_get(PFAD + "{id:\\d+}/bearbeiten/", bearbeiten_seite)
    r.add_post(PFAD + "{id:\\d+}/bearbeiten/", bearbeiten)
    r.add_post(PFAD + "{id:\\d+}/loeschen", loeschen)
    r.add_post(PFAD + "{id:\\d+}/ausschnitt", ausschnitt_speichern)
    R.SUCHE.append(_suche)
    R.GALERIE = abschnitt
