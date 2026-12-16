"""Die Reichsregierung: eigener Webauftritt unter /regierung/ (nginx: /regierung/ → Dienst), losgelöst vom Design der Hauptseite.

Gestaltung wie Amtsseite/Schatzamt (amt.CSS + rp_glas): Seitenleiste mit Logo „Die Reichsregierung“, Kopfzeile mit Pfad und Suche,
Tab-Leiste am Handy. Funktioniert auch ohne Anmeldung (Gastansicht mit „Anmelden“ statt Konto-Box).
Aufbau nach bundesregierung.de:
  /regierung/                     Startseite: Top-Meldung, Newsroom, Die Reichsregierung im Überblick, Die Ressorts, Hinweise der Ressorts
  /regierung/aktuelles/           alle Meldungen (eigene Pressemitteilungen + Meldungen der Ressorts über QUELLEN), Filter nach Art
  /regierung/aktuelles/<id>/      Meldung der Reichsregierung
  /regierung/reichsregierung/     Souverän, Kronkanzler, Kabinett (Leitungen der Reichsbehörden, Namen aus Discord)
  /regierung/ressorts/            alle Reichsbehörden (Daten aus _build/reichsbehoerden.py der Website), /ressorts/<schl>/ Steckbrief
                                  mit Link zum eigenen Webauftritt (Generalkonsulat, Schatzamt) bzw. zur Seite auf der Website
  /regierung/suche/               Suche über Meldungen, Ressorts und die Suchquellen der Ressorts (SUCHE)
  /regierung/intern/              Redaktion (Pressemitteilungen, Reden, Kabinettsbeschlüsse): Kaiser, Kronkanzler, OOC-Admins
Ressorts mit eigenem Webauftritt hängen sich ein (generalkonsulat.py): rahmen(..., portal=…) mit eigener Navigation und Logo,
QUELLEN (Meldungen für den Newsroom), HINWEISE (Kästen auf der Startseite), SUCHE (Treffer für die Suche).
Tabelle regierung_meldungen.
"""
import html
import importlib.util
import json
import os
import re
import secrets
import time
from datetime import datetime

from aiohttp import web

import amt
import anmeldung
import bereiche
import config
import organigramme

esc = html.escape
PFAD = "/regierung/"
LOGO_ORDNER = os.path.join(config.HIER, "amt_logos")
LOGO_SCHLUESSEL = {"kanzlei": "kanzler"}
RUNDE_LOGOS = set()  # 25.11.2026: Crown Estates und Kronstatthalterschaft haben jetzt Logos im Einheitsstil (alte runde in amt_logos/archiv/)   # quadratische/runde Logos ohne Schriftzug daneben: im Kopf mit Namen, in Karten größer   # Ministerium → Logodatei, wenn der Name abweicht


def logo_von(schl):
    """Logoschlüssel eines Ministeriums, wenn es ein Amtslogo gibt (amt_logos/<schl>-kopf.png), sonst None."""
    n = LOGO_SCHLUESSEL.get(schl, schl)
    return n if os.path.isfile(os.path.join(LOGO_ORDNER, n + "-kopf.png")) else None
ROLLE_SOUVERAEN = "1522685953054081054"
MELDUNGSARTEN = {"pressemitteilung": "Pressemitteilung", "artikel": "Artikel", "rede": "Rede", "kabinett": "Kabinettsbeschluss"}
# Ressorts mit eigenem Webauftritt (Schlüssel aus reichsbehoerden.py → Pfad)
WEBAUFTRITTE = {"generalkonsulat": PFAD + "generalkonsulat/", "schatzamt": "/schatzamt/"}
# Leitungsrollen je Ressort (Namen im Kabinett); was fehlt, erscheint ohne Namen
# Reichsamt für die Kronstatthalterschaft (Reichsvertretung): geleitet vom Privatsekretär des Souveräns (= Kronkanzler), dort „Reichskronkommissar“;
# untersteht unmittelbar dem Souverän. Bekommt der Reichskronkommissar eine eigene Discord-Rolle, hier eintragen.
LEITUNG_ROLLEN = {"kanzlei": [amt.ROLLE_KANZLER], "generalkonsulat": ["1522702617833246822"], "kronstatthalterschaft": [amt.ROLLE_KANZLER]}
# Vizekronkanzler = ständiger Vertreter des Kronkanzlers (Nutzervorgabe 25.11.2026: Robin Marc von Schwalben, zugleich Generalkonsul).
# Es gibt dafür keine Discord-Rolle, deshalb Konto-IDs. Porträt: leitung_bilder/vizekanzler.png (Kopie des Generalkonsul-Bildes).
VIZEKANZLER_IDS = ["636314029760970772"]
# Ein Tupel in einer Rollenliste heißt: alle Rollen des Tupels zusammen (siehe hat_rolle).
# Reichsbehörde für das Verkehrswesen (07.12.2026): Behördenrolle + allgemeine Rolle „Generaldirektor“ = Generaldirektor für das Verkehrswesen.
ROLLE_VERKEHRSWESEN = "1579613390895325234"
ROLLE_GENERALDIREKTOR = "1555972124215353445"
LEITUNG_ROLLEN["verkehr"] = [(ROLLE_VERKEHRSWESEN, ROLLE_GENERALDIREKTOR)]
for _b in amt.BEHOERDEN:
    if _b["leitung"]:
        LEITUNG_ROLLEN.setdefault(_b["schl"], _b["leitung"])
LEITUNG_BILDER = os.path.join(config.HIER, "leitung_bilder")   # Porträts: <schl>.(png|webp|jpg) – souveraen, kanzlei, generalkonsulat, polizei …
BILD_ENDUNGEN = (".png", ".webp", ".jpg", ".jpeg")
QUELLEN = []    # fn(con) -> [{titel, kurz, art, zeit, url, quelle}]
HINWEISE = []   # fn(con) -> HTML für die Startseite
SUCHE = []      # fn(con, q) -> [(Art, Titel, URL)]
ORGANE = {}     # Schlüssel -> {name, basis, rollen}: Reichsorgane mit eigenem Webauftritt (organe.py), teilen sich Meldungen und Galerie
GALERIE = None  # fn(con, ressort) -> HTML „Bilder“ für die Startseite eines Ministeriums (regierung_galerie.py)

amt.ICONS.setdefault("globe", '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>')
amt.ICONS.setdefault("newspaper", '<path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/>'
                      '<path d="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/>')
amt.ICONS.setdefault("building", '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/>'
                     '<path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>')
amt.ICONS.setdefault("info", '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>')
amt.ICONS.setdefault("log-in", '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" x2="3" y1="12" y2="12"/>')
amt.ICONS.setdefault("life-buoy", '<circle cx="12" cy="12" r="10"/><path d="m4.93 4.93 4.24 4.24"/><path d="m14.83 9.17 4.24-4.24"/><path d="m14.83 14.83 4.24 4.24"/>'
                     '<path d="m9.17 14.83-4.24 4.24"/><circle cx="12" cy="12" r="4"/>')
amt.ICONS.setdefault("wallet", '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/>'
                     '<path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>')
ic = amt.ic

SCHEMA = """
CREATE TABLE IF NOT EXISTS regierung_meldungen (
    id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, art TEXT NOT NULL DEFAULT 'pressemitteilung', kurz TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'entwurf', autor_id TEXT, autor_name TEXT NOT NULL DEFAULT '',
    erstellt INTEGER NOT NULL, veroeffentlicht INTEGER);
"""

# Inhaltsbausteine im Stil der Amtsseite (Variablen aus amt.CSS: --ink --grau --linie --hell --kopf --akzent --r --ok --warn --rot)
CSS = """<style>
.rg-krumen{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:13.5px;color:var(--grau);min-width:0}
.rg-krumen a{color:var(--grau);text-decoration:none}.rg-krumen a:hover{color:var(--ink)}
.rg-krumen span[aria-current]{color:var(--ink);font-weight:600}
@media(max-width:800px){.rg-krumen{display:none}}
.rg-kopf{margin:0 0 20px}.rg-kopf .rg-art{display:block;margin-bottom:6px}
.rg-lead{font-size:16.5px;color:#454a52;max-width:760px;margin:8px 0 0}
.rg-art{font:600 11.5px/1.2 var(--schrift);letter-spacing:.08em;text-transform:uppercase;color:var(--akzent)}
.rg-datum{font-size:13px;color:var(--grau)}
.rg-held{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);border-radius:calc(var(--r) + 4px);overflow:hidden;background:var(--kopf);color:#fff;
 text-decoration:none;margin:0 0 30px;box-shadow:0 12px 34px -18px rgba(16,24,40,.55)}
.rg-held .rg-held-text{padding:clamp(22px,4vw,40px)}
.rg-held .rg-art{color:#f2c94c}
main .rg-held h2,main .rg-held .rg-held-text h2{border:0!important;color:#fff!important;font-size:clamp(22px,3vw,30px)!important;line-height:1.2!important;margin:10px 0 12px!important;padding:0!important;text-transform:none!important;letter-spacing:-.01em!important;font-weight:650!important;display:block!important}
.rg-held p{color:rgba(255,255,255,.82);margin:0 0 16px;font-size:15.5px}.rg-held .rg-datum{color:rgba(255,255,255,.65)}
.rg-held .rg-held-bild{display:grid;place-items:center;background:radial-gradient(circle at 50% 40%,rgba(255,255,255,.14),transparent 65%);padding:24px}
.rg-held .rg-held-bild img{width:min(100%,250px);height:auto;filter:drop-shadow(1px 0 0 #fff) drop-shadow(-1px 0 0 #fff) drop-shadow(0 1px 0 #fff) drop-shadow(0 -1px 0 #fff)}
.rg-held .rg-knoepfe{margin-top:6px}
html:root .rg-held .btn{background:#fff;color:var(--kopf);border-color:#fff}
html:root .rg-held .btn.zweit{background:transparent;color:#fff;border-color:rgba(255,255,255,.45);box-shadow:none}

@media(max-width:800px){.rg-held{grid-template-columns:1fr}.rg-held .rg-held-bild{display:none}}
.rg-abschnitt{margin:0 0 34px}
.rg-abschnitt>h2{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.rg-abschnitt>h2{flex-wrap:wrap}.rg-abschnitt>h2 a{font-size:13.5px;font-weight:500;text-decoration:none;white-space:nowrap;margin-left:auto}
.rg-karten{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:14px}
.rg-karte{display:flex;flex-direction:column;gap:6px;border:1px solid var(--linie);border-radius:var(--r);padding:16px 18px;color:var(--ink);text-decoration:none;
 background:#fff;transition:border-color .15s,box-shadow .15s,transform .15s}
a.rg-karte:hover{border-color:#c6ccd6;box-shadow:0 8px 22px -14px rgba(16,24,40,.35);transform:translateY(-1px)}
.rg-karte h3{margin:0;font-size:16.5px;line-height:1.3}.rg-karte p{margin:0;color:#50555d;font-size:14px;flex:1}
.rg-karte .rg-logo{height:40px;width:auto;max-width:100%;object-fit:contain;object-position:left;margin-bottom:4px}
.rg-karte .rg-logo.rund{height:58px}
.rg-karte .rg-ic{width:40px;height:40px;border-radius:10px;display:grid;place-items:center;background:var(--hell);color:var(--akzent)}
.rg-mehr{font-size:13.5px;font-weight:600;color:var(--akzent);text-decoration:none;display:inline-flex;gap:6px;align-items:center}
.rg-mehr .icon{width:15px;height:15px}
.rg-liste{list-style:none;margin:0;padding:0;border-top:1px solid var(--linie)}
.rg-liste li{border-bottom:1px solid var(--linie);padding:11px 0;display:flex;gap:14px;justify-content:space-between;align-items:baseline;flex-wrap:wrap}
.rg-liste a{color:var(--ink);text-decoration:none;font-weight:500}.rg-liste a:hover{color:var(--akzent)}
.rg-schnell{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.rg-schnell a{border:1px solid var(--linie);border-radius:999px;padding:6px 14px;font-size:13.5px;color:var(--ink);text-decoration:none;background:#fff}
.rg-schnell a:hover,.rg-schnell a.aktiv{border-color:var(--kopf);background:var(--kopf);color:#fff}
.rg-person{display:flex;gap:14px;align-items:center;border:1px solid var(--linie);border-radius:var(--r);padding:14px 16px;background:#fff}
.rg-person .avatar{width:46px;height:46px;font-size:15px}
.rg-person b{display:block;font-size:15.5px}.rg-person small{display:block;color:var(--grau);font-size:13px}
.rg-text{max-width:760px;font-size:15.5px}.rg-text p{margin:0 0 1em;white-space:pre-line}
.rg-daten{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr);border-top:1px solid var(--linie);margin:0 0 22px;max-width:860px}
.rg-daten dt,.rg-daten dd{margin:0;padding:9px 0;border-bottom:1px solid var(--linie)}.rg-daten dt{color:var(--grau);padding-right:14px}
@media(max-width:560px){.rg-daten{grid-template-columns:1fr}.rg-daten dt{border:0;padding-bottom:0}}
.rg-tab{width:100%;border-collapse:collapse;font-size:14.5px;margin:0 0 20px}
.rg-tab th,.rg-tab td{text-align:left;padding:9px 10px 9px 0;border-bottom:1px solid var(--linie);vertical-align:top}
.rg-tab th{font-weight:600;color:var(--grau);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
@media(max-width:700px){.rg-tab thead{display:none}.rg-tab tr{display:block;border-bottom:1px solid var(--linie);padding:8px 0}.rg-tab td{display:block;border:0;padding:2px 0}}
.rg-form{display:grid;gap:14px;max-width:760px;margin:0 0 24px}
.rg-form label{display:grid;gap:5px;font-weight:600;font-size:13.5px;color:#3d4148}
.rg-form input,.rg-form select,.rg-form textarea{font:inherit;font-weight:400;font-size:15px;padding:9px 11px;border:1px solid var(--linie);background:#fff;color:var(--ink);
 border-radius:8px;width:100%;box-sizing:border-box}
.rg-form textarea{min-height:130px;resize:vertical}.rg-zwei{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media(max-width:640px){.rg-zwei{grid-template-columns:1fr}.rg-form input,.rg-form select,.rg-form textarea{font-size:16px}}
.rg-check{display:flex!important;gap:8px;align-items:center;font-weight:400!important}.rg-check input{width:auto}
.rg-knoepfe{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.rg-ok{border:1px solid var(--linie);border-left:4px solid var(--ok);background:var(--hell);padding:10px 14px;margin:0 0 16px;border-radius:8px}
.rg-ok.fehler{border-left-color:var(--rot)}
.rg-gruppe{font-size:13px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--grau);margin:22px 0 10px}
.rg-knoepfe .btn.zweit{color:var(--ink)}
.rg-leit{margin:46px 0}
html:root main .rg-leit h2.rg-leit-titel{border:0;padding:0;margin:0 0 26px;text-align:center;font-size:clamp(22px,2.6vw,30px);font-weight:500;letter-spacing:-.01em;
 text-transform:none;color:var(--ink);display:block}
.rg-leit-buehne{position:relative;display:grid;grid-template-columns:minmax(0,430px) minmax(0,1fr);align-items:end;min-height:300px}
.rg-leit-buehne::before{content:"";position:absolute;left:0;right:0;bottom:0;height:56%;background:rgba(22,23,26,.06);border-radius:var(--r);
 border:1px solid var(--glas-rand,var(--linie))}
.rg-leit-bild{position:relative;z-index:1;display:flex;justify-content:center;align-items:flex-end;line-height:0;padding:0 10px}
.rg-leit-bild img{max-height:470px;max-width:100%;width:auto;display:block;object-fit:contain;filter:drop-shadow(0 10px 18px rgba(16,24,40,.18))}
.rg-silhouette{width:72%;max-width:300px;height:auto;fill:#c9ced6}
.rg-leit-links{position:relative;z-index:1;display:grid;grid-template-columns:repeat(2,max-content);gap:18px 46px;align-content:center;align-self:end;
 min-height:56%;padding:34px clamp(18px,4vw,60px)}
.rg-leit-links a{display:inline-flex;gap:8px;align-items:center;color:var(--ink);text-decoration:none;font-weight:650;font-size:15.5px}
.rg-leit-links a .icon{color:var(--grau);transition:transform .2s}.rg-leit-links a:hover{color:var(--akzent)}.rg-leit-links a:hover .icon{transform:translateX(3px);color:var(--akzent)}
.rg-leit-paar-raster{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin:46px 0}
.rg-leit-paar{margin:0;display:flex;flex-direction:column}.rg-leit-paar .rg-leit-buehne{flex:1}
.rg-leit-paar .rg-leit-buehne{grid-template-columns:minmax(0,46%) minmax(0,1fr);min-height:260px}
.rg-leit-paar .rg-leit-bild img{max-height:360px}
.rg-leit-paar .rg-leit-links{grid-template-columns:max-content;gap:9px;padding:20px 20px}
@media(min-width:701px){.rg-leit-paar .rg-leit-links{min-height:74%}.rg-leit-paar .rg-leit-buehne::before{height:74%}}
html:root main .rg-leit-paar h2.rg-leit-titel{font-size:clamp(19px,1.9vw,24px);margin-bottom:18px}
@media(max-width:900px){.rg-leit-paar-raster{grid-template-columns:1fr;gap:40px}}
@media(max-width:700px){
 .rg-leit-buehne,.rg-leit-paar .rg-leit-buehne{grid-template-columns:1fr;min-height:0}
 .rg-leit-buehne::before{height:auto;top:42%}
 .rg-leit-bild img{max-height:300px}.rg-silhouette{width:55%}
 .rg-leit-links,.rg-leit-paar .rg-leit-links{grid-template-columns:1fr;gap:12px;padding:20px 22px 24px;min-height:0}
}
.rg-fuss{margin-top:48px;padding-top:16px;border-top:1px solid var(--linie);display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;color:var(--grau)}
.rg-fuss a{color:var(--grau);text-decoration:none}.rg-fuss a:hover{color:var(--ink)}
@media(max-width:800px){.rg-fuss{margin-bottom:calc(var(--tab) + 28px)}}
.rg-anmelden{display:flex;align-items:center;gap:10px;padding:10px 10px 2px}
</style>"""


# ---------------------------------------------------------------- Rechte, Daten

def ist_redaktion(k):
    return bool(k) and bool(k["mitglied"]) and bereiche._alle(k)


def einrichten(con):
    os.makedirs(LEITUNG_BILDER, exist_ok=True)
    con.executescript(LEBENSLAUF_SCHEMA)
    _fz_einrichten(con)
    con.executescript(SCHEMA)
    if "ressort" not in [r[1] for r in con.execute("PRAGMA table_info(regierung_meldungen)")]:
        con.execute("ALTER TABLE regierung_meldungen ADD COLUMN ressort TEXT NOT NULL DEFAULT ''")
    con.commit()


_RB = {"zeit": None, "mod": None}


def ressorts():
    """Reichsbehörden aus dem Website-Repo (_build/reichsbehoerden.py, reine Daten), bei Änderung neu geladen."""
    pfad = os.path.join(config.WEBSITE_DIR, "_build", "reichsbehoerden.py")
    try:
        m = os.path.getmtime(pfad)
        if m != _RB["zeit"]:
            spec = importlib.util.spec_from_file_location("reichsbehoerden_daten", pfad)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _RB.update(zeit=m, mod=mod)
    except Exception:
        if _RB["mod"] is None:
            return [], {}
    mod = _RB["mod"]
    return mod.alle(), getattr(mod, "GRUPPEN", {})


def ressort_url(b):
    return WEBAUFTRITTE.get(b["schl"]) or ("/" + b["seite"].lstrip("/") if b.get("seite") else ministerium_url(b))


def datum(ts, uhr=False):
    if not ts:
        return "–"
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y, %H:%M Uhr" if uhr else "%d.%m.%Y")


def absatz(t):
    return "".join(f"<p>{esc(a)}</p>" for a in re.split(r"\n\s*\n", (t or "").strip()) if a.strip())


def opt(werte, aktuell):
    return "".join(f'<option value="{esc(str(w))}"{" selected" if str(w) == str(aktuell) else ""}>{esc(t)}</option>' for w, t in werte)


def csrf_feld(request):
    return f'<input type="hidden" name="csrf" value="{esc(request.get("csrf", ""))}">'


async def post_pruefen(request, pruefung=None):
    k = await anmeldung.konto(request)
    if not k or not k["mitglied"]:
        raise web.HTTPForbidden(text="Bitte anmelden.")
    if pruefung and not pruefung(k):
        raise web.HTTPForbidden(text="Dafür fehlt dir die Berechtigung.")
    form = await request.post()
    if not secrets.compare_digest(str(form.get("csrf", "")), str(request.get("csrf", ""))):
        raise web.HTTPForbidden(text="Sitzung abgelaufen – bitte neu laden.")
    return k, form


def weiter(url, m=None, f=None):
    from urllib.parse import quote
    zus = (f"m={quote(m)}" if m else "") + (f"f={quote(f)}" if f else "")
    url, anker = (url.split("#", 1) + [""])[:2]          # Meldung vor den Anker, sonst kommt sie nie an
    raise web.HTTPSeeOther(url + (("&" if "?" in url else "?") + zus if zus else "") + (f"#{anker}" if anker else ""))


async def konto_oder_login(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/?weiter=" + request.path_qs)
    return k


def ic_name(con, konto_id, discord_name):
    """Echter Name im Spiel (IC) aus der Bürgerakte; ohne Eintrag der Discord-Name."""
    try:
        r = con.execute("SELECT ic_name FROM amt_akten WHERE konto_id=?", (konto_id,)).fetchone()
    except Exception:
        r = None
    return (r[0] or "").strip() if r and (r[0] or "").strip() else discord_name


async def namen_mit_rollen(request, rollen):
    """IC-Namen aller Träger der Rollen (Bürgerakte), sonst Discord-Name."""
    return [n for _, n in await mitglieder_mit_rollen(request, rollen)]


def kopf(titel, lead="", art=""):
    return (f'<div class="rg-kopf"><h1>{esc(titel)}</h1>'
            f'{f"<p class=rg-lead>{lead}</p>" if lead else ""}</div>')


# ---------------------------------------------------------------- Rahmen (Website-Aufbau: Meta-Leiste, Kopf, Navigation, Fuß)

RAHMEN_CSS = """<style>
html:root body{padding-bottom:0}
.rw-wrap{width:100%;max-width:1180px;margin:0 auto;padding:0 clamp(16px,3vw,32px);box-sizing:border-box}
.rw-meta{background:var(--kopf);color:rgba(255,255,255,.78);font-size:13px}
.rw-meta .rw-wrap{display:flex;align-items:center;gap:16px;min-height:38px}
.rw-meta a,.rw-meta button{color:rgba(255,255,255,.82);text-decoration:none;background:none;border:0;font:inherit;cursor:pointer;padding:0;display:inline-flex;gap:6px;align-items:center}
.rw-meta a:hover,.rw-meta button:hover{color:#fff}.rw-meta .icon{width:15px;height:15px}
.rw-meta .rw-raum{flex:1}.rw-meta form{margin:0;display:inline}
.rw-meta .rw-ooc{background:#f2c94c;color:#1b1b1b;border-radius:999px;padding:1px 9px;font-weight:700;font-size:11px;letter-spacing:.06em}
.rw-kopf{background:var(--glas-dicht,rgba(255,255,255,.86));-webkit-backdrop-filter:var(--glas-blur,blur(14px));backdrop-filter:var(--glas-blur,blur(14px));
 border-bottom:1px solid var(--glas-linie,var(--linie))}
.rw-kopf .rw-wrap{display:flex;align-items:center;gap:18px;min-height:92px}
.rw-logo{line-height:0;flex:none}.rw-logo img{height:58px;width:auto;max-width:min(62vw,340px);object-fit:contain;object-position:left}
.rw-name{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink)}.rw-name img{height:58px;width:auto}
.rw-name b{font-size:19px;line-height:1.2;font-weight:600;max-width:340px}
.rw-rund img{height:72px;width:auto;max-width:72px;object-fit:contain}
.rw-kopf .rw-raum{flex:1}
.rw-suche{display:flex;align-items:center;position:relative;margin:0}.rw-suche .icon{position:absolute;left:12px;color:#8b8f96;pointer-events:none}
.rw-suche input{width:260px;border:1px solid var(--linie);border-radius:999px;padding:9px 14px 9px 38px;font:inherit;font-size:14px;background:rgba(255,255,255,.7)}
.rw-menue{all:unset;cursor:pointer;width:44px;height:44px;border-radius:50%;place-items:center;display:none}
.rw-nav{position:sticky;top:0;z-index:20;background:var(--glas-kopf,rgba(255,255,255,.8));-webkit-backdrop-filter:var(--glas-blur,blur(14px));backdrop-filter:var(--glas-blur,blur(14px));
 border-bottom:1px solid var(--glas-linie,var(--linie));box-shadow:0 6px 18px -14px rgba(16,24,40,.25)}
.rw-nav .rw-wrap{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none}
.rw-nav a{padding:14px 14px 12px;color:#3a3e45;text-decoration:none;font-weight:500;font-size:15px;white-space:nowrap;border-bottom:3px solid transparent}
.rw-nav a:hover{color:var(--ink)}.rw-nav a.aktiv{color:var(--ink);border-bottom-color:var(--akzent);font-weight:650}
.rw-unter{margin:18px 0 0}
.rw-unter .rw-wrap{display:flex}
.rw-unter nav{display:inline-flex;gap:4px;padding:4px;background:rgba(22,23,26,.05);border-radius:999px;max-width:100%;overflow-x:auto;scrollbar-width:none}
.rw-unter a{padding:7px 15px;border-radius:999px;color:var(--grau);text-decoration:none;white-space:nowrap;font-size:14px}
.rw-unter a:hover{background:rgba(255,255,255,.6);color:var(--ink)}
.rw-unter a.aktiv{background:#fff;color:var(--ink);font-weight:600;box-shadow:0 2px 8px rgba(16,24,40,.12),inset 0 1px 0 #fff}
.rw-krumen{margin-top:16px;font-size:13px;color:var(--grau);display:flex;flex-wrap:wrap;gap:6px}
.rw-krumen a{color:var(--grau);text-decoration:none}.rw-krumen a:hover{color:var(--ink)}.rw-krumen span[aria-current]{color:var(--ink)}
main.rw-main{max-width:1180px;margin:0 auto;padding:22px clamp(16px,3vw,32px) 56px;box-sizing:border-box;animation:none}
.rw-fuss{background:var(--kopf);color:rgba(255,255,255,.72);font-size:14px;margin-top:20px}
.rw-fuss .rw-spalten{display:grid;grid-template-columns:1.2fr 2fr 1fr;gap:32px;padding-top:40px;padding-bottom:28px}
.rw-fuss h3{color:#fff;font-size:12px;letter-spacing:.1em;text-transform:uppercase;margin:0 0 12px;font-weight:650}
.rw-fuss ul{list-style:none;margin:0;padding:0}.rw-fuss li{padding:3px 0}
.rw-fuss .rw-min{columns:2;column-gap:24px}
.rw-fuss a{color:rgba(255,255,255,.78);text-decoration:none}.rw-fuss a:hover{color:#fff}
.rw-fuss img{height:46px;width:auto;filter:brightness(0) invert(1);opacity:.92;margin-bottom:10px}
.rw-fuss .rw-unten{border-top:1px solid rgba(255,255,255,.14);padding-top:14px;padding-bottom:18px;display:flex;flex-wrap:wrap;gap:6px 18px;font-size:12.5px}
@media(max-width:860px){
 .rw-kopf .rw-wrap{min-height:70px;gap:10px}.rw-logo img,.rw-name img{height:44px}.rw-name b{font-size:16px}
 .rw-suche{display:none}.rw-menue{display:grid}
 .rw-kopf.offen .rw-suche{display:flex;position:absolute;left:12px;right:12px;top:calc(100% + 6px);z-index:30}.rw-kopf{position:relative}
 .rw-kopf.offen .rw-suche input{width:100%;font-size:16px;box-shadow:0 10px 30px -10px rgba(16,24,40,.4);background:#fff}
 .rw-fuss .rw-spalten{grid-template-columns:1fr}.rw-fuss .rw-min{columns:1}
 .rw-meta .rw-weg{display:none}
}
</style>"""

MODAL_CSS = """<style>
dialog.rw-modal{border:1px solid var(--glas-rand,var(--linie));border-radius:22px;padding:0;width:min(640px,calc(100vw - 24px));max-height:calc(100vh - 40px);
 background:var(--glas-sheet,#fff);-webkit-backdrop-filter:var(--glas-blur,none);backdrop-filter:var(--glas-blur,none);box-shadow:0 30px 80px -20px rgba(16,24,40,.45);color:var(--ink)}
dialog.rw-modal::backdrop{background:rgba(15,17,21,.32);-webkit-backdrop-filter:blur(5px);backdrop-filter:blur(5px)}
dialog.rw-modal[open]{animation:rw-auf .28s cubic-bezier(.2,.9,.3,1.2) both}
@keyframes rw-auf{from{opacity:0;transform:translateY(14px) scale(.98)}to{opacity:1;transform:none}}
.rw-modal-kopf{display:flex;align-items:center;gap:12px;padding:16px 18px 12px 22px;border-bottom:1px solid var(--glas-linie,var(--linie))}
.rw-modal-kopf h2{margin:0;padding:0;border:0;font-size:18px;flex:1;text-transform:none;letter-spacing:0;color:var(--ink)}
.rw-modal-inhalt{padding:18px 22px 22px;overflow:auto;max-height:calc(100vh - 140px)}
.rw-modal-inhalt .rg-form,.rw-modal-inhalt .gk-form{margin:0}
@media(max-width:640px){dialog.rw-modal{margin:auto auto 0;width:100vw;max-width:100vw;border-radius:22px 22px 0 0;max-height:92vh}}
@media(prefers-reduced-motion:reduce){dialog.rw-modal[open]{animation:none}}
</style>"""


def modal(mid, titel, inhalt):
    """Dialogfenster (statt Aufklappen). Öffnen mit modal_knopf(mid, …); schließt per ×, Esc oder Klick daneben."""
    return (f'<dialog class="rw-modal" id="{esc(mid)}" aria-labelledby="{esc(mid)}-t"><div class="rw-modal-kopf"><h2 id="{esc(mid)}-t">{esc(titel)}</h2>'
            f'<button class="knopf-rund" type="button" data-modal-zu aria-label="Schließen">{ic("x")}</button></div>'
            f'<div class="rw-modal-inhalt">{inhalt}</div></dialog>')


def modal_knopf(mid, text, symbol="pencil", klasse="btn zweit"):
    return f'<button type="button" class="{klasse}" data-modal-auf="{esc(mid)}">{ic(symbol)}{esc(text)}</button>'


RAHMEN_JS = """<script>(function(){
document.addEventListener('click',function(e){var a=e.target.closest('[data-modal-auf]');if(a){var d=document.getElementById(a.dataset.modalAuf);
if(d&&d.showModal){d.showModal();var f=d.querySelector('input:not([type=hidden]),textarea,select');if(f)f.focus()}return}
var z=e.target.closest('[data-modal-zu]');if(z){z.closest('dialog').close();return}
if(e.target.tagName==='DIALOG'&&e.target.classList.contains('rw-modal')){var r=e.target.getBoundingClientRect();
if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}});
var mq=/[?&]modal=([a-z-]+)/.exec(location.search);if(mq){var md=document.getElementById(mq[1]);if(md&&md.showModal)md.showModal()}
if(/[?&]f=/.test(location.search)){var o=document.querySelector('dialog.rw-modal[data-bei-fehler]');if(o&&o.showModal)o.showModal()}var b=document.querySelector('.rw-menue'),k=document.querySelector('.rw-kopf');if(b&&k)b.addEventListener('click',function(){
k.classList.toggle('offen');var i=k.querySelector('.rw-suche input');if(i&&k.classList.contains('offen'))i.focus()});
var a=document.querySelector('.rw-nav a.aktiv');if(a&&a.scrollIntoView)a.scrollIntoView({block:'nearest',inline:'center'});
addEventListener('pageshow',function(e){if(e.persisted)location.reload()});
/* Selbstheilung: alte, im Browser gespeicherte 301 von /regierung/ (erste Fassung) einmalig am Cache vorbei überschreiben */
try{if(!localStorage.getItem('rg-heil-1')){fetch('/regierung/',{cache:'reload',credentials:'same-origin'}).then(function(r){if(!r.redirected&&r.ok){fetch('/regierung',{cache:'reload',credentials:'same-origin'});localStorage.setItem('rg-heil-1','1');var n=performance.getEntriesByType?performance.getEntriesByType('navigation')[0]:null;if(n&&n.redirectCount>0&&location.pathname==='/regierung/generalkonsulat/'&&!location.search&&!/generalkonsulat/.test(document.referrer))location.replace('/regierung/')}})}}catch(e){}})()</script>"""


def _nav_regierung(k):
    nav = [("Startseite", "", [("r-start", "Startseite", "")]), ("Regierungsfahrzeuge", "fahrzeuge/", [("r-fahrzeuge", "Regierungsfahrzeuge", "fahrzeuge/")]),
           ("Aktuelles", "aktuelles/", [("r-aktuelles", "Aktuelles", "aktuelles/")]),
           ("Die Reichsregierung", "reichsregierung/", [("r-regierung", "Die Reichsregierung", "reichsregierung/")]),
           ("Organisation", "organisation/", [("r-organisation", "Organisation", "organisation/")]),
           ("Ministerien", "ministerien/", [("r-ministerien", "Ministerien", "ministerien/")]),
           ("Bildergalerie", "galerie/", [("r-galerie", "Bildergalerie", "galerie/")])]
    if ist_redaktion(k):
        nav.append(("Redaktion", "intern/", [("r-intern", "Redaktion", "intern/")]))
    return nav


def portal_regierung(k):
    return {"basis": PFAD, "logo": "regierung", "name": "Die Reichsregierung", "start": "Reichsregierung", "nav": _nav_regierung(k)}


WZ_HOEHE = 481   # beide Wasserzeichen gleich hoch, senkrecht mittig im Fenster, beim Scrollen fest (Nutzervorgabe 29.11.2026)


def wasserzeichen_css(p):
    """Wasserzeichen wie auf der Hauptseite: links das halbe Reichswappen, rechts das halbe Logo der Institution (werkzeuge/wasserzeichen.py);
    Institutionen ohne eigenes Logo zeigen den Adler der Reichsregierung. Nur bei breitem Fenster, wo neben dem Inhalt Platz ist."""
    name = p.get("basis", PFAD).strip("/").split("/")[-1]
    pfad = os.path.join(LOGO_ORDNER, f"wz{name}.png")
    if not re.fullmatch(r"[a-z]+", name) or not os.path.isfile(pfad):
        name, pfad = "regierung", os.path.join(LOGO_ORDNER, "wzregierung.png")
    rechts = f"{PFAD}logo/wz{name}.png?v={int(os.path.getmtime(pfad))}"
    with open(pfad, "rb") as fh:
        kopf_ = fh.read(24)
    breite, hoehe = round(WZ_HOEHE * int.from_bytes(kopf_[16:20], "big") / int.from_bytes(kopf_[20:24], "big")), WZ_HOEHE
    if breite > 560:        # breite Gebäude (stilisiertes Kronkanzleramt): nicht breiter als das Reichswappen
        breite, hoehe = 560, round(WZ_HOEHE * 560 / breite)
    if p.get("wz") == "reich":      # Reichstag und Senat: Reichswappen auf beiden Seiten
        rechts, breite, hoehe = "/assets/img/wappen-wz-hell.webp", 560, WZ_HOEHE
    return ("<style>@media(min-width:1480px){html:root body{background-image:url(/assets/img/wappen-wz-hell.webp),"
            f"url({rechts}),"
            "radial-gradient(1100px 620px at 12% -8%,rgba(31,78,140,.07),transparent 60%),radial-gradient(900px 560px at 100% 0%,rgba(22,23,26,.05),transparent 55%),"
            "radial-gradient(800px 600px at 50% 110%,rgba(31,78,140,.05),transparent 60%);background-repeat:no-repeat;"
            f"background-size:560px {WZ_HOEHE}px,{breite}px {hoehe}px,auto,auto,auto;"
            f"background-position:left -280px top 50%,right -{breite // 2}px top 50%,0 0,0 0,0 0;background-attachment:fixed}}}}</style>")


def rahmen(request, k, titel, aktiv, inhalt, portal=None, krumen=None, q="", status=200, cache="no-store"):
    """Ganze Seite. portal: {basis, logo (Logoschlüssel oder None), name, start, nav: [(Text, URL, [(Schlüssel, Text, URL)])], suche_url};
    ohne portal → Startseite der Reichsregierung. Unterpunkte (zweite Ebene) erscheinen, wenn der aktive Hauptpunkt mehr als einen hat."""
    p = portal or portal_regierung(k)
    basis = p["basis"]
    ziel = lambda u: u if u.startswith("/") else basis + u
    nav_html, unter = "", ""
    for text, url, kinder in p["nav"]:
        an = any(s == aktiv for s, _, _ in kinder)
        nav_html += f'<a href="{ziel(url)}" class="{"aktiv" if an else ""}"{" aria-current=page" if an else ""}>{esc(text)}</a>'
        if an and len(kinder) > 1:
            unter = ('<div class="rw-unter"><div class="rw-wrap"><nav aria-label="Unterbereich">' + "".join(
                f'<a href="{ziel(u)}" class="{"aktiv" if s == aktiv else ""}">{esc(t)}</a>' for s, t, u in kinder) + "</nav></div></div>")
    eigen = bool(p.get("eigen"))      # eigener Webauftritt außerhalb der Reichsregierung (organe.py): eigener Fuß, kein Rückweg zur Regierung
    unterseite = basis != PFAD and not eigen
    kr = ([("Die Reichsregierung", PFAD)] if unterseite else []) + [(p["start"], basis)] + list(
        krumen if krumen is not None else ([] if aktiv.endswith("start") else [(titel, None)]))
    krumen_html = "" if (aktiv.endswith("start") and not krumen and not unterseite) else (
        '<div class="rw-wrap"><nav class="rw-krumen" aria-label="Pfad">' + " › ".join(
            f'<a href="{esc(u)}">{esc(t)}</a>' if u else f'<span aria-current="page">{esc(t)}</span>' for t, u in kr) + "</nav></div>")
    if p.get("logo") and p["logo"] in RUNDE_LOGOS:
        marke = f'<a class="rw-name rw-rund" href="{basis}"><img src="{PFAD}logo/{p["logo"]}-kopf.png" alt=""><b>{esc(p["name"])}</b></a>'
    elif p.get("logo"):
        marke = f'<a class="rw-logo" href="{basis}" title="{esc(p["name"])}"><img class="{p.get("logo_klasse", "")}" src="{PFAD}logo/{p["logo"]}-kopf.png" alt="{esc(p["name"])}"></a>'
    else:
        marke = f'<a class="rw-name" href="{basis}"><img src="{PFAD}logo/regierung-kurz.png" alt=""><b>{esc(p["name"])}</b></a>'
    such_url = p.get("suche_url", PFAD + "suche/")
    if k:
        konto = (f'<span class="rw-weg">{esc(k["name"])}</span><form method="post" action="/abmelden/"><input type="hidden" name="csrf" value="{esc(request.get("csrf", ""))}">'
                 f'<input type="hidden" name="weiter" value="{basis}"><button type="submit">{ic("log-out")}Abmelden</button></form>')
    else:
        konto = f'<a href="/anmelden/?weiter={esc(request.path_qs)}">{ic("log-in")}Anmelden</a>'
    ooc = '<span class="rw-ooc" title="Zugriff als Serveradministrator – rein OOC">OOC</span>' if k and amt.ist_ooc_admin(k) else ""
    links = (f'<a href="{PFAD}">{ic("arrow-left")}Die Reichsregierung</a>' if unterseite else '<span class="rw-weg">Imperium Germanicum</span>')
    meta = (f'<div class="rw-meta"><div class="rw-wrap">{links}<span class="rw-raum"></span>{ooc}'
            f'<a class="rw-weg" href="/">imperiumgermanicum.de</a>{konto}</div></div>')
    kopf_html = (f'<header class="rw-kopf"><div class="rw-wrap">{marke}<span class="rw-raum"></span>'
                 f'<form class="rw-suche" action="{such_url}" role="search">{ic("search")}<input type="search" name="q" value="{esc(q)}" placeholder="Suchen …" aria-label="Suchen"></form>'
                 f'<button class="rw-menue" type="button" aria-label="Suche öffnen">{ic("search")}</button></div></header>')
    nav = f'<nav class="rw-nav" aria-label="Hauptnavigation"><div class="rw-wrap">{nav_html}</div></nav>'
    alle, _ = ressorts()
    minis = "".join(f'<li><a href="{ministerium_url(b)}">{esc(b.get("kurz") or b["name"])}</a></li>' for b in alle)
    fuss = (f'<footer class="rw-fuss"><div class="rw-wrap rw-spalten"><div><img src="{PFAD}logo/regierung-kopf.png" alt="Die Reichsregierung">'
            '<p style="margin:0">Der Kronkanzler und die Reichsbehörden des Imperium Germanicum.</p></div>'
            f'<div><h3>Ministerien</h3><ul class="rw-min">{minis}</ul></div>'
            f'<div><h3>Service</h3><ul><li><a href="{PFAD}aktuelles/">Aktuelles</a></li><li><a href="{PFAD}reichsregierung/">Die Reichsregierung</a></li>'
            f'<li><a href="{PFAD}suche/">Suche</a></li>'
            + "".join(f'<li><a href="{o["basis"]}">{esc(o["name"])}</a></li>' for o in ORGANE.values()) +
            f'<li><a href="/">imperiumgermanicum.de</a></li><li><a href="/kontakt/">Kontakt</a></li></ul></div></div>'
            '<div class="rw-wrap rw-unten"><span>© Imperium Germanicum – Die Reichsregierung</span><a href="/impressum/">Impressum</a>'
            '<a href="/datenschutz/">Datenschutz</a></div></footer>')
    fuss = p.get("fuss") or fuss
    icon = p.get("icon") or f"{PFAD}logo/regierungsicon.png?v={_icon_v()}"
    apfel = p.get("icon") or f"{PFAD}logo/regierungsapple.png?v={_icon_v()}"
    m, f = request.query.get("m"), request.query.get("f")
    note = (f'<div class="rg-ok">{esc(m)}</div>' if m else "") + (f'<div class="rg-ok fehler">{esc(f)}</div>' if f else "")
    import rp_glas
    import profil_sa
    glas = rp_glas.CSS if rp_glas.GLAS else ""
    if k:
        glas += profil_sa.darstellung_css(request.app["db"], k)
    seite = f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#1f2f45"><title>{esc(titel)} – {esc(p["name"])}</title><link rel="icon" type="image/png" sizes="256x256" href="{icon}"><link rel="apple-touch-icon" href="{apfel}"><style>{amt.CSS}</style>{glas}{CSS}{RAHMEN_CSS}{MODAL_CSS}{wasserzeichen_css(p)}</head>
<body>{meta}{kopf_html}{nav}{unter}{krumen_html}
<main class="rw-main" id="inhalt">{note}{inhalt}</main>{fuss}{RAHMEN_JS}</body></html>"""
    return web.Response(status=status, text=seite, content_type="text/html", headers={"Cache-Control": cache})


# ---------------------------------------------------------------- Leitung: Porträt-Block (nach dem Vorbild „Außenminister …“ des Auswärtigen Amts)

SILHOUETTE = ('<svg class="rg-silhouette" viewBox="0 0 300 380" aria-hidden="true"><circle cx="150" cy="118" r="70"/>'
              '<path d="M18 380c0-92 58-152 132-152s132 60 132 152Z"/></svg>')


def bild_datei(name):
    for e in BILD_ENDUNGEN:
        p = os.path.join(LEITUNG_BILDER, name + e)
        if os.path.isfile(p):
            return p
    return None


def bild_url(name):
    p = bild_datei(name)
    return f"{PFAD}bild/{name}?v={int(os.path.getmtime(p))}" if p else None


async def bild(request):
    name = request.match_info["name"]
    p = bild_datei(name) if re.fullmatch(r"[a-z]+", name) else None
    if not p:
        raise web.HTTPNotFound()
    return web.FileResponse(p, headers={"Cache-Control": "no-cache"})


def ohne_artikel(t):
    return re.sub(r"^(Der|Die|Das)\s+", "", t or "")


def leitung_titel(amt_, namen, nur_name=False):
    """„Generalkonsul Max Mustermann“ bzw. „Generalkonsul – zurzeit unbesetzt“. Trägt der Discord-Name die Amtsbezeichnung schon
    („Kronkanzler Falkenheim“) oder ist nur_name gesetzt (Souverän: „SKKM Alexander IX.“), steht nur der Name da."""
    a = ohne_artikel(amt_)
    if not namen:
        return f"{a} – zurzeit unbesetzt"
    erstes = a.split()[0].lower() if a else ""
    if nur_name or all(erstes and erstes in n.lower() for n in namen):
        return ", ".join(namen)
    return f"{a} {', '.join(namen)}"


def leitung_block(titel, bildname, links, paar=False):
    """Überschrift, Porträt (freigestellt, ragt über ein graues Band) und Links im Band. links = [(Text, URL)]."""
    url = bild_url(bildname)
    bild_html = f'<img src="{url}" alt="">' if url else SILHOUETTE
    li = "".join(f'<a href="{esc(u)}">{esc(t)}{ic("arrow-right")}</a>' for t, u in links)
    return (f'<section class="rg-leit{" rg-leit-paar" if paar else ""}"><h2 class="rg-leit-titel">{esc(titel)}</h2>'
            f'<div class="rg-leit-buehne"><div class="rg-leit-bild">{bild_html}</div><nav class="rg-leit-links">{li}</nav></div></section>')


# ---------------------------------------------------------------- Meldungen (eigene + Ministerien mit eigenem Webauftritt)

def _eigene(con):
    alle, _ = ressorts()
    namen = {b["schl"]: b.get("kurz") or b["name"] for b in alle}
    out = []
    for m in con.execute("SELECT * FROM regierung_meldungen WHERE status='veroeffentlicht' ORDER BY veroeffentlicht DESC LIMIT 300"):
        r = m["ressort"] or ""
        if r in ORGANE:      # Meldungen der Reichsorgane stehen nur auf deren eigenem Webauftritt
            continue
        out.append({"titel": m["titel"], "kurz": m["kurz"], "art": MELDUNGSARTEN.get(m["art"], "Meldung"), "zeit": m["veroeffentlicht"],
                    "url": f"{PFAD}{r}/meldungen/{m['id']}/" if r else f"{PFAD}aktuelles/{m['id']}/", "quelle": namen.get(r, "Reichsregierung") if r else "Reichsregierung",
                    "schl": m["art"], "ressort": r})
    return out


def alle_meldungen(con):
    out = _eigene(con)
    for q in QUELLEN:
        try:
            out += q(con)
        except Exception:
            pass
    return sorted(out, key=lambda x: x["zeit"] or 0, reverse=True)


def _karte(m):
    return (f'<a class="rg-karte" href="{esc(m["url"])}"><h3>{esc(m["titel"])}</h3>'
            f'<p>{esc(m["kurz"])}</p><span class="rg-datum">{datum(m["zeit"])}</span></a>')


# ---------------------------------------------------------------- Seiten der Reichsregierung

async def logo(request):
    name = request.match_info["name"]
    if not re.fullmatch(r"[a-z]+(-kopf|-kurz|-pool)?", name):
        raise web.HTTPNotFound()
    pfad = os.path.join(LOGO_ORDNER, name + ".png")
    if not os.path.isfile(pfad):
        raise web.HTTPNotFound()
    return web.FileResponse(pfad, headers={"Cache-Control": "no-cache"})


def _icon_v():
    """Versionszeichen fürs Website-Icon (Browser halten Favicons sehr lange fest)."""
    try:
        return int(os.path.getmtime(os.path.join(LOGO_ORDNER, "regierungsicon.png")))
    except OSError:
        return 0


def umleiten(url):
    """Nur vorübergehende, nie gespeicherte Weiterleitungen: eine 301 ohne Cache-Regel behalten Browser für immer
    (so blieb /regierung/ → /regierung/generalkonsulat/ aus der ersten Fassung hängen)."""
    raise web.HTTPFound(url, headers={"Cache-Control": "no-store"})


async def ohne_schraegstrich(request):
    umleiten(PFAD)


def ministerium_url(b):
    return f'{PFAD}{b["schl"]}/'


def _ministerium_karte(b, klein=False):
    lg = logo_von(b["schl"])
    bild = (f'<img class="rg-logo{" rund" if lg in RUNDE_LOGOS else ""}" src="{PFAD}logo/{lg}-kopf.png" alt="">' if lg
            else f'<span class="rg-ic">{ic("landmark")}</span>')
    lead = "" if klein else f'<p>{esc(b.get("lead", ""))}</p>'
    return (f'<a class="rg-karte" href="{ministerium_url(b)}">{bild}<h3>{esc(b["name"])}</h3>{lead}'
            f'<span class="rg-mehr">Zum Ministerium {ic("arrow-right")}</span></a>')


LOGO_POOL_CSS = """<style>
.rg-pool{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,230px),1fr));gap:14px}
.rg-pool>a{display:grid;place-items:center;min-width:0;box-sizing:border-box;height:112px;padding:14px 16px;border:1px solid var(--linie);
 border-radius:var(--r);background:#fff;text-decoration:none;transition:border-color .15s,box-shadow .2s,transform .2s}
.rg-pool>a:hover,.rg-pool>a:focus-visible{border-color:#c6ccd6;box-shadow:0 14px 30px -18px rgba(16,24,40,.45);transform:translateY(-2px)}
.rg-pool img{display:block;height:60px;width:auto;max-width:100%;object-fit:contain}
@media(max-width:560px){.rg-pool{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.rg-pool>a{height:84px;padding:10px 8px}.rg-pool img{height:40px}}
.rg-ebene{margin:30px 0 0}.rg-ebene:first-of-type{margin-top:8px}
html:root main .rg-ebene>h3{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 4px;font-size:19px;font-weight:650;color:var(--ink);border:0;padding:0}
.rg-ebene>p.rg-ebene-text{margin:0 0 14px;color:var(--grau);font-size:14.5px;max-width:70ch}
.rg-ebene .rg-gruppe{margin:16px 0 10px}
.rg-unter{display:grid;grid-template-columns:230px minmax(0,1fr);gap:18px;align-items:start;padding:16px 0;border-top:1px solid var(--linie)}
.rg-unter:first-of-type{border-top:0;padding-top:4px}
.rg-unter-kopf{display:flex;flex-direction:column;gap:3px;padding-top:6px}
.rg-unter-kopf small{font-size:12px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--grau)}
.rg-unter-kopf a{color:var(--ink);font-weight:650;font-size:15px;line-height:1.3;text-decoration:none}.rg-unter-kopf a:hover{color:var(--akzent)}
.rg-pool.klein{grid-template-columns:repeat(auto-fill,minmax(min(100%,200px),1fr));gap:12px}
.rg-pool.klein>a{height:92px;padding:10px 14px}.rg-pool.klein img{height:54px}
@media(max-width:760px){.rg-unter{grid-template-columns:1fr;gap:10px}.rg-unter-kopf{padding-top:0}}
@media(max-width:560px){.rg-pool.klein{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.rg-pool.klein>a{height:76px;padding:8px}.rg-pool.klein img{height:36px}}
</style>"""


def gliederung(alle):
    """Aufbau der Reichsverwaltung aus den Listen „nachgeordnet“: (oberste Ebene, [(übergeordnete Stelle, [nachgeordnete])]).
    Die nachgeordneten Paare stehen in Baumreihenfolge (Polizei → Innere Angelegenheiten → deren Reichsämter)."""
    nach_name = {b["name"]: b for b in alle}
    eltern = {}
    for b in alle:
        for n in b.get("nachgeordnet") or []:
            if n in nach_name and nach_name[n]["schl"] not in eltern and nach_name[n] is not b:
                eltern[nach_name[n]["schl"]] = b["schl"]
    oben = [b for b in alle if b["schl"] not in eltern]
    unter = []

    def ab(p, tiefe=0):
        ks = [b for b in alle if eltern.get(b["schl"]) == p["schl"]]
        if ks and tiefe < 6:
            unter.append((p, ks))
            for k in ks:
                ab(k, tiefe + 1)
    for b in oben:
        ab(b)
    return oben, unter


# Oberste Ebene der Übersicht: (Überschrift, Erläuterung, [(Zwischenzeile, Gruppen aus reichsbehoerden.py)])
EBENEN = [
    ("Kronkanzleramt und Reichsvertretung", "Die Zentrale der Reichsverwaltung und die Vertretung des Souveräns in den Teilstaaten ohne eigenen Regenten.",
     [("", ("kanzlei", "vertretung"))]),
    ("Die Reichsbehörden", "Die obersten Behörden des Reiches, jede unmittelbar dem Kronkanzler verantwortlich.",
     [("Sicherheit und Ordnung", ("sicherheit",)), ("Verwaltung und Finanzen", ("verwaltung",))]),
]
UNTER_TITEL = ("Die Reichsämter und nachgeordneten Stellen", "Ämter und Stellen, die einer Reichsbehörde oder dem Kronkanzleramt nachgeordnet sind, jeweils unter ihrer übergeordneten Stelle.")


def ministerien_uebersicht():
    """Logo-Übersicht der Startseite, gegliedert in Ebenen statt eines einzigen Rasters."""
    alle, _ = ressorts()
    oben, unter = gliederung(alle)
    teile, gezeigt = [], set()
    for titel, text, zeilen in EBENEN:
        inhalt = ""
        for zeile, gs in zeilen:
            bs = [b for b in oben if b["gruppe"] in gs]
            gezeigt.update(b["schl"] for b in bs)
            if bs:
                inhalt += (f'<p class="rg-gruppe">{esc(zeile)}</p>' if zeile else "") + f'<div class="rg-pool">{"".join(_logo_kachel(b) for b in bs)}</div>'
        if inhalt:
            teile.append(f'<div class="rg-ebene"><h3>{esc(titel)}</h3><p class="rg-ebene-text">{esc(text)}</p>{inhalt}</div>')
    rest = [b for b in oben if b["schl"] not in gezeigt]      # neue Gruppen ohne Eintrag in EBENEN gehen nicht verloren
    if rest:
        teile.append(f'<div class="rg-ebene"><h3>Weitere Stellen</h3><div class="rg-pool">{"".join(_logo_kachel(b) for b in rest)}</div></div>')
    if unter:
        zeilen = "".join(f'<div class="rg-unter"><div class="rg-unter-kopf"><small>Unter</small><a href="{ministerium_url(p)}">{esc(p["name"])}</a></div>'
                         f'<div class="rg-pool klein">{"".join(_logo_kachel(b) for b in ks)}</div></div>' for p, ks in unter)
        teile.append(f'<div class="rg-ebene"><h3>{esc(UNTER_TITEL[0])}</h3><p class="rg-ebene-text">{esc(UNTER_TITEL[1])}</p>{zeilen}</div>')
    return LOGO_POOL_CSS + "".join(teile)


def _logo_kachel(b):
    """Kachel nur mit dem Logo im Einheitsstil (amt_logos/<schl>-pool.png, werkzeuge/pool_logos.py): alle gleich hoch, also gleich große Schrift."""
    name = b["name"]
    if os.path.isfile(os.path.join(LOGO_ORDNER, b["schl"] + "-pool.png")):
        inhalt = f'<img src="{PFAD}logo/{b["schl"]}-pool.png" alt="{esc(name)}">'
    else:
        inhalt = f'<span>{esc(name)}</span>'
    return f'<a href="{ministerium_url(b)}" title="{esc(name)}" aria-label="{esc(name)}">{inhalt}</a>'


async def start(request):
    """Startseite: Einstieg in alle Ministerien, dazu Aktuelles und die Regierung."""
    k = await anmeldung.konto(request)
    con = request.app["db"]
    alle, gruppen = ressorts()
    held = ('<div class="rg-held"><div class="rg-held-text"><h2>Die Reichsregierung</h2>'
            '<p>Der Kronkanzler und die Reichsbehörden: Hier finden Sie alle Ministerien des Reiches mit ihren eigenen Seiten, '
            'dazu Pressemitteilungen, Kabinettsbeschlüsse und Reden.</p>'
            f'<div class="rg-knoepfe"><a class="btn" href="#ministerien">{ic("landmark")}Alle Ministerien</a>'
            f'<a class="btn zweit" href="{PFAD}fahrzeuge/">{ic("flag")}Regierungsfahrzeuge</a>'
            f'<a class="btn zweit" href="{PFAD}aktuelles/">{ic("newspaper")}Aktuelles</a></div></div>'
            f'<div class="rg-held-bild"><img src="{PFAD}logo/kanzler-kurz.png" alt=""></div></div>')
    hinweise = ""
    for h in HINWEISE:
        try:
            hinweise += h(con)
        except Exception:
            pass
    ministerien = (f'<section class="rg-abschnitt" id="ministerien"><h2>Die Ministerien <a href="{PFAD}ministerien/">Alle mit Beschreibung</a></h2>'
                   + ministerien_uebersicht() + '</section>')
    ms = alle_meldungen(con)[:6]
    newsroom = (f'<section class="rg-abschnitt"><h2>Aktuelles <a href="{PFAD}aktuelles/">Alle Meldungen</a></h2>'
                + (f'<div class="rg-karten">{"".join(_karte(m) for m in ms)}</div>' if ms else '<p class="leer">Noch keine Meldungen.</p>') + "</section>")
    souv = await namen_mit_rollen(request, [ROLLE_SOUVERAEN])
    kanzler = await namen_mit_rollen(request, [amt.ROLLE_KANZLER])
    regierung = ('<div class="rg-leit-paar-raster">'
                 + leitung_block(leitung_titel("Der Souverän", souv), "souveraen",
                                 [("Der Souverän", "/der-souveraen/")], paar=True)
                 + leitung_block(leitung_titel("Kronkanzler", kanzler), "kanzlei",
                                 [("Das Kronkanzleramt", PFAD + "kanzlei/"), ("Die Reichsregierung", PFAD + "reichsregierung/"),
                                  ("Kabinettsbeschlüsse", PFAD + "aktuelles/?art=kabinett"), ("Pressemitteilungen", PFAD + "aktuelles/?art=pressemitteilung"),
                                  ("Reden", PFAD + "aktuelles/?art=rede")], paar=True)
                 + "</div>")
    return rahmen(request, k, "Startseite", "r-start", held + hinweise + regierung + ministerien + newsroom, cache="private, no-cache")


def _person(n, amt_):
    return (f'<div class="rg-person"><span class="avatar" aria-hidden="true">{esc(amt._initialen(n))}</span>'
            f'<span><b>{esc(n)}</b><small>{esc(amt_)}</small></span></div>')


async def ministerien(request):
    k = await anmeldung.konto(request)
    alle, gruppen = ressorts()
    oben, unter = gliederung(alle)
    teile, gezeigt = [], set()
    for titel, text, zeilen in EBENEN + [("Weitere Stellen", "", [("", tuple(gruppen))])]:
        inhalt = ""
        for zeile, gs in zeilen:
            bs = [b for b in oben if b["gruppe"] in gs and b["schl"] not in gezeigt]
            gezeigt.update(b["schl"] for b in bs)
            if bs:
                inhalt += (f'<p class="rg-gruppe">{esc(zeile)}</p>' if zeile else "") + f'<div class="rg-karten">{"".join(_ministerium_karte(b) for b in bs)}</div>'
        if inhalt:
            teile.append(f'<section class="rg-abschnitt"><h2>{esc(titel)}</h2>' + (f'<p class="rg-lead">{esc(text)}</p>' if text else "") + inhalt + "</section>")
    if unter:
        teile.append(f'<section class="rg-abschnitt"><h2>{esc(UNTER_TITEL[0])}</h2><p class="rg-lead">{esc(UNTER_TITEL[1])}</p>'
                     + "".join(f'<p class="rg-gruppe">Unter: <a href="{ministerium_url(p)}">{esc(p["name"])}</a></p>'
                               f'<div class="rg-karten">{"".join(_ministerium_karte(b) for b in ks)}</div>' for p, ks in unter) + "</section>")
    return rahmen(request, k, "Ministerien", "r-ministerien",
                  kopf("Die Ministerien", f"{len(alle)} Behörden und Ämter bilden die Reichsverwaltung. Jedes Ministerium hat hier seine eigene Seite.", "Reichsverwaltung") + "".join(teile))


async def aktuelles(request):
    k = await anmeldung.konto(request)
    alle_m = alle_meldungen(request.app["db"])
    art, quelle = request.query.get("art", ""), request.query.get("quelle", "")
    ms = alle_m
    if art in MELDUNGSARTEN:
        ms = [m for m in ms if m.get("schl") == art or m["art"] == MELDUNGSARTEN[art]]
    if quelle:
        ms = [m for m in ms if m["quelle"] == quelle]
    quellen = sorted({m["quelle"] for m in alle_m})
    filt = ('<div class="rg-schnell">' + f'<a href="{PFAD}aktuelles/" class="{"" if art or quelle else "aktiv"}">Alle</a>'
            + "".join(f'<a href="?art={a}" class="{"aktiv" if a == art else ""}">{t}</a>' for a, t in MELDUNGSARTEN.items())
            + "".join(f'<a href="?quelle={esc(q)}" class="{"aktiv" if q == quelle else ""}">{esc(q)}</a>' for q in quellen if q != "Reichsregierung") + "</div>")
    inhalt = (f'<div class="rg-karten">{"".join(_karte(m) for m in ms)}</div>' if ms else '<p class="leer">Keine Meldungen.</p>')
    return rahmen(request, k, "Aktuelles", "r-aktuelles",
                  kopf("Aktuelles", "Pressemitteilungen, Kabinettsbeschlüsse und Reden der Reichsregierung und aller Ministerien.", "Newsroom") + filt + inhalt)


def _meldung_html(m, k, bearb_url):
    art = MELDUNGSARTEN.get(m["art"], "Meldung")
    entwurf = '<div class="hinweis">Entwurf – noch nicht veröffentlicht.</div>' if m["status"] != "veroeffentlicht" else ""
    bearb = f'<p><a class="btn zweit" href="{bearb_url}">{ic("pencil")}Bearbeiten</a></p>' if bearb_url else ""
    return (kopf(m["titel"], esc(m["kurz"]), art) + entwurf + f'<p class="rg-datum">{datum(m["veroeffentlicht"] or m["erstellt"], True)}</p>'
            f'<div class="rg-text">{absatz(m["text"])}</div>' + bearb)


async def meldung(request):
    k = await anmeldung.konto(request)
    m = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE id=?", (request.match_info["id"],)).fetchone()
    if not m or (m["status"] != "veroeffentlicht" and not ist_redaktion(k)):
        raise web.HTTPNotFound(text="Meldung nicht gefunden.")
    if m["ressort"] in ORGANE:
        umleiten(f'{ORGANE[m["ressort"]]["basis"]}aktuelles/{m["id"]}/')
    if m["ressort"]:
        umleiten(f'{PFAD}{m["ressort"]}/meldungen/{m["id"]}/')
    return rahmen(request, k, m["titel"], "r-aktuelles", _meldung_html(m, k, f'{PFAD}intern/{m["id"]}/' if ist_redaktion(k) else ""),
                  krumen=[("Aktuelles", PFAD + "aktuelles/"), (m["titel"], None)])


# ---------------------------------------------------------------- Organigramm der Reichsverwaltung (wiedergegeben aus organigramme.py, kein Absprung zur Hauptseite)

ORG_CSS = """<style>
.rgo-tab-rahmen{overflow-x:auto;margin:6px 0 26px}
.rgo-tab{width:100%;border-collapse:collapse;font-size:15px;min-width:560px}
.rgo-tab th,.rgo-tab td{text-align:left;vertical-align:top;padding:11px 14px 11px 0;border:0;border-bottom:1px solid var(--linie)}
.rgo-tab thead th{font-size:13px;color:var(--grau);font-weight:600;border-bottom:1px solid var(--ink)}
.rgo-tab tbody th{font-weight:650;white-space:nowrap}
.rgo-amt{min-width:0;max-width:860px}
.rgo-amt td.bg{white-space:nowrap;font-variant-numeric:tabular-nums}
.rgo-amt td.geh{font-variant-numeric:tabular-nums;white-space:nowrap}
.rgo-zus{display:block;font-size:13px;color:var(--grau);font-weight:400;white-space:normal}
.rgo-amt td.nr{width:44px;color:var(--grau);font-variant-numeric:tabular-nums;padding-right:10px}
.rgo-amt tr.gr th{padding-top:22px;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#1f2f45;border-bottom:2px solid #1f2f45;white-space:normal}
.rgo-amt tbody tr.gr:first-child th{padding-top:6px}
.rgo-amt tr.aw td{font-style:italic;color:var(--grau);font-size:14px}
.rgo-amt tr.spitze td{font-weight:650}
.rgo-hinweis{font-size:14px;color:var(--grau);margin:-14px 0 0}
/* Organigramm in den Farben der Reichsregierung (statt Elfenbein/Gold der Hauptseite) – nur auf /regierung/ */
html:root .oge{--navy-950:#16202f;--navy-900:#1f2f45;--navy-800:#2a3d58;--navy-700:#3a5170;--navy-100:#e7ebf1;
 --gold-700:#8a6a12;--gold-600:#b8902a;--gold-500:#f2c94c;--gold-300:#f2c94c;--ivory:#f5f6f8;--paper:#fff;--white:#fff;
 --ink:#16171a;--ink-2:#3d4148;--muted:#6b6f76;--rule:#e3e4e8;--rule-strong:#b9c0cb;--serif:var(--schrift);--sans:var(--schrift);
 --og-beschluss:#1f4e8c;--og-kontrolle:#1f2f45;--og-gliederung:#b9c0cb}
html:root .oge .org-flaeche{background:linear-gradient(180deg,#f8f9fb,#eef1f5);border:1px solid var(--linie)}
html:root .oge .og-bahn rect{fill:rgba(31,47,69,.045)}html:root .oge .og-bahn.alt rect{fill:rgba(31,78,140,.06)}
html:root .oge .og-bahn text{font:650 20px var(--schrift);fill:#1f2f45;letter-spacing:.04em;text-transform:uppercase}
html:root .oge .og-knoten text{font-family:var(--schrift)}
html:root .oge .og-knoten.is-hover .og-feld{fill:#fff;stroke:#1f4e8c}
html:root .oge .og-initial-kreis{fill:#1f2f45;stroke:#f2c94c}
html:root .oge .og-initial{font-family:var(--schrift);fill:#fff!important}
html:root .oge .karte-legende-item{background:#fff;border:1px solid var(--linie);border-left-width:1px;color:var(--ink)}
html:root .oge .karte-legende-item[aria-pressed="true"]{border-color:#1f2f45;box-shadow:inset 0 0 0 1px #1f2f45}
html:root .oge .karte-legende-item[aria-pressed="false"]{opacity:.7}
html:root .oge .btn-line{background:#fff}
html:root .oge .btn-line:hover{background:#1f2f45;border-color:#1f2f45;color:#fff}
html:root .oge .karte-flaeche:focus-visible{outline-color:#1f4e8c}
html:root .oge .dialog{border-color:var(--linie);color:var(--ink)}
html:root .oge .dialog h1,html:root .oge .dialog h2,html:root .oge .dialog h3{font-family:var(--schrift)}
</style>"""


# (Amtsbezeichnung, Besoldungsgruppe aus besoldung.py / bs_gruppen, Zuschlag in Kronen); * = Anwärter ohne Rangnummer
AMTSBEZEICHNUNGEN = [
    ("Mittlerer Verwaltungsdienst", [("Amtsmeister", "A3"), ("Oberamtsmeister", "A4"), ("Regierungssekretär", "A6"), ("Regierungsobersekretär", "A7"),
                                     ("Regierungshauptsekretär", "A8"), ("Regierungsamtsinspektor", "A9"), ("*Regierungsinspektoranwärter", "")]),
    ("Gehobener Dienst", [("Regierungsinspektor", "A9"), ("Regierungsoberinspektor", "A10"), ("Regierungsamtmann", "A11"), ("Regierungsamtsrat", "A12"),
                          ("*Regierungsratanwärter", "")]),
    ("Höherer Dienst", [("Regierungsrat", "A13"), ("Regierungsoberrat", "A14"), ("Regierungsdirektor", "A15"), ("Leitender Regierungsdirektor", "A16")]),
    ("Besondere Verwaltungsämter", [("Ministerialrat", "A16"), ("Ministerialdirigent", "B6"), ("Ministerialdirektor", "B9"),
                                    ("Staatssekretär / Konsul / Oberherold", "B11")]),
    ("Reichsregierung", [("Generaldirektor / Generalkonsul / Reichskronkommissar", "B12", "Reichskronkommissar: Grundamt + Zuschlag 2.500 Kr"),
                         ("Vizekronkanzler", "", "Grundamt + Zuschlag 3.200 Kr"), ("Kronkanzler", "S2")]),
]


def _kr(heller):
    return f"{heller // 100:,} Kr".replace(",", ".")


def _amtsbezeichnungen(con):
    """Rangfolge der Amtsbezeichnungen mit Besoldungsgruppe und Grundgehalt (aus bs_gruppen); Anwärter ohne Rangnummer."""
    try:
        gehalt = {r[0]: r[1] for r in con.execute("SELECT schl, grundgehalt FROM bs_gruppen")}
    except Exception:
        gehalt = {}
    zeilen, nr = [], 0
    for gruppe, aemter in AMTSBEZEICHNUNGEN:
        zeilen.append(f'<tr class="gr"><th colspan="4" scope="rowgroup">{esc(gruppe)}</th></tr>')
        for e in aemter:
            a, bg, extra = e[0], e[1], (e[2] if len(e) > 2 else "")
            if a.startswith("*"):
                zeilen.append(f'<tr class="aw"><td class="nr"></td><td>{esc(a[1:])} (Ausbildung zum nächsthöheren Dienst)</td><td>–</td><td></td></tr>')
                continue
            nr += 1
            kl = ' class="spitze"' if gruppe == "Reichsregierung" else ""
            betrag = _kr(gehalt[bg]) if bg in gehalt else ""
            zus = f'<span class="rgo-zus">{esc(extra)}</span>' if extra else ""
            zeilen.append(f'<tr{kl}><td class="nr">{nr}</td><td>{esc(a)}</td><td class="bg">{esc(bg) or "–"}</td><td class="geh">{betrag}{zus}</td></tr>')
    return ('<div class="rgo-tab-rahmen"><table class="rgo-tab rgo-amt"><thead><tr><th></th><th>Amtsbezeichnung</th><th>Besoldungsgruppe</th>'
            '<th>Grundgehalt / Monat</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>"
            '<p class="rgo-hinweis">Aufsteigend vom Eingangsamt bis zum Kronkanzler. Anwärter stehen zwischen den Laufbahnen und tragen keine Rangnummer. '
            'Zuschläge kommen zum Grundgehalt hinzu.</p>')


RANG_CSS = """<style>
.rgr-matrix{width:100%;border-collapse:collapse;font-size:14px;min-width:720px}
.rgr-matrix th,.rgr-matrix td{padding:8px 10px;border-bottom:1px solid var(--linie);text-align:left;vertical-align:top}
.rgr-matrix thead th{font-size:13px;color:var(--grau);font-weight:600;border-bottom:1px solid var(--ink)}
.rgr-matrix tbody th{font-variant-numeric:tabular-nums;color:var(--grau);font-weight:600;white-space:nowrap}
.rgr-matrix td span{display:block}.rgr-matrix td.leer{color:#b9c0cb}
.rgr-matrix tr.krone td{text-align:center;background:#f5f6f8}
.rgr-matrix tr.krone small{display:block;color:var(--grau);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.rgr-matrix tr.leit td,.rgr-matrix tr.leit th{font-weight:650;color:var(--ink)}
.rgr-matrix tr.band th{padding-top:18px;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#1f2f45;border-bottom:2px solid #1f2f45}
.rgr-mz{color:var(--grau);font-size:12px}
.rg-hinweis-kasten{border-left:3px solid #f2c94c;background:#fffdf5;padding:12px 16px;border-radius:6px;margin:6px 0 24px}
</style>"""


def _rang_matrix(rb):
    """Rangübersicht der Reichsbehörden (Daten aus reichsbehoerden.py: RANG_SPALTEN, RANG_LEITUNG, RANG_LAUFBAHNEN)."""
    spalten, leitung, laufbahnen = getattr(rb, "RANG_SPALTEN", []), getattr(rb, "RANG_LEITUNG", []), getattr(rb, "RANG_LAUFBAHNEN", [])
    if not spalten:
        return ""

    def zelle(namen):
        if not namen:
            return '<td class="leer">–</td>'
        return "<td>" + "".join(f'<span>{esc(x[3:])} <abbr class="rgr-mz" title="mit Zulage">m. Z.</abbr></span>' if x.startswith("mZ:")
                                else f"<span>{esc(x)}</span>" for x in namen) + "</td>"
    n = len(spalten) + 1
    zeilen = [f'<tr class="krone"><td colspan="{n}"><small>Souverän</small><b>Seine Majestät der Kaiser</b></td></tr>',
              f'<tr class="krone"><td colspan="{n}"><small>Privatsekretär des Souveräns</small><b>Der Kronkanzler</b></td></tr>',
              '<tr class="leit"><th scope="row">Leitung</th>' + "".join(f"<td>{esc(x)}</td>" for x in leitung) + "</tr>"]
    for gruppe, ebenen in laufbahnen:
        zeilen.append(f'<tr class="band"><th colspan="{n}" scope="colgroup">{esc(gruppe)}</th></tr>')
        for code, zellen in ebenen:
            zeilen.append(f'<tr><th scope="row">{esc(code)}</th>{"".join(zelle(z) for z in zellen)}</tr>')
    kopf_ = "<tr><th>Ebene</th>" + "".join(f"<th>{esc(x)}</th>" for x in spalten) + "</tr>"
    return (f'<div class="rgo-tab-rahmen"><table class="rgr-matrix"><thead>{kopf_}</thead><tbody>{"".join(zeilen)}</tbody></table></div>'
            '<p class="rgo-hinweis">Gleiche Ebene bedeutet gleichen Rang. Das Kaiserliche Reichssicherheitsamt führt die Dienstgrade der Streitkräfte. '
            '<abbr title="mit Zulage">m. Z.</abbr> = mit Zulage.</p>')


def _verwaltung_texte(rb):
    """Abschnitte, die bis 28.11.2026 auf /informationen/die-reichsbehoerden/ standen: Rangübersicht, Ränge, Teilstaaten, interne Ansicht."""
    teile = [f'<section class="rg-abschnitt" id="rangübersicht"><h2>Rangübersicht der Reichsbehörden</h2>{_rang_matrix(rb)}</section>']
    raenge = getattr(rb, "RAENGE", [])
    if raenge:
        teile.append('<section class="rg-abschnitt" id="raenge"><h2>Die Ränge der Reichsverwaltung</h2><div class="rgo-tab-rahmen"><table class="rgo-tab">'
                     '<thead><tr><th>Rang</th><th>Verwendung</th></tr></thead><tbody>'
                     + "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(t)}</td></tr>' for a, t in raenge) + "</tbody></table></div></section>")
    ts = getattr(rb, "TEILSTAATEN", [])
    if ts:
        teile.append('<section class="rg-abschnitt rg-text" id="teilstaaten"><h2>Reichsbehörden und Teilstaaten</h2>'
                     + "".join(f"<p>{esc(t)}</p>" for t in ts) + "</section>")
    teile.append('<section class="rg-abschnitt rg-text" id="intern"><h2>Für Angehörige der Reichsbehörden</h2>'
                 '<p>Die Angehörigen der Reichsbehörden melden sich mit ihrem Discord-Konto an und sehen ihre Dienststelle: Personalverzeichnis, Haftregister '
                 'und die Statistik des Zollwesens. Jede Behörde sieht nur ihre eigene Dienststelle, der Kronkanzler sieht alle.</p>'
                 f'<div class="rg-knoepfe"><a class="btn" href="/informationen/die-reichsbehoerden/intern/">{ic("arrow-right")}Zur internen Ansicht</a></div></section>')
    return "".join(teile)


async def organisation(request):
    """Organisation der Reichsverwaltung (seit 28.11.2026 statt der Website-Seite der Reichsbehörden): Einleitung, Organigramm, Aufbau, Amtsbezeichnungen, Rangübersicht, Ränge, Teilstaaten."""
    k = await anmeldung.konto(request)
    alle, _ = ressorts()
    rb = _RB["mod"]
    vt = next((b for b in alle if b["gruppe"] == "vertretung"), None)
    saeulen = [
        ("Der Souverän", "Seine Majestät", "Steht an der Spitze des Reiches. Ihm unterstehen unmittelbar das Kronkanzleramt und das Reichsamt für die Kronstatthalterschaft."),
        ("Die Kanzlei", "Der Kronkanzler", "Bindeglied zwischen dem Souverän und der Verwaltung; Kronbesitz und Schatzkammer seiner Majestät."),
        ("Die Reichsbehörden", "Generaldirektoren, Staatssekretäre und der Generalkonsul", "Reichsweite Aufgaben in Sicherheit, Ordnung und Verwaltung sowie der auswärtige Dienst. Sie unterstehen dem Kronkanzler."),
    ]
    if vt:
        saeulen.append(("Die Reichsvertretung", f'{vt.get("leitung", "")}; Vizekönige, Generalgouverneure, Gouverneure, Magistrate und Bürgermeister',
                        f'{vt["name"]}: Vertretung des Souveräns in Teilstaaten und Städten ohne eigenen Regenten. Untersteht unmittelbar dem Souverän.'))
    tab = ('<div class="rgo-tab-rahmen"><table class="rgo-tab"><thead><tr><th>Säule</th><th>Leitung</th><th>Aufgabe</th></tr></thead><tbody>'
           + "".join(f'<tr><th scope="row">{esc(n)}</th><td>{esc(l)}</td><td>{esc(t)}</td></tr>' for n, l, t in saeulen) + "</tbody></table></div>")
    einl = "".join(f"<p>{esc(t)}</p>" for t in getattr(rb, "EINLEITUNG", []))
    inhalt = (ORG_CSS + RANG_CSS + kopf("Organisation der Reichsverwaltung",
                             "Alle Ämter und Behörden der Reichsverwaltung mit ihren gegenwärtigen Amtsträgern, ihr Aufbau, die Ränge und die Amtsbezeichnungen. "
                             "An der Spitze steht der Souverän; ihm unterstehen das Kronkanzleramt mit den Reichsbehörden und das Reichsamt für die Kronstatthalterschaft.")
              + (f'<section class="rg-abschnitt rg-text" id="reichsbehoerden"><h2>Die Reichsbehörden</h2>{einl}</section>' if einl else "")
              + '<section class="rg-abschnitt" id="organigramm"><h2>Organigramm</h2><p class="rgo-hinweis" style="margin:0 0 14px">Zoomen und durchsuchen; '
              'ein Klick auf ein Amt nennt Amtsträger, Aufgaben und alle Beziehungen.</p>'
              f'{organigramme.einbettung(request, "verwaltung", k)}</section>'
              f'<section class="rg-abschnitt" id="aufbau"><h2>Aufbau der Reichsverwaltung</h2>{tab}</section>'
              f'<section class="rg-abschnitt" id="amtsbezeichnungen"><h2>Amtsbezeichnungen</h2>{_amtsbezeichnungen(request.app['db'])}</section>'
              + _verwaltung_texte(rb))
    return rahmen(request, k, "Organisation", "r-organisation", inhalt)


async def organigramm_alt(request):
    raise web.HTTPFound(PFAD + "organisation/")


# ---------------------------------------------------------------- Reichskabinett (Aufbau wie bundesregierung.de/…/bundeskabinett)

KAB_CSS = """<style>
.kb-raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:18px;margin:8px 0 30px}
.kb-karte{display:flex;flex-direction:column;border:1px solid var(--linie);border-radius:var(--r);background:#fff;overflow:hidden;transition:box-shadow .2s,transform .2s}
.kb-karte:hover{box-shadow:0 14px 30px -18px rgba(16,24,40,.45);transform:translateY(-2px)}
.kb-bild{display:block;aspect-ratio:1/1;background:transparent;overflow:hidden;position:relative;border-bottom:1px solid var(--linie)}
.kb-bild img{display:block;width:100%;height:100%;object-fit:cover;object-position:center top}
.kb-bild .rg-silhouette{position:absolute;left:50%;bottom:-8%;transform:translateX(-50%);width:52%}
.kb-text{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1}
.kb-text h3{margin:0;font-size:17px;line-height:1.3}.kb-text h3 a{color:var(--ink);text-decoration:none}.kb-text h3 a:hover{color:var(--akzent)}
.kb-text a.kb-link{color:var(--akzent);text-decoration:none;font-size:14px;font-weight:600;display:inline-flex;gap:6px;align-items:center}
.kb-text a.kb-link .icon{width:15px;height:15px}.kb-text a.kb-link:hover{text-decoration:underline}
.kb-amt{color:#3d4148;font-size:14px}
.kb-person{display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);gap:clamp(20px,4vw,48px);align-items:start}
.kb-person .kb-bild{aspect-ratio:4/5;border-radius:var(--r);border:0}.kb-person .kb-bild img{object-position:center top}
@media(max-width:760px){.kb-person{grid-template-columns:1fr}.kb-person .kb-bild{max-width:340px}}
</style>"""

LEBENSLAUF_SCHEMA = """CREATE TABLE IF NOT EXISTS regierung_lebenslauf (
    konto_id TEXT PRIMARY KEY, text TEXT NOT NULL DEFAULT '', aktualisiert INTEGER NOT NULL, autor_name TEXT NOT NULL DEFAULT '');"""


def hat_rolle(eigene, rollen):
    """Hat jemand mit den Rollen `eigene` eine der `rollen`? Ein Tupel darin zählt nur, wenn alle seine Rollen da sind."""
    eigene = set(eigene or [])
    return any(set(r) <= eigene if isinstance(r, tuple) else r in eigene for r in rollen or [])


async def mitglieder_mit_rollen(request, rollen):
    """[(Konto-ID, IC-Name)] aller Träger der Rollen (Tupel = alle zusammen); IC-Name aus der Bürgerakte, sonst Discord-Name."""
    try:
        con = request.app["db"]
        return sorted(((m["id"], ic_name(con, m["id"], m["name"])) for m in await request.app["discord"].mitglieder() if hat_rolle(m["rollen"], rollen)),
                      key=lambda x: x[1])
    except Exception:
        return []


async def kabinett_liste(request):
    """[(konto_id, name, amt, ministerium)] in Ressortfolge: Kronkanzler zuerst, dann die Reichsbehörden wie in reichsbehoerden.py."""
    alle, _ = ressorts()
    out, gesehen = [], set()
    for b in alle:
        rollen = LEITUNG_ROLLEN.get(b["schl"])
        if not rollen:
            continue
        for kid, name in await mitglieder_mit_rollen(request, rollen):
            if (kid, b["schl"]) in gesehen:
                continue
            gesehen.add((kid, b["schl"]))
            amt_ = "Kronkanzler" if b["schl"] == "kanzlei" else ohne_artikel(b.get("leitung", "Leitung"))
            out.append((kid, name, amt_, b))
        if b["schl"] == "kanzlei":
            for kid, name in await vizekanzler(request):
                out.append((kid, name, "Vizekronkanzler", dict(b, bild="vizekanzler")))
    return out


async def vizekanzler(request):
    """[(Konto-ID, IC-Name)] des Vizekronkanzlers (VIZEKANZLER_IDS, nur wer auf dem Server ist)."""
    try:
        con = request.app["db"]
        return [(m["id"], ic_name(con, m["id"], m["name"])) for m in await request.app["discord"].mitglieder() if m["id"] in VIZEKANZLER_IDS]
    except Exception:
        return []


def _kb_bild(b):
    url = bild_url(b.get("bild") or b["schl"])
    return f'<img src="{url}" alt="Porträtbild">' if url else SILHOUETTE


async def reichsregierung(request):
    k = await anmeldung.konto(request)
    kab = await kabinett_liste(request)
    kanzler = next((n for _, n, _, b in kab if b["schl"] == "kanzlei"), None)
    kanzler_id = next((i for i, _, _, b in kab if b["schl"] == "kanzlei"), None)
    weitere = len({i for i, _, _, b in kab if b["schl"] != "kanzlei" and i != kanzler_id})
    personen = {}   # eine Karte je Person, mehrere Ämter zusammengefasst
    for kid, name, amt_, b in kab:
        personen.setdefault(kid, [name, [], []])
        personen[kid][1].append(amt_)
        personen[kid][2].append(b)
    einleitung = (f"Die aktuelle Reichsregierung besteht aus {esc(leitung_titel('Kronkanzler', [kanzler])) if kanzler else 'dem Kronkanzler'} sowie {weitere} "
                  f"{'Leiterin oder Leiter' if weitere == 1 else 'Leiterinnen und Leitern'} der Reichsbehörden. Gemeinsam bilden sie das Reichskabinett. "
                  "Hier finden Sie ihre Lebensläufe sowie Informationen zu den jeweiligen Ministerien.")
    karten = "".join(
        f'<article class="kb-karte"><a class="kb-bild" href="{PFAD}reichsregierung/{kid}/" aria-hidden="true" tabindex="-1">{_kb_bild(b)}</a>'
        f'<div class="kb-text"><h3><a href="{PFAD}reichsregierung/{kid}/">{esc(name)}</a></h3><span class="kb-amt">{esc(" und ".join(aemter_))}</span>'
        f'<a class="kb-link" href="{PFAD}reichsregierung/{kid}/#lebenslauf">{ic("arrow-right")}Lebenslauf</a>'
        + "".join(f'<a class="kb-link" href="{ministerium_url(b)}">{ic("arrow-right")}{esc(b["name"])}</a>' for b in bs) + '</div></article>'
        for kid, (name, aemter_, bs) in personen.items() for b in bs[:1])
    alle, _ = ressorts()
    besetzt = {b["schl"] for _, _, _, b in kab}
    frei = [b for b in alle if LEITUNG_ROLLEN.get(b["schl"]) and b["schl"] not in besetzt]
    frei_html = ("<h2>Zurzeit unbesetzt</h2><ul class=\"rg-liste\">" + "".join(
        f'<li><a href="{ministerium_url(b)}">{esc(b["name"])}</a><span class="rg-datum">{esc(b.get("leitung", ""))}</span></li>' for b in frei) + "</ul>") if frei else ""
    inhalt = (KAB_CSS + kopf("Reichskabinett", einleitung, "Die Reichsregierung")
              + f'<section class="rg-abschnitt"><h2>Das Reichskabinett</h2><div class="kb-raster">{karten or "<p class=leer>Keine Angaben.</p>"}</div>{frei_html}</section>'
              + f'<section class="rg-abschnitt"><h2>Mehr zum Reichskabinett</h2><ul class="rg-liste"><li><a href="{PFAD}ministerien/">Alle Ministerien</a></li>'
              f'<li><a href="{PFAD}aktuelles/?art=kabinett">Kabinettsbeschlüsse</a></li><li><a href="/der-souveraen/">Der Souverän</a></li></ul></section>')
    return rahmen(request, k, "Reichskabinett", "r-regierung", inhalt)


def _darf_lebenslauf(k, kid):
    return bool(k) and bool(k["mitglied"]) and (k["id"] == kid or ist_redaktion(k))


async def kabinett_person(request):
    k = await anmeldung.konto(request)
    kid = request.match_info["id"]
    aemter = [(n, a, b) for i, n, a, b in await kabinett_liste(request) if i == kid]
    if not aemter:
        raise web.HTTPNotFound(text="Kein Mitglied des Reichskabinetts.")
    name, _, b0 = aemter[0]
    con = request.app["db"]
    lv = con.execute("SELECT * FROM regierung_lebenslauf WHERE konto_id=?", (kid,)).fetchone()
    text = absatz(lv["text"]) if lv and lv["text"].strip() else '<p class="leer">Der Lebenslauf wird noch ergänzt.</p>'
    aemter_html = "".join(f'<li><a href="{ministerium_url(b)}">{esc(b["name"])}</a><span class="rg-datum">{esc(a)}</span></li>' for _, a, b in aemter)
    bearb = ""
    if _darf_lebenslauf(k, kid):
        bearb = ('<p style="margin-top:18px">' + modal_knopf("lv-modal", "Lebenslauf bearbeiten") + "</p>"
                 + modal("lv-modal", "Lebenslauf bearbeiten",
                         f'<form class="rg-form" method="post" action="{PFAD}reichsregierung/{kid}/lebenslauf">{csrf_feld(request)}'
                         f'<label>Lebenslauf (Absätze mit Leerzeile trennen)<textarea name="text" style="min-height:300px" maxlength="12000">{esc(lv["text"] if lv else "")}</textarea></label>'
                         f'<div class="rg-knoepfe"><button class="btn" type="submit">{ic("check")}Speichern</button>'
                         '<button class="btn zweit" type="button" data-modal-zu>Abbrechen</button></div></form>'))
    stand = f'<p class="rg-datum">Stand: {datum(lv["aktualisiert"])}</p>' if lv and lv["text"].strip() else ""
    inhalt = (KAB_CSS + f'<div class="kb-person"><div class="kb-bild">{_kb_bild(b0)}</div><div>'
              + kopf(name, " · ".join(esc(a) for _, a, _ in aemter), "Reichskabinett")
              + f'<h2>Ämter</h2><ul class="rg-liste">{aemter_html}</ul>'
              + f'<h2 id="lebenslauf">Lebenslauf</h2><div class="rg-text">{text}</div>{stand}{bearb}</div></div>')
    return rahmen(request, k, name, "r-regierung", inhalt, krumen=[("Reichskabinett", PFAD + "reichsregierung/"), (name, None)])


async def kabinett_lebenslauf(request):
    kid = request.match_info["id"]
    k, form = await post_pruefen(request, lambda k: _darf_lebenslauf(k, kid))
    con = request.app["db"]
    con.execute("INSERT INTO regierung_lebenslauf (konto_id, text, aktualisiert, autor_name) VALUES (?,?,?,?) "
                "ON CONFLICT(konto_id) DO UPDATE SET text=excluded.text, aktualisiert=excluded.aktualisiert, autor_name=excluded.autor_name",
                (kid, (form.get("text") or "").strip()[:12000], int(time.time()), k["name"]))
    con.commit()
    weiter(f"{PFAD}reichsregierung/{kid}/#lebenslauf", "Lebenslauf gespeichert.")


async def suche(request):
    k = await anmeldung.konto(request)
    con = request.app["db"]
    q = (request.query.get("q") or "").strip()[:80]
    treffer = []
    if len(q) >= 2:
        ql = q.lower()
        treffer += [(m["art"] + " · " + m["quelle"], m["titel"], m["url"]) for m in alle_meldungen(con) if ql in (m["titel"] + " " + m["kurz"]).lower()]
        alle, _ = ressorts()
        treffer += [("Ministerium", b["name"], ministerium_url(b)) for b in alle if ql in (b["name"] + " " + b.get("lead", "") + " " + " ".join(b.get("aufgaben", []))).lower()]
        for s in SUCHE:
            try:
                treffer += s(con, q)
            except Exception:
                pass
        gesehen, eindeutig = set(), []
        for t in treffer:
            if t[2] not in gesehen:
                gesehen.add(t[2])
                eindeutig.append(t)
        treffer = eindeutig
    form = (f'<form class="rg-form" action="{PFAD}suche/" style="grid-template-columns:1fr auto;align-items:end">'
            f'<label>Suchbegriff<input type="search" name="q" value="{esc(q)}" autofocus></label><button class="btn" type="submit">{ic("search")}Suchen</button></form>')
    if not q:
        erg = ""
    elif treffer:
        erg = f'<p>{len(treffer)} Treffer für „{esc(q)}“</p><ul class="rg-liste">' + "".join(
            f'<li><a href="{esc(u)}">{esc(t)}</a></li>' for a, t, u in treffer) + "</ul>"
    else:
        erg = f'<p class="leer">Keine Treffer für „{esc(q)}“.</p>'
    return rahmen(request, k, "Suche", "r-suche", kopf("Suche") + form + erg, q=q)


# ---------------------------------------------------------------- Unterseite je Ministerium (/regierung/<schl>/)

def darf_schreiben(k, ressort):
    """Redaktion eines Ministeriums: Kaiser, Kronkanzler, OOC-Admins und die Leitung des Ministeriums."""
    if ist_redaktion(k):
        return True
    return bool(k) and bool(k["mitglied"]) and bool(ressort) and hat_rolle(k["rollen"], ORGANE[ressort]["rollen"] if ressort in ORGANE else LEITUNG_ROLLEN.get(ressort, []))


def _ministerium(request):
    alle, gruppen = ressorts()
    b = next((x for x in alle if x["schl"] == request.match_info["schl"]), None)
    if not b:
        raise web.HTTPNotFound(text="Ministerium nicht gefunden.")
    return b, gruppen


def portal_ministerium(b, k):
    s = b["schl"]
    nav = [("Übersicht", "", [("m-start", "Übersicht", "")]), ("Aufgaben", "aufgaben/", [("m-aufgaben", "Aufgaben", "aufgaben/")]),
           ("Meldungen", "meldungen/", [("m-meldungen", "Meldungen", "meldungen/")])]
    if s in ("kanzlei", "krs"):
        nav.insert(1, ("Das Amt", "das-amt/", [("m-amt", "Das Amt", "das-amt/")]))
    if s in REICHSAEMTER_SEITE and b.get("nachgeordnet"):
        nav.insert(1, ("Die Reichsämter", "reichsaemter/", [("m-reichsaemter", "Die Reichsämter", "reichsaemter/")]))
    if darf_schreiben(k, s):
        nav.append(("Redaktion", "redaktion/", [("m-redaktion", "Redaktion", "redaktion/")]))
    return {"basis": f"{PFAD}{s}/", "logo": logo_von(s), "name": b["name"], "start": b.get("kurz") or b["name"], "nav": nav}


def _meldungen_von(con, s, alle=False):
    return con.execute("SELECT * FROM regierung_meldungen WHERE ressort=?" + ("" if alle else " AND status='veroeffentlicht'")
                       + " ORDER BY COALESCE(veroeffentlicht, erstellt) DESC LIMIT 200", (s,)).fetchall()


def _mkarte(b, m):
    return (f'<a class="rg-karte" href="{PFAD}{b["schl"]}/meldungen/{m["id"]}/">'
            f'<h3>{esc(m["titel"])}</h3><p>{esc(m["kurz"])}</p><span class="rg-datum">{datum(m["veroeffentlicht"])}</span></a>')


# Kopfbereich der Ministeriumsseiten im Aufbau des Kronkanzleramts: Foto des Dienstsitzes, Name, Kurztext, Knöpfe, Adler.
# Schlüssel -> (Bildunterschrift, Bildausschnitt). Fotos in statisch/gebaeude/<schl>-{1280,640}.webp, Nachweise in nachweise.json
# (zentralbank, reichskasse, heroldsamt, polizei, katastrophenschutz, inneres, verkehr samt Reichsämtern, arbeit: vom Nutzer gestellte Bilder ohne bekannte Quelle, daher ohne Eintrag).
GEBAEUDE_ORDNER = os.path.join(config.HIER, "statisch", "gebaeude")
KOPFBILDER = {
    "zentralbank": ("Hauptdienststelle der Zentralbank", "62% 40%"),
    "reichskasse": ("Zentrale der Reichskasse", "60% 50%"),
    "kronstatthalterschaft": ("Berliner Schloss", "60% 50%"),
    "polizei": ("Reichspolizeipräsidium", "60% 55%"),
    "katastrophenschutz": ("Reichsleitstelle des Katastrophenschutzes", "50% 50%"),
    "verkehr": ("Reichsbehörde für das Verkehrswesen", "50% 35%"),
    # seit 07.12.2026 der Verkehrsbehörde nachgeordnet, im selben Gebäude (Kopie des Verkehrsfotos)
    "eisenbahn": ("Reichsbehörde für das Verkehrswesen", "50% 35%"),
    "schifffahrt": ("Reichsbehörde für das Verkehrswesen", "50% 35%"),
    "autoverkehr": ("Reichsbehörde für das Verkehrswesen", "50% 35%"),
    "luftfahrt": ("Reichsbehörde für das Verkehrswesen", "50% 35%"),
    "zoll": ("Generalzolldirektion", "50% 50%"),
    "inquisition": ("Strafjustizgebäude Moabit", "60% 30%"),
    "generalkonsulat": ("Generalkonsulat in Hannover", "50% 50%"),   # seit 09.12.2026 neues Haus in Hannover (Nutzerbild, ohne Quelle)
    "schatzamt": ("Detlev-Rohwedder-Haus", "50% 45%"),
    "heroldsamt": ("Schloss Drachenburg", "55% 30%"),
    "inneres": ("Reichsinnenamt", "50% 55%"),
    "forschung": ("Reichsforschungsamt Kapelle-Ufer", "50% 40%"),
    "gesundheit": ("Reichsgesundheitsamt Friedrichstraße", "50% 40%"),
    "einwanderung": ("Generalzolldirektion", "50% 50%"),   # seit 02.12.2026 im Gebäude des Zolls
    "arbeit": ("Reichsarbeitsamt Wilhelmstraße", "50% 55%"),
}
KOPFBILDER_WEBSITE = {"crownestates": ("ikanzleramtberlin02", "Kronkanzleramt in Groß-Berlin"), "krs": ("id95204a0ee5b49e1", "Hauptquartier des KRS")}
KOPF_CSS = """<style>
.ks-held>.ks-wappen.ks-stern{height:clamp(110px,15vw,190px);filter:drop-shadow(0 8px 20px rgba(0,0,0,.5))}
@media(max-width:760px){.ks-held>.ks-wappen.ks-stern{height:96px;justify-self:start}}
.ks-held>.ks-wappen.ks-adler{height:clamp(90px,13vw,160px);filter:drop-shadow(1px 0 0 #fff) drop-shadow(-1px 0 0 #fff) drop-shadow(0 1px 0 #fff) drop-shadow(0 -1px 0 #fff)}
.ks-held>p.ks-nachweis{position:absolute;z-index:2;right:12px;bottom:6px;margin:0;max-width:calc(100% - 24px);font-size:11px;line-height:1.35;text-align:right;color:rgba(255,255,255,.75);text-shadow:0 1px 3px rgba(0,0,0,.9)}
.ks-held>p.ks-nachweis a{color:inherit;text-decoration:underline}
@media(max-width:760px){.ks-held:has(>p.ks-nachweis){padding-bottom:52px}}
@media(max-width:760px){.ks-held>.ks-wappen.ks-adler{height:80px;justify-self:start}}
</style>"""


def _nachweise():
    try:
        with open(os.path.join(GEBAEUDE_ORDNER, "nachweise.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


# Eigenes Emblem im Kopfbild statt Adler mit Balken (amt_logos/<name>.png, Vorlagen in werkzeuge/logo_grundlage/), Nutzervorgabe 06.12.2026
KOPF_EMBLEME = {"polizei": ("polizeistern", "Polizeistern"), "zoll": ("zollstern", "Zollstern")}


def ministerium_kopf(schl, titel, lead, knoepfe):
    """knoepfe: [(Symbol, Text, URL)], der erste ist der Hauptknopf."""
    bild, nachweis = "", ""
    if schl in KOPFBILDER:
        unter, lage = KOPFBILDER[schl]
        def url(w):
            v = int(os.path.getmtime(os.path.join(GEBAEUDE_ORDNER, f"{schl}-{w}.webp")))
            return f"{PFAD}gebaeude/{schl}-{w}.webp?v={v}"
        bild = (f'<img class="ks-foto" src="{url(1280)}" srcset="{url(640)} 640w, {url(1280)} 1280w" sizes="100vw" '
                f'alt="{esc(unter)}" style="object-position:{lage}" fetchpriority="high">')
        n = _nachweise().get(schl)
        if n:
            nachweis = (f'<p class="ks-nachweis">{esc(unter)} · Foto: <a href="{esc(n["seite"])}" rel="noopener" target="_blank">{esc(n["autor"])}</a>, '
                        f'<a href="{esc(n["lizenzurl"])}" rel="license noopener" target="_blank">{esc(n["lizenz"])}</a>, verkleinert und beschnitten</p>')
    elif schl in KOPFBILDER_WEBSITE:
        iid, unter = KOPFBILDER_WEBSITE[schl]
        bild = f'<img class="ks-foto" src="/assets/img/{iid}-1280.webp" alt="{esc(unter)}" fetchpriority="high">'
    kn = "".join(f'<a class="btn{" zweit" if i else ""}" href="{esc(u)}">{ic(s)}{esc(x)}</a>' for i, (s, x, u) in enumerate(knoepfe))
    emblem = f'<img class="ks-wappen ks-adler" src="{PFAD}logo/kanzler-kurz.png" alt="">'
    if schl in KOPF_EMBLEME and os.path.isfile(os.path.join(LOGO_ORDNER, KOPF_EMBLEME[schl][0] + ".png")):
        name, alt = KOPF_EMBLEME[schl]
        v = int(os.path.getmtime(os.path.join(LOGO_ORDNER, name + ".png")))
        emblem = f'<img class="ks-wappen ks-stern" src="{PFAD}logo/{name}.png?v={v}" alt="{esc(alt)}">'
    return (KRONKANZLERAMT_CSS + KOPF_CSS + f'<section class="ks-held">{bild}<div><h2>{esc(titel)}</h2><p>{esc(lead)}</p>'
            f'<div class="rg-knoepfe">{kn}</div></div>{emblem}{nachweis}</section>')


def auf_der_karte(con, typ):
    """Hat die Reichskarte im aktuellen Stand ein Gebäude dieses Typs? Sonst führt der Knopf ins Leere."""
    import karte
    return any(g["typ"] == typ for g in karte.aktuell(con)["stand"].get("gebaeude") or [])


async def gebaeude_foto(request):
    schl, w = request.match_info["schl"], request.match_info["w"]
    p = os.path.join(GEBAEUDE_ORDNER, f"{schl}-{w}.webp")
    if schl not in KOPFBILDER or not os.path.isfile(p):
        raise web.HTTPNotFound()
    return web.FileResponse(p, headers={"Cache-Control": "no-cache", "Content-Type": "image/webp"})


async def ministerium_start(request):
    k = await anmeldung.konto(request)
    b, gruppen = _ministerium(request)
    con = request.app["db"]
    if b["schl"] == "kanzlei":
        return await _kanzlei_start(request, k, b, con)
    rollen = LEITUNG_ROLLEN.get(b["schl"])
    namen = await namen_mit_rollen(request, rollen) if rollen else []
    s = b["schl"]
    knoepfe = []
    if s in WEBAUFTRITTE and not WEBAUFTRITTE[s].startswith(PFAD):
        knoepfe.append(("arrow-right", f'Zum Portal: {b.get("kurz") or b["name"]}', WEBAUFTRITTE[s]))
    if s == "krs":
        knoepfe.append(("landmark", "Das Amt", f"{PFAD}{s}/das-amt/"))
    if s in REICHSAEMTER_SEITE and b.get("nachgeordnet"):
        knoepfe.append(("building", "Die Reichsämter", f"{PFAD}{s}/reichsaemter/"))
    knoepfe += [("file-text", "Aufgaben und Organisation", f"{PFAD}{s}/aufgaben/"), ("users", "Meldungen", f"{PFAD}{s}/meldungen/")]
    if auf_der_karte(con, s):
        knoepfe.append(("map-pin", "Auf der Reichskarte", f"/karte/?typ={s}"))
    if s in REICHSAEMTER_SEITE and len(knoepfe) > 3:   # Meldungen stehen schon in Navigation und Abschnitt, die Karte soll sichtbar bleiben
        knoepfe = [x for x in knoepfe if x[1] != "Meldungen"]
    held = ministerium_kopf(s, b["name"], b.get("lead", ""), knoepfe[:3])
    kurz = b.get("kurz") or b["name"]
    basis = f'{PFAD}{b["schl"]}/'
    leitung = leitung_block(leitung_titel(b.get("leitung", "Leitung"), namen), b["schl"],
                            [(f"Die Leitung des Amtes", basis + "aufgaben/#leitung"), ("Reden", basis + "meldungen/?art=rede"),
                             ("Pressemitteilungen", basis + "meldungen/?art=pressemitteilung"), ("Aufgaben und Organisation", basis + "aufgaben/")])
    ms = _meldungen_von(con, b["schl"])[:3]
    meld = (f'<section class="rg-abschnitt"><h2>Meldungen <a href="{PFAD}{b["schl"]}/meldungen/">Alle Meldungen</a></h2>'
            + (f'<div class="rg-karten">{"".join(_mkarte(b, m) for m in ms)}</div>' if ms else '<p class="leer">Noch keine Meldungen.</p>') + "</section>")
    auf = b.get("aufgaben", [])
    aufgaben = (f'<section class="rg-abschnitt"><h2>Aufgaben <a href="{PFAD}{b["schl"]}/aufgaben/">Mehr erfahren</a></h2><ul class="rg-text">'
                + "".join(f"<li>{esc(a)}</li>" for a in auf[:4]) + "</ul></section>") if auf else ""
    bilder = GALERIE(con, b["schl"]) if GALERIE else ""
    aemter = _reichsaemter_kurz(b) if s in REICHSAEMTER_SEITE else ""
    return rahmen(request, k, b["name"], "m-start", held + leitung + aemter + aufgaben + meld + bilder, portal=portal_ministerium(b, k), krumen=[])


KRONKANZLERAMT_CSS = """<style>
.ks-held{position:relative;min-height:clamp(400px,44vw,540px);border-radius:calc(var(--r) + 4px);overflow:hidden;margin:0 0 30px;color:#fff;display:grid;
 grid-template-columns:minmax(0,1fr) auto;align-items:end;gap:24px;padding:clamp(22px,4vw,48px);box-sizing:border-box;box-shadow:0 12px 34px -18px rgba(16,24,40,.55);background:var(--kopf)}
.ks-held>.ks-foto{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:60% 62%}
.ks-held::before{content:"";position:absolute;inset:0;z-index:1;background:linear-gradient(90deg,rgba(18,30,52,.88),rgba(18,30,52,.5) 46%,rgba(18,30,52,.05) 78%),linear-gradient(0deg,rgba(18,30,52,.65),transparent 60%)}
.ks-held>div,.ks-held>.ks-wappen{position:relative;z-index:2}
html:root main .ks-held h2{border:0;margin:0 0 10px;padding:0;color:#fff;font-size:clamp(28px,4.4vw,46px);line-height:1.1;font-weight:650;letter-spacing:-.02em;text-transform:none;display:block}
.ks-held p{margin:0 0 20px;max-width:560px;font-size:clamp(15.5px,1.5vw,17.5px);line-height:1.5;color:rgba(255,255,255,.92)}
.ks-wappen{height:clamp(150px,20vw,240px);width:auto;filter:drop-shadow(0 8px 20px rgba(0,0,0,.55))}
html:root .ks-held .btn{background:#fff;color:var(--kopf);border-color:#fff}
html:root .ks-held .btn.zweit{background:rgba(18,30,52,.42);color:#fff;border-color:rgba(255,255,255,.55);box-shadow:none}
.ks-teil{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:clamp(22px,4vw,56px);align-items:center;margin:0 0 56px}
.ks-teil.um>figure{order:2}.ks-teil.um{grid-template-columns:minmax(0,1fr) minmax(0,1.15fr)}
.ks-teil figure{margin:0}.ks-teil figure img{display:block;width:100%;aspect-ratio:3/2;object-fit:cover;border-radius:calc(var(--r) + 2px);box-shadow:0 18px 40px -26px rgba(16,24,40,.6)}
.ks-teil figcaption{font-size:12.5px;color:var(--grau);margin-top:8px}
html:root main .ks-teil h2{border:0;padding:0;margin:0 0 12px;font-size:clamp(22px,2.6vw,30px);font-weight:600;text-transform:none;letter-spacing:-.01em;color:var(--ink);display:block}
.ks-teil p{margin:0 0 12px;font-size:16px;line-height:1.6}
.ks-gitter{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:14px}
.ks-kachel{border:1px solid var(--linie);border-radius:var(--r);background:#fff;padding:20px;font-size:15px;line-height:1.5}
.ks-kachel .icon{width:26px;height:26px;color:var(--akzent);margin-bottom:10px;display:block}
.ks-symbole{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:0 0 4px}
.ks-symbole figure{margin:0;border:1px solid var(--linie);border-radius:var(--r);background:#fff;padding:24px 18px 18px;text-align:center}
.ks-symbole img{display:block;height:clamp(150px,19vw,230px);width:auto;max-width:100%;object-fit:contain;margin:0 auto 14px}
.ks-symbole b{display:block;font-size:16px}.ks-symbole figcaption{font-size:14px;color:#50555d;line-height:1.45}
.ks-flotte{position:relative;border-radius:calc(var(--r) + 2px);background:var(--kopf);color:#fff;padding:clamp(22px,4vw,40px);margin:0 0 52px}
html:root main .ks-flotte h2{border:0;padding:0;margin:0 0 6px;color:#fff;font-size:clamp(21px,2.4vw,28px);font-weight:600;text-transform:none;letter-spacing:-.01em;display:block}
.ks-flotte>p{margin:0 0 20px;color:rgba(255,255,255,.78)}
.ks-flotte ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,225px),1fr));gap:10px}
.ks-flotte li a{display:block;padding:13px 16px;border:1px solid rgba(255,255,255,.18);border-radius:12px;color:#fff;text-decoration:none;background:rgba(255,255,255,.05);transition:background .15s}
.ks-flotte li a:hover{background:rgba(255,255,255,.14)}.ks-flotte b{display:block;font-size:15.5px}.ks-flotte small{color:rgba(255,255,255,.7);font-size:13px}
@media(max-width:760px){.ks-held{grid-template-columns:1fr;min-height:520px}.ks-wappen{height:110px;order:-1;align-self:end}
 .ks-held::before{background:linear-gradient(0deg,rgba(18,30,52,.94) 35%,rgba(18,30,52,.2))}.ks-teil,.ks-teil.um{grid-template-columns:1fr}.ks-teil.um>figure{order:0}
 .ks-symbole{grid-template-columns:1fr}.ks-symbole img{height:170px}}
</style>"""


def _kfoto(iid, text, unter=""):
    return (f'<figure><img src="/assets/img/{iid}-1280.webp" srcset="/assets/img/{iid}-640.webp 640w, /assets/img/{iid}-1280.webp 1280w" '
            f'sizes="(min-width:760px) 55vw, 100vw" alt="{esc(text)}" loading="lazy" decoding="async"><figcaption>{esc(unter or text)}</figcaption></figure>')


KANZLEI_CSS = """<style>
.kz-held{position:relative;overflow:hidden}
.kz-held::after{content:"";position:absolute;inset:auto -60px -80px auto;width:340px;height:340px;border-radius:50%;
 background:radial-gradient(circle,rgba(242,201,76,.16),transparent 70%);pointer-events:none}
.kz-band{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr));gap:0;border:1px solid var(--linie);border-radius:var(--r);
 background:#fff;margin:0 0 40px;overflow:hidden}
.kz-band>div{padding:18px 20px;border-right:1px solid var(--linie)}.kz-band>div:last-child{border-right:0}
.kz-band small{display:block;color:var(--grau);font-size:12px;letter-spacing:.06em;text-transform:uppercase;font-weight:650;margin-bottom:6px}
.kz-band b{display:block;font-size:17px;line-height:1.3;color:var(--ink)}.kz-band span{display:block;color:#50555d;font-size:13.5px;margin-top:3px}
@media(max-width:700px){.kz-band>div{border-right:0;border-bottom:1px solid var(--linie)}.kz-band>div:last-child{border-bottom:0}}
.kz-zitat{margin:44px 0;padding:30px clamp(20px,5vw,56px);border-radius:var(--r);background:var(--kopf);color:#fff;display:grid;
 grid-template-columns:auto 1fr;gap:22px;align-items:center}
.kz-zitat img{width:90px;height:auto;filter:drop-shadow(1px 0 0 #fff) drop-shadow(-1px 0 0 #fff) drop-shadow(0 1px 0 #fff) drop-shadow(0 -1px 0 #fff)}
.kz-zitat p{margin:0;font-size:clamp(16px,1.8vw,19px);line-height:1.5}.kz-zitat small{display:block;margin-top:8px;color:rgba(255,255,255,.65);font-size:13px}
@media(max-width:600px){.kz-zitat{grid-template-columns:1fr}}
</style>"""

async def _kanzlei_start(request, k, b, con):
    """Eigene Startseite des Kronkanzleramts: Kronkanzler und Vizekronkanzler, das Amt auf einen Blick, Aufgaben, Geschäftsbereich, Meldungen."""
    basis = f'{PFAD}kanzlei/'
    kanzler = await namen_mit_rollen(request, [amt.ROLLE_KANZLER])
    kanzler_ids = [i for i, _ in await mitglieder_mit_rollen(request, [amt.ROLLE_KANZLER])]
    vize = await vizekanzler(request)
    held = ('<section class="ks-held"><img class="ks-foto" src="/assets/img/ikanzleramtamtssitz-1280.webp" alt="Das Kronkanzleramt in Groß-Berlin" fetchpriority="high">'
            f'<div><h2>{esc(b["name"])}</h2><p>{esc(b.get("lead", ""))}</p>'
            f'<div class="rg-knoepfe"><a class="btn" href="{PFAD}reichsregierung/">{ic("users")}Das Reichskabinett</a>'
            f'<a class="btn zweit" href="{basis}das-amt/">{ic("landmark")}Das Amt des Kronkanzlers</a>'
            f'<a class="btn zweit" href="{PFAD}fahrzeuge/kanzlei/">{ic("flag")}Flugbereitschaft und Fahrdienst</a></div></div>'
            '<img class="ks-wappen" src="/assets/img/i0315259ab08a3c08-640.webp" alt="Amtswappen des Kronkanzlers"></section>')
    sitz = ('<section class="ks-teil">' + _kfoto("ikanzleramtberlin02", "Kronkanzleramt in Groß-Berlin")
            + '<div><h2>Der Amtssitz in Groß-Berlin</h2><p>Im Kronkanzleramt in der Reichshauptstadt Groß-Berlin laufen die Fäden zwischen dem Souverän und allen Reichsbehörden zusammen. '
            'Von hier aus leitet der Kronkanzler die Arbeit der Reichsregierung.</p>'
            f'<div class="rg-knoepfe"><a class="btn zweit" href="/karte/?typ=kanzlei">{ic("map-pin")}Auf der Reichskarte</a></div></div></section>')
    residenz = ('<section class="ks-teil um">' + _kfoto("ibruehlaugustusb01", "Schlösser Brühl")
                + '<div><h2>Die Privatresidenz</h2><p>Die Privatresidenz des Kronkanzlers sind die Schlösser Brühl.</p>'
                f'<div class="rg-knoepfe"><a class="btn zweit" href="{basis}das-amt/#amtssitz">{ic("landmark")}Amtssitz und Privatresidenz</a></div></div></section>')
    symb = ["file-text", "users", "shield-check", "wallet"]
    auf = (f'<section class="rg-abschnitt"><h2>Aufgaben <a href="{basis}aufgaben/">Mehr erfahren</a></h2><div class="ks-gitter">'
           + "".join(f'<div class="ks-kachel">{ic(symb[i % 4])}{esc(a)}</div>' for i, a in enumerate(b.get("aufgaben", []))) + "</div></section>")
    symbole = (f'<section class="rg-abschnitt"><h2>Siegel, Standarte und Wappen <a href="{basis}das-amt/#standarte">Mehr erfahren</a></h2><div class="ks-symbole">' + "".join(
        f'<figure><img src="/assets/img/{i}-640.webp" alt="{esc(n)}" loading="lazy"><figcaption><b>{esc(n)}</b>{esc(x)}</figcaption></figure>' for i, n, x in (
            ("stilregierung", "Siegel des Kronkanzlers", "Zeigt das Kronkanzleramt in Groß-Berlin."),
            ("i5a9f8040f8005417", "Standarte des Kronkanzlers", "Weht dort, wo der Kronkanzler im Namen des Souveräns zugegen ist."),
            ("i0315259ab08a3c08", "Amtswappen", "Der Doppeladler auf goldenem Schild, überhöht von der Krone des Reiches."))) + "</div></section>")
    fz = con.execute("SELECT * FROM regierung_fahrzeuge WHERE ressort='kanzlei' ORDER BY id").fetchall()
    fz = sorted(fz, key=lambda f: list(KATALOG).index(f["typ"]) if f["typ"] in KATALOG else 99)
    flotte = ('<section class="ks-flotte"><h2>Flugbereitschaft und Fahrdienst</h2><p>Die Flugzeuge und Wagen des Kronkanzlers, jedes in 3D zu sehen.</p><ul>' + "".join(
        f'<li><a href="{PFAD}fahrzeuge/kanzlei/?fz={f["id"]}"><b>{esc(f["name"] or KATALOG[f["typ"]][0])}</b>'
        f'<small>{esc((KATALOG[f["typ"]][0] + " · ") if f["name"] else "")}{esc(f["kennung"])}</small></a></li>' for f in fz if f["typ"] in KATALOG) + "</ul></section>") if fz else ""
    k_links = ([("Lebenslauf", f"{PFAD}reichsregierung/{kanzler_ids[0]}/#lebenslauf")] if kanzler_ids else []) + [
        ("Reden", basis + "meldungen/?art=rede"), ("Pressemitteilungen", basis + "meldungen/?art=pressemitteilung"),
        ("Kabinettsbeschlüsse", PFAD + "aktuelles/?art=kabinett")]
    v_links = ([("Lebenslauf", f"{PFAD}reichsregierung/{vize[0][0]}/#lebenslauf")] if vize else []) + [
        ("Aufgaben der Stellvertretung", basis + "aufgaben/#leitung"), ("Das Generalkonsulat", PFAD + "generalkonsulat/")]
    leitung = ('<div class="rg-leit-paar-raster">'
               + leitung_block(leitung_titel("Kronkanzler", kanzler), "kanzlei", k_links, paar=True)
               + leitung_block(leitung_titel("Vizekronkanzler", [n for _, n in vize]), "vizekanzler", v_links, paar=True) + "</div>")
    alle, _ = ressorts()
    n_beh = len([x for x in alle if x["schl"] != "kanzlei"])
    g = b.get("gebaeude") or {}
    band = ('<div class="kz-band">'
            f'<div><small>Dienstsitz</small><b>{esc(g.get("name", "Kronkanzleramt"))}</b><span>{esc(g.get("ort", "Berlin"))}</span></div>'
            '<div><small>Untersteht</small><b>Dem Souverän</b><span>Der Kronkanzler ist Privatsekretär der Krone</span></div>'
            f'<div><small>Koordiniert</small><b>{n_beh} Reichsbehörden</b><span>Reichsämter und Behörden für Sicherheit und Ordnung</span></div>'
            f'<div><small>Stellvertretung</small><b>Vizekronkanzler</b><span>{esc(", ".join(n for _, n in vize) or "zurzeit unbesetzt")}</span></div></div>')
    zitat = ('<div class="kz-zitat"><img src="' + PFAD + 'logo/kanzler-kurz.png" alt="">'
             '<div><p>Das Kronkanzleramt verbindet die Krone mit der Verwaltung: Was der Souverän entscheidet, setzt das Amt mit den Reichsbehörden um. '
             'Der Vizekronkanzler vertritt den Kronkanzler in allen Amtsgeschäften, wenn dieser verhindert ist.</p>'
             '<small>Aus dem Selbstverständnis des Kronkanzleramts</small></div></div>')
    bereich = [x for x in alle if x["schl"] in ("crownestates", "krs", "kronstatthalterschaft")]
    gb = (f'<section class="rg-abschnitt"><h2>Im Geschäftsbereich des Kronkanzlers</h2><div class="rg-karten">{"".join(_ministerium_karte(x) for x in bereich)}</div></section>'
          if bereich else "")
    ms = _meldungen_von(con, "kanzlei")[:3]
    meld = (f'<section class="rg-abschnitt"><h2>Aktuelles aus dem Kronkanzleramt <a href="{basis}meldungen/">Alle Meldungen</a></h2>'
            + (f'<div class="rg-karten">{"".join(_mkarte(b, m) for m in ms)}</div>' if ms else '<p class="leer">Noch keine Meldungen.</p>') + "</section>")
    bilder = GALERIE(con, "kanzlei") if GALERIE else ""
    return rahmen(request, k, b["name"], "m-start", KANZLEI_CSS + KRONKANZLERAMT_CSS + held + band + leitung + sitz + auf + zitat + residenz + symbole + flotte + gb + meld + bilder,
                  portal=portal_ministerium(b, k), krumen=[])


# ---------------------------------------------------------------- Das Amt des Kronkanzlers (bis 28.11.2026 /informationen/die-reichsbehoerden/der-kanzler/ der Website)

KANZLER_AMT_CSS = """<style>
.ka-intro{display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);gap:clamp(18px,4vw,44px);align-items:start;margin:0 0 30px}
.ka-intro img{width:100%;height:auto}
@media(max-width:700px){.ka-intro{grid-template-columns:1fr}.ka-intro img{max-width:200px}}
.ka-bilder{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:18px;margin:14px 0 10px;align-items:center}
.ka-bilder figure{margin:0}.ka-bilder img{display:block;width:100%;height:auto;border-radius:var(--r)}
.ka-bilder figcaption{font-size:13px;color:var(--grau);margin-top:6px}
.ka-bilder .ka-klein img{max-width:260px;margin:0 auto}
</style>"""


def _web_bild(iid, text, klein=False):
    """Bild aus dem Bildbestand der Website (/assets/img/<id>-1280.webp)."""
    return (f'<figure{" class=ka-klein" if klein else ""}><img src="/assets/img/{iid}-1280.webp" '
            f'srcset="/assets/img/{iid}-640.webp 640w, /assets/img/{iid}-1280.webp 1280w" sizes="(min-width: 900px) 40vw, 100vw" '
            f'alt="{esc(text)}" loading="lazy" decoding="async"><figcaption>{esc(text)}</figcaption></figure>')


def _absaetze(*t):
    return "".join(f"<p>{x}</p>" for x in t)


async def kanzlei_amt(request):
    k = await anmeldung.konto(request)
    alle, _ = ressorts()
    b = next((x for x in alle if x["schl"] == "kanzlei"), None)
    if not b:
        raise web.HTTPNotFound()
    karte = "/karte/?typ=kanzlei"
    bereiche = [
        (f'<a href="{PFAD}ministerien/">Reichsbehörden</a>',
         "Der Kronkanzler steht allen Reichsbehörden als oberster Vorsteher vor, von den Behörden für Sicherheit und Ordnung bis zu den Reichsämtern, "
         "und trägt Sorge dafür, dass sie in Ordnung, Treue und Pflichterfüllung ihren Dienst versehen."),
        (f'<a href="{PFAD}generalkonsulat/">Konsulate</a>',
         "Die Konsulate vertreten das Reich und seine Untertanen in der Fremde. Der Kronkanzler verwaltet sie im Namen des Souveräns, der die Konsule des Reiches ernennt und entlässt."),
        (f'<a href="{PFAD}kronstatthalterschaft/">Reichsvertretung</a>',
         "Vizekönige, Generalgouverneure, Gouverneure, Magistrate und Bürgermeister vertreten den Souverän in den Teilstaaten ohne eigenen Regenten. "
         "Der Kronkanzler leitet ihre Arbeit an und hält die Verbindung zwischen ihnen und dem Souverän."),
        ("Kronbesitz und Schatzkammer", "Der Kronkanzler verwaltet den kaiserlichen Kronbesitz sowie die Schatzkammer seiner Majestät."),
    ]
    tab = ('<div class="rgo-tab-rahmen"><table class="rgo-tab"><thead><tr><th>Bereich</th><th>Aufgabe</th></tr></thead><tbody>'
           + "".join(f'<tr><th scope="row">{n}</th><td>{esc(t)}</td></tr>' for n, t in bereiche) + "</tbody></table></div>")
    inhalt = (ORG_CSS + RANG_CSS + KANZLER_AMT_CSS
              + kopf("Das Amt des Kronkanzlers", "Der Kronkanzler ist Privatsekretär des Souveräns und Vorsteher der Reichsbehörden, Konsulate und Reichsvertreter.", "Kronkanzleramt")
              + '<div class="ka-intro"><img src="/assets/img/stilregierung-640.webp" alt="Siegel des Kronkanzlers" loading="lazy"><div class="rg-text">'
              + _absaetze(
                  "Der Kronkanzler oder die Kronkanzlerin ist Privatsekretär des Souveräns und steht als oberster Vorsteher der gesamten Verwaltung des Reiches vor: "
                  "den Reichsbehörden, den Konsulaten und den Reichsvertretern.",
                  "Der Souverän ernennt mit Beginn seiner Amtszeit einen Privatsekretär und Kronkanzler für die Reichsbehörden.",
                  "Als Privatsekretär des Souveräns ist der Kronkanzler das Bindeglied zwischen der Krone und den Reichsbehörden: Er überbringt den Willen des Souveräns "
                  "an die Ämter, wacht über dessen getreue Ausführung und trägt die Anliegen der Behörden ehrerbietig vor den Thron.")
              + "</div></div>"
              + f'<section class="rg-abschnitt" id="geschaeftsbereich"><h2>Der Geschäftsbereich des Kronkanzlers</h2>{tab}'
              '<p class="rg-hinweis-kasten">Innerhalb der Teilstaaten achtet der Kronkanzler die Hoheit der Landesherren und wirkt dort vor allem, '
              'wo Belange des gesamten Reiches berührt sind.</p></section>'
              + '<section class="rg-abschnitt rg-text" id="stellung"><h2>Stellung und Anrede</h2>'
              + _absaetze(
                  'In der <a href="/informationen/etiketten-guide/">Rangordnung des Reiches</a> steht der Kronkanzler unmittelbar nach dem Präsidenten des Reichstages.',
                  "Die Anrede lautet „Herr Kronkanzler“ beziehungsweise „Frau Kronkanzlerin“, im Briefkopf „Sehr geehrter Herr Kronkanzler“ beziehungsweise "
                  "„Sehr geehrte Frau Kronkanzlerin“.",
                  "Weil der Kronkanzler den kaiserlichen Kronbesitz und die Schatzkammer seiner Majestät verwaltet, verlangt das Amt in besonderem Maße "
                  "Verschwiegenheit, Umsicht und unbedingte Loyalität.")
              + "</section>"
              + '<section class="rg-abschnitt" id="amtssitz"><h2>Amtssitz und Privatresidenz</h2><div class="rg-text">'
              + _absaetze(f'Der Amtssitz des Kronkanzlers ist das Kronkanzleramt in der Reichshauptstadt Groß-Berlin (<a href="{karte}">auf der Reichskarte zeigen</a>).',
                          "Die Privatresidenz des Kronkanzlers sind die Schlösser Brühl.")
              + '</div><div class="ka-bilder">' + _web_bild("ikanzleramtamtssitz", "Kronkanzleramt in Groß-Berlin")
              + _web_bild("ibruehlaugustusb01", "Schlösser Brühl") + "</div></section>"
              + '<section class="rg-abschnitt" id="standarte"><h2>Standarte und Amtswappen</h2><div class="ka-bilder">'
              + _web_bild("i5a9f8040f8005417", "Standarte des Kronkanzlers") + _web_bild("i0315259ab08a3c08", "Amtswappen des Kronkanzlers", klein=True)
              + '</div><div class="rg-text">'
              + _absaetze("Die Standarte des Kronkanzlers zeigt den schwarzen Doppeladler mit roter Bewehrung auf goldenem Grund, eingefasst von einem Rand in den Farben "
                          "Schwarz, Rot und Gold.",
                          "Sie weht dort, wo der Kronkanzler in Ausübung seines Amtes im Namen des Souveräns zugegen ist.",
                          "Daneben führt das Kronkanzleramt sein Amtswappen: den schwarzen Doppeladler mit Heiligenscheinen auf goldenem Schild, überhöht von der Krone des Reiches.")
              + "</div></section>"
              + '<section class="rg-abschnitt" id="amtslogo"><h2>Amtslogo</h2><div class="ka-bilder">' + _web_bild("i42648ed6ea92d607", "Amtslogo des Kronkanzlers")
              + '<div class="rg-text">'
              + _absaetze("Im Schriftverkehr und in amtlichen Bekanntmachungen führt der Kronkanzler sein Amtslogo: den Doppeladler der Reichsflagge, daneben einen Balken "
                          "in den Farben des Reiches, Schwarz und Gold, und die Bezeichnung des Amtes.",
                          "Es kennzeichnet alle Schreiben, die im Namen des Kronkanzlers an die Reichsbehörden, die Konsulate und die Reichsvertreter ergehen.")
              + "</div></div></section>")
    return rahmen(request, k, "Das Amt", "m-amt", inhalt, portal=portal_ministerium(b, k))


async def krs_amt(request):
    """Das Amt des KRS (bis 29.11.2026 /informationen/reichssicherheitsamt/ der Website)."""
    k = await anmeldung.konto(request)
    alle, _ = ressorts()
    b = next((x for x in alle if x["schl"] == "krs"), None)
    if not b:
        raise web.HTTPNotFound()
    namen = await namen_mit_rollen(request, LEITUNG_ROLLEN.get("krs", []))
    portraet = bild_url("krs")
    inhalt = (KANZLER_AMT_CSS
              + kopf("Das Kaiserliche Reichssicherheitsamt", "Der reichsweite und übergeordnete Nachrichtendienst des Imperium Germanicum.")
              + '<div class="ka-intro"><img src="/assets/img/stilkrs-640.webp" alt="Logo des KRS" loading="lazy"><div class="rg-text">'
              + _absaetze("Das kaiserliche Reichssicherheitsamt kurz KRS ist der reichsweite und übergeordnete Nachrichtendienst des Imperium Germanicum.",
                          "Das KRS ist für den Erhalt der inneren und äußeren Sicherheit verantwortlich und sorgt dafür, dass Probleme direkt an der Wurzel "
                          "angepackt werden oder erst gar nicht entstehen.",
                          "Um seine Fähigkeiten ordentlich auszuführen sind dem KRS durch den Senat weitreichende Kompetenzen zugesprochen worden, welche in erster "
                          "Linie der Informationsbeschaffung und Auswertung dienen.")
              + "</div></div>"
              + '<section class="rg-abschnitt" id="leitung"><h2>Der Generaldirektor</h2><div class="ka-intro">'
              + (f'<img src="{portraet}" alt="Porträt des Generaldirektors">' if portraet else SILHOUETTE) + '<div class="rg-text">'
              + _absaetze(f'<b>{esc(", ".join(namen) or "Zurzeit unbesetzt")}</b>',
                          "Generaldirektor des kaiserlichen Reichssicherheitsamts und Vorsitzender des Rates der Geheimdienst-Chefs.",
                          'Als Stabschef der kaiserlichen Nachrichtendienste gehört er dem Gremium der <a href="/stabschefs/">gemeinsamen Stabschefs</a> an.')
              + "</div></div></section>"
              + '<section class="rg-abschnitt" id="sitz"><h2>Sitz der Institution</h2><div class="rg-text">'
              + _absaetze("Das Kaiserliche Reichssicherheitsamt hat seinen Sitz in der Reichshauptstadt Groß-Berlin im Gebäude des Hauptquartiers des KRS, "
                          'von dort aus werden die Missionen und Operationen des KRS koordiniert (<a href="/karte/?typ=krs">auf der Reichskarte zeigen</a>).')
              + '</div><div class="ka-bilder">' + _web_bild("id95204a0ee5b49e1", "Hauptquartier des KRS") + "</div></section>")
    return rahmen(request, k, "Das Amt", "m-amt", inhalt, portal=portal_ministerium(b, k))


# Reichsbehörden mit eigener Unterseite „Die Reichsämter“ (/regierung/<schl>/reichsaemter/) für ihre nachgeordneten Reichsämter.
# Seit 16.12.2026 für das Verkehrswesen: je Reichsamt ein Leitender Regierungsdirektor (Titel in _build/reichsbehoerden.py, Feld leitung).
REICHSAEMTER_SEITE = {"verkehr"}
REICHSAEMTER_CSS = """<style>
.va-raster{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin:0 0 34px}
.va-amt{display:flex;flex-direction:column;gap:12px;border:1px solid var(--linie);border-radius:calc(var(--r) + 2px);background:#fff;padding:22px 24px}
.va-amt>a.va-logo{display:block;align-self:flex-start;max-width:100%}.va-amt>a.va-logo img{display:block;height:58px;width:auto;max-width:100%;object-fit:contain}
.va-leitung{border-top:1px solid var(--linie);border-bottom:1px solid var(--linie);padding:10px 0;display:grid;gap:3px}
.va-leitung small{font-size:12px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--grau)}
.va-leitung b{font-size:16px;line-height:1.35;color:var(--ink)}.va-leitung span{font-size:14px;color:#50555d}
.va-amt>p{margin:0;font-size:15px;line-height:1.55;color:#3d4148}
.va-amt ul{margin:0;padding-left:20px;font-size:14.5px;line-height:1.55}.va-amt ul li{margin:0 0 4px}
.va-amt .rg-knoepfe{margin-top:auto;padding-top:4px}
.va-pool{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:14px}
.va-pool>a{display:flex;flex-direction:column;gap:10px;border:1px solid var(--linie);border-radius:var(--r);background:#fff;padding:16px 18px;color:var(--ink);
 text-decoration:none;transition:border-color .15s,box-shadow .2s,transform .2s}
.va-pool>a:hover,.va-pool>a:focus-visible{border-color:#c6ccd6;box-shadow:0 14px 30px -18px rgba(16,24,40,.45);transform:translateY(-2px)}
.va-pool img{display:block;height:44px;width:auto;max-width:100%;object-fit:contain;object-position:left}
.va-pool small{font-size:13.5px;line-height:1.4;color:#50555d}
@media(max-width:860px){.va-raster{grid-template-columns:1fr}}
@media(max-width:560px){.va-amt{padding:18px}.va-amt>a.va-logo img{height:46px}}
</style>"""


def _nachgeordnete(b):
    """Die nachgeordneten Stellen einer Behörde in der Reihenfolge ihrer Liste „nachgeordnet“ (Namen müssen exakt passen)."""
    alle, _ = ressorts()
    nach_name = {x["name"]: x for x in alle}
    return [nach_name[n] for n in b.get("nachgeordnet") or [] if n in nach_name]


def _amt_logo(a):
    lg = logo_von(a["schl"])
    return f'<img src="{PFAD}logo/{lg}-kopf.png" alt="{esc(a["name"])}">' if lg else f'<b>{esc(a["name"])}</b>'


def _reichsaemter_kurz(b):
    """Abschnitt „Die Reichsämter“ auf der Startseite der übergeordneten Behörde."""
    aemter = _nachgeordnete(b)
    if not aemter:
        return ""
    karten = "".join(f'<a href="{ministerium_url(a)}">{_amt_logo(a)}<small>Leitung: {esc(a.get("leitung", ""))}</small></a>' for a in aemter)
    return (REICHSAEMTER_CSS + f'<section class="rg-abschnitt"><h2>Die Reichsämter <a href="{PFAD}{b["schl"]}/reichsaemter/">Alle Reichsämter</a></h2>'
            f'<div class="va-pool">{karten}</div></section>')


async def reichsaemter(request):
    k = await anmeldung.konto(request)
    b, _ = _ministerium(request)
    aemter = _nachgeordnete(b)
    if b["schl"] not in REICHSAEMTER_SEITE or not aemter:
        raise web.HTTPNotFound(text="Diese Behörde hat keine Seite für Reichsämter.")
    karten = []
    for a in aemter:
        rollen = LEITUNG_ROLLEN.get(a["schl"])
        namen = await namen_mit_rollen(request, rollen) if rollen else []
        basis = ministerium_url(a)
        auf = "".join(f"<li>{esc(x)}</li>" for x in a.get("aufgaben", []))
        karten.append(
            f'<article class="va-amt" id="{esc(a["schl"])}"><a class="va-logo" href="{basis}">{_amt_logo(a)}</a>'
            f'<div class="va-leitung"><small>Leitung</small><b>{esc(a.get("leitung", ""))}</b>'
            f'<span>{esc(", ".join(namen)) if namen else "Zurzeit unbesetzt"}</span></div>'
            f'<p>{esc(a.get("lead", ""))}</p>' + (f"<ul>{auf}</ul>" if auf else "")
            + f'<div class="rg-knoepfe"><a class="btn" href="{basis}">{ic("arrow-right")}Zum Reichsamt</a>'
            f'<a class="btn zweit" href="{basis}meldungen/">{ic("newspaper")}Meldungen</a></div></article>')
    zahl = {2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs"}.get(len(aemter), str(len(aemter)))
    lead = (f"Der {esc(b['name'])} sind {zahl} Reichsämter nachgeordnet. Jedes wird von einem Leitenden Regierungsdirektor geleitet, "
            f"der dem {esc(ohne_artikel(b.get('leitung') or 'Leitung der Behörde'))} untersteht.")
    inhalt = (REICHSAEMTER_CSS + kopf("Die Reichsämter", lead, b.get("kurz") or b["name"])
              + f'<div class="va-raster">{"".join(karten)}</div>')
    return rahmen(request, k, "Die Reichsämter", "m-reichsaemter", inhalt, portal=portal_ministerium(b, k))


async def ministerium_aufgaben(request):
    k = await anmeldung.konto(request)
    b, gruppen = _ministerium(request)
    rollen = LEITUNG_ROLLEN.get(b["schl"])
    namen = await namen_mit_rollen(request, rollen) if rollen else []
    daten = [("Gliederung", gruppen.get(b["gruppe"], "")), ("Leitung", b.get("leitung", "–"))]
    if b.get("untersteht"):
        daten.append(("Untersteht", b["untersteht"]))
    if rollen:
        daten.append(("Amtsinhaber", ", ".join(namen) or "unbesetzt"))
    if b["schl"] == "kanzlei":
        daten.append(("Stellvertretung", "Vizekronkanzler " + (", ".join(n for _, n in await vizekanzler(request)) or "– zurzeit unbesetzt")))
    if b.get("gebaeude"):
        g = b["gebaeude"]
        daten.append(("Dienstsitz", g.get("name", "") + (", " + g["ort"] if g.get("ort") else ", Berlin")))
    elif b.get("bestand"):     # Gebäude einer anderen Behörde: deren Ort übernehmen (sonst Berlin)
        g = next((x["gebaeude"] for x in ressorts()[0] if (x.get("gebaeude") or {}).get("name") == b["bestand"]), {})
        daten.append(("Dienstsitz", b["bestand"] + ", " + (g.get("ort") or "Berlin")))
    if b.get("nachgeordnet"):
        daten.append(("Nachgeordnet", ", ".join(b["nachgeordnet"])))
    if b.get("zusammen"):
        daten.append(("Zusammenarbeit", ", ".join(b["zusammen"])))
    dl = '<dl class="rg-daten" id="leitung">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(w)}</dd>" for a, w in daten) + "</dl>"
    aufgaben = ("<h2>Aufgaben</h2><ul class='rg-text'>" + "".join(f"<li>{esc(a)}</li>" for a in b.get("aufgaben", [])) + "</ul>") if b.get("aufgaben") else ""
    rb = _RB["mod"]
    vertretung = b["gruppe"] == "vertretung"
    if vertretung and getattr(rb, "REICHSVERTRETUNG", None):
        aufgaben = ('<h2 id="reichsvertretung">Die Reichsvertretung</h2><div class="rg-text">'
                    + "".join(f"<p>{esc(t)}</p>" for t in rb.REICHSVERTRETUNG) + "</div>" + aufgaben)
    if b.get("aemter"):
        aufgaben += (RANG_CSS if vertretung else "") + (ORG_CSS + '<h2 id="aemter">Die Ämter</h2><div class="rgo-tab-rahmen"><table class="rgo-tab"><thead><tr><th>Amt</th><th>Zuständigkeit</th><th>Anrede</th></tr></thead><tbody>'
                     + "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(z)}</td><td>{esc(r)}</td></tr>' for a, z, r in b["aemter"]) + "</tbody></table></div>")
        if vertretung and getattr(rb, "REICHSVERTRETUNG_RANG", ""):
            aufgaben += f'<p class="rg-hinweis-kasten">{esc(rb.REICHSVERTRETUNG_RANG)} <a href="/informationen/etiketten-guide/">Zur Rangordnung</a></p>'
    web_link = f'<p><a class="btn zweit" href="/{b["seite"].lstrip("/")}">{ic("external-link")}Auch auf imperiumgermanicum.de</a></p>' if b.get("seite") else ""
    return rahmen(request, k, "Aufgaben", "m-aufgaben", kopf("Aufgaben und Organisation", esc(b.get("lead", "")), b.get("kurz") or b["name"]) + dl + aufgaben + web_link,
                  portal=portal_ministerium(b, k))


async def ministerium_meldungen(request):
    k = await anmeldung.konto(request)
    b, _ = _ministerium(request)
    ms = _meldungen_von(request.app["db"], b["schl"])
    art = request.query.get("art", "")
    if art in MELDUNGSARTEN:
        ms = [m for m in ms if m["art"] == art]
    filt = ('<div class="rg-schnell">' + f'<a href="?" class="{"" if art else "aktiv"}">Alle</a>'
            + "".join(f'<a href="?art={a}" class="{"aktiv" if a == art else ""}">{t}</a>' for a, t in MELDUNGSARTEN.items()) + "</div>")
    inhalt = filt + (f'<div class="rg-karten">{"".join(_mkarte(b, m) for m in ms)}</div>' if ms else '<p class="leer">Keine Meldungen.</p>')
    return rahmen(request, k, "Meldungen", "m-meldungen", kopf("Meldungen", "", b.get("kurz") or b["name"]) + inhalt, portal=portal_ministerium(b, k))


async def ministerium_meldung(request):
    k = await anmeldung.konto(request)
    b, _ = _ministerium(request)
    m = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=?", (request.match_info["id"], b["schl"])).fetchone()
    if not m or (m["status"] != "veroeffentlicht" and not darf_schreiben(k, b["schl"])):
        raise web.HTTPNotFound(text="Meldung nicht gefunden.")
    bearb = f'{PFAD}{b["schl"]}/redaktion/{m["id"]}/' if darf_schreiben(k, b["schl"]) else ""
    return rahmen(request, k, m["titel"], "m-meldungen", _meldung_html(m, k, bearb), portal=portal_ministerium(b, k),
                  krumen=[("Meldungen", f'{PFAD}{b["schl"]}/meldungen/'), (m["titel"], None)])


# ---------------------------------------------------------------- Redaktion (Reichsregierung: /intern/, Ministerium: /<schl>/redaktion/)

def _redaktion_liste(ms, basis, arten=MELDUNGSARTEN):
    if not ms:
        return '<p class="leer">Noch keine Meldungen.</p>'
    return ('<table class="rg-tab"><thead><tr><th>Titel</th><th>Art</th><th>Stand</th><th>Datum</th></tr></thead><tbody>' + "".join(
        f'<tr><td><a href="{basis}{m["id"]}/">{esc(m["titel"])}</a></td><td>{esc(arten.get(m["art"], ""))}</td>'
        f'<td>{"<span class=\'status s-ok\'>Veröffentlicht</span>" if m["status"] == "veroeffentlicht" else "<span class=\'status s-neutral\'>Entwurf</span>"}</td>'
        f'<td>{datum(m["veroeffentlicht"] or m["erstellt"])}</td></tr>' for m in ms) + "</tbody></table>")


def _redaktion_form(request, m, aktion, loeschen, arten=MELDUNGSARTEN):
    w = lambda f, d="": (m[f] if m else d)
    form = (f'<form class="rg-form" method="post" action="{aktion}">{csrf_feld(request)}'
            f'<label>Titel<input name="titel" maxlength="160" required value="{esc(w("titel"))}"></label>'
            f'<label>Art<select name="art">{opt(arten.items(), w("art", "pressemitteilung"))}</select></label>'
            f'<label>Kurztext (Teaser)<input name="kurz" maxlength="300" value="{esc(w("kurz"))}"></label>'
            f'<label>Text (Absätze mit Leerzeile trennen)<textarea name="text" style="min-height:300px" maxlength="20000">{esc(w("text"))}</textarea></label>'
            '<div class="rg-knoepfe"><button class="btn" name="aktion" value="veroeffentlichen" type="submit">Veröffentlichen</button>'
            '<button class="btn zweit" name="aktion" value="entwurf" type="submit">Als Entwurf speichern</button></div></form>')
    if m:
        form += (f'<form method="post" action="{loeschen}" onsubmit="return confirm(\'Meldung löschen?\')">{csrf_feld(request)}'
                 f'<button class="btn gefahr" type="submit">{ic("trash-2")}Löschen</button></form>')
    return form


def _speichern(con, k, form, m, ressort, arten=MELDUNGSARTEN):
    titel = (form.get("titel") or "").strip()[:160]
    if not titel:
        return None
    art = form.get("art") if form.get("art") in arten else "pressemitteilung"
    werte = (titel, art, (form.get("kurz") or "").strip()[:300], (form.get("text") or "").strip()[:20000])
    jetzt = int(time.time())
    if m:
        con.execute("UPDATE regierung_meldungen SET titel=?, art=?, kurz=?, text=? WHERE id=?", werte + (m["id"],))
        mid = m["id"]
    else:
        mid = con.execute("INSERT INTO regierung_meldungen (titel, art, kurz, text, autor_id, autor_name, erstellt, ressort) VALUES (?,?,?,?,?,?,?,?)",
                          werte + (k["id"], k["name"], jetzt, ressort)).lastrowid
    if form.get("aktion") == "veroeffentlichen":
        con.execute("UPDATE regierung_meldungen SET status='veroeffentlicht', veroeffentlicht=COALESCE(veroeffentlicht, ?) WHERE id=?", (jetzt, mid))
    else:
        con.execute("UPDATE regierung_meldungen SET status='entwurf', veroeffentlicht=NULL WHERE id=?", (mid,))
    con.commit()
    return mid


async def intern(request):
    k = await konto_oder_login(request)
    if not ist_redaktion(k):
        raise web.HTTPForbidden(text="Nur für die Redaktion der Reichsregierung (Kaiser, Kronkanzler).")
    ms = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE ressort='' ORDER BY COALESCE(veroeffentlicht, erstellt) DESC").fetchall()
    return rahmen(request, k, "Redaktion", "r-intern", kopf("Redaktion", "Pressemitteilungen, Kabinettsbeschlüsse und Reden der Reichsregierung. "
                                                            "Meldungen eines Ministeriums schreibt dessen Leitung auf der Seite des Ministeriums.", "Intern")
                  + f'<p><a class="btn" href="{PFAD}intern/neu/">{ic("file-plus")}Neue Meldung</a></p>' + _redaktion_liste(ms, PFAD + "intern/"))


async def intern_meldung(request):
    k = await konto_oder_login(request)
    if not ist_redaktion(k):
        raise web.HTTPForbidden(text="Nur für die Redaktion der Reichsregierung.")
    i = request.match_info.get("id")
    m = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=''", (i,)).fetchone() if i else None
    if i and not m:
        raise web.HTTPNotFound()
    titel = m["titel"] if m else "Neue Meldung"
    form = _redaktion_form(request, m, f'{PFAD}intern/{i + "/" if i else "neu/"}', f'{PFAD}intern/{i}/loeschen')
    return rahmen(request, k, titel, "r-intern", kopf(titel, "", "Redaktion") + form, krumen=[("Redaktion", PFAD + "intern/"), (titel, None)])


async def intern_speichern(request):
    k, form = await post_pruefen(request, ist_redaktion)
    con = request.app["db"]
    i = request.match_info.get("id")
    m = con.execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=''", (i,)).fetchone() if i else None
    mid = _speichern(con, k, form, m, "")
    if mid is None:
        weiter(request.path, f="Titel fehlt.")
    weiter(f"{PFAD}intern/{mid}/", "Gespeichert.")


async def intern_loeschen(request):
    k, _ = await post_pruefen(request, ist_redaktion)
    con = request.app["db"]
    con.execute("DELETE FROM regierung_meldungen WHERE id=? AND ressort=''", (request.match_info["id"],))
    con.commit()
    weiter(f"{PFAD}intern/", "Gelöscht.")


async def m_redaktion(request):
    k = await konto_oder_login(request)
    b, _ = _ministerium(request)
    if not darf_schreiben(k, b["schl"]):
        raise web.HTTPForbidden(text="Nur für die Leitung dieses Ministeriums.")
    basis = f'{PFAD}{b["schl"]}/redaktion/'
    return rahmen(request, k, "Redaktion", "m-redaktion", kopf("Redaktion", "Meldungen dieses Ministeriums. Veröffentlichte Meldungen erscheinen auch unter Aktuelles der Reichsregierung.",
                                                                b.get("kurz") or b["name"])
                  + f'<p><a class="btn" href="{basis}neu/">{ic("file-plus")}Neue Meldung</a></p>' + _redaktion_liste(_meldungen_von(request.app["db"], b["schl"], True), basis),
                  portal=portal_ministerium(b, k))


async def m_redaktion_meldung(request):
    k = await konto_oder_login(request)
    b, _ = _ministerium(request)
    if not darf_schreiben(k, b["schl"]):
        raise web.HTTPForbidden(text="Nur für die Leitung dieses Ministeriums.")
    i = request.match_info.get("id")
    m = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=?", (i, b["schl"])).fetchone() if i else None
    if i and not m:
        raise web.HTTPNotFound()
    basis = f'{PFAD}{b["schl"]}/redaktion/'
    titel = m["titel"] if m else "Neue Meldung"
    return rahmen(request, k, titel, "m-redaktion", kopf(titel, "", "Redaktion") + _redaktion_form(request, m, f'{basis}{i + "/" if i else "neu/"}', f'{basis}{i}/loeschen'),
                  portal=portal_ministerium(b, k), krumen=[("Redaktion", basis), (titel, None)])


async def m_redaktion_speichern(request):
    b, _ = _ministerium(request)
    k, form = await post_pruefen(request, lambda k: darf_schreiben(k, b["schl"]))
    con = request.app["db"]
    i = request.match_info.get("id")
    m = con.execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=?", (i, b["schl"])).fetchone() if i else None
    if i and not m:
        raise web.HTTPNotFound()
    mid = _speichern(con, k, form, m, b["schl"])
    if mid is None:
        weiter(request.path, f="Titel fehlt.")
    weiter(f'{PFAD}{b["schl"]}/redaktion/{mid}/', "Gespeichert.")


async def m_redaktion_loeschen(request):
    b, _ = _ministerium(request)
    k, _ = await post_pruefen(request, lambda k: darf_schreiben(k, b["schl"]))
    con = request.app["db"]
    con.execute("DELETE FROM regierung_meldungen WHERE id=? AND ressort=?", (request.match_info["id"], b["schl"]))
    con.commit()
    weiter(f'{PFAD}{b["schl"]}/redaktion/', "Gelöscht.")


async def alt_ressorts(request):
    umleiten(PFAD + "ministerien/")


async def alt_ressort(request):
    umleiten(f'{PFAD}{request.match_info["schl"]}/')


# ---------------------------------------------------------------- Regierungsfahrzeuge (Flugbereitschaft, Fahrbereitschaft) in 3D

DREI_D = os.path.join(config.HIER, "statisch", "three")
DREI_D_DATEIEN = {"three.module.min.js", "OrbitControls.js", "RoomEnvironment.js", "fahrzeug.js", "LICENSE-three.txt"}
# Typ → (Bezeichnung, Gruppe, Einsatz, Beschreibung, Datenblatt, Kennungsvorsilbe). Angelehnt an Flugbereitschaft der Luftwaffe und Fahrbereitschaft der Bundesregierung.
KATALOG = {
    "a350": ("Airbus A350-900 ACJ", "Flugbereitschaft", "Langstrecke · Staatsbesuche",
             "Das Flaggschiff der Flugbereitschaft für Staatsbesuche und Langstreckenreisen: Besprechungsraum, Ruhebereich, gesicherte Kommunikation und Platz für Delegation und Presse.",
             [("Länge", "66,8 m"), ("Spannweite", "64,75 m"), ("Reichweite", "ca. 15.000 km"), ("Triebwerke", "2 × Rolls-Royce Trent XWB"), ("Kabine", "VIP-Ausstattung, rund 140 Plätze")], "10+0"),
    "a330": ("Airbus A330-200 (VIP)", "Flugbereitschaft", "Langstrecke · große Delegationen",
             "Bewährter Großraumjet für lange Reisen mit großer Delegation.",
             [("Länge", "58,8 m"), ("Spannweite", "60,3 m"), ("Reichweite", "ca. 13.400 km"), ("Triebwerke", "2 Mantelstromtriebwerke"), ("Kabine", "VIP-Ausstattung")], "11+0"),
    "a321": ("Airbus A321LR", "Flugbereitschaft", "Mittelstrecke",
             "Schmalrumpfjet mit großer Reichweite für Reisen innerhalb Europas und zu benachbarten Kontinenten.",
             [("Länge", "44,5 m"), ("Spannweite", "35,8 m"), ("Reichweite", "ca. 7.400 km"), ("Triebwerke", "2 Mantelstromtriebwerke"), ("Kabine", "VIP- und Delegationsbereich")], "15+0"),
    "a319": ("Airbus A319CJ", "Flugbereitschaft", "Kurz- und Mittelstrecke",
             "Kompakter Regierungsjet für kleinere Delegationen auf kurzen und mittleren Strecken.",
             [("Länge", "33,8 m"), ("Spannweite", "35,8 m"), ("Reichweite", "ca. 11.000 km"), ("Triebwerke", "2 × CFM56"), ("Kabine", "VIP-Ausstattung")], "16+0"),
    "global": ("Bombardier Global 7500", "Flugbereitschaft", "Langstrecke · kleine Delegationen",
               "Großraum-Geschäftsreiseflugzeug mit sehr großer Reichweite für Leitungsreisen mit kleiner Begleitung.",
               [("Länge", "33,8 m"), ("Spannweite", "31,7 m"), ("Reichweite", "ca. 14.000 km"), ("Triebwerke", "2 Mantelstromtriebwerke (Heck)"), ("Kabine", "rund 14 Plätze, vier Bereiche")], "14+0"),
    "h225": ("Eurocopter AS532 Cougar", "Flugbereitschaft", "Hubschrauber · Pendelflüge",
             "Zweimotoriger Transporthubschrauber der Super-Puma-Familie, wie ihn die Flugbereitschaft für Pendelflüge zwischen den Dienstsitzen nutzt.",
             [("Länge", "18,7 m (mit Rotor)"), ("Rotordurchmesser", "15,6 m"), ("Reichweite", "ca. 800 km"), ("Triebwerke", "2 Wellenturbinen"), ("Kabine", "VIP-Ausstattung, bis 12 Plätze")], "82+"),
    "sklasse": ("Mercedes-Benz S 680 Guard", "Fahrbereitschaft", "Geschützte Limousine",
                "Gepanzerte Staatslimousine der höchsten zivilen Schutzklasse für die Leitung, mit Standarten auf den Kotflügeln.",
                [("Länge", "5,47 m"), ("Schutzklasse", "VR10"), ("Antrieb", "V12, Allrad"), ("Gewicht", "ca. 4,2 t"), ("Sitze", "4")], "IG-R 1"),
    "a8": ("Audi A8 L Security", "Fahrbereitschaft", "Geschützte Limousine",
           "Gepanzerte Langversion für Leitung und Staatsgäste.",
           [("Länge", "5,45 m"), ("Schutzklasse", "VR10"), ("Antrieb", "V8, Allrad"), ("Gewicht", "ca. 4 t"), ("Sitze", "4")], "IG-R 2"),
    "bmw7": ("BMW 7er Protection", "Fahrbereitschaft", "Geschützte Limousine",
             "Sonderschutz-Limousine für Leitung und Staatssekretäre.",
             [("Länge", "5,39 m"), ("Schutzklasse", "VR9"), ("Antrieb", "V8, Allrad"), ("Gewicht", "ca. 3,5 t"), ("Sitze", "4")], "IG-R 3"),
    "vklasse": ("Mercedes-Benz V-Klasse", "Fahrbereitschaft", "Delegation · Begleitung",
                "Großraumlimousine für Delegationen, Gäste und Begleitpersonal.",
                [("Länge", "5,14 m"), ("Sitze", "7–8"), ("Antrieb", "Diesel, Automatik"), ("Einsatz", "Delegationsfahrten")], "IG-R 5"),
    "sprinter": ("Mercedes-Benz Sprinter", "Fahrbereitschaft", "Begleitfahrzeug · Technik",
                 "Begleit- und Technikfahrzeug für Kolonnen, Gepäck und Funktechnik.",
                 [("Länge", "5,93 m"), ("Höhe", "2,6 m"), ("Sitze", "bis 9"), ("Einsatz", "Kolonne, Technik, Gepäck")], "IG-R 7"),
}
# 3D-Modelle (Sketchfab, CC BY 4.0, verändert: Lackierung ersetzt/ergänzt) – Titel, Urheber, Modell-ID
MODELL_QUELLEN = {
    "a350": ("airbus a350", "1883", "1232147f25c942beb2a36997596b9dc3"), "a330": ("airbus a330", "1883", "9f40c75533df4faf9de1854fb36add80"),
    "a321": ("Generic Airbus A321", "barengdoc13", "59065f1ccd78433ebe24b5005eface73"), "a319": ("A319 plane", "gregoirebonnin", "8cc47f95310b4932b7cf71ecb4436811"),
    "global": ("Bombardier_Global_7500", "mhmdshwatahmdmhdy9", "08c977705e4b473bb0539b32a86a6c27"),
    "h225": ("AS332 Super Puma \"old\"", "arthur80cristian", "caea6ddba5ed457d960a75cb4ef2e7c9"),
    "sklasse": ("Mersedes-Benz s65 w222", "BlackSnow02", "f42d9d13b0404b5b9a2302a4c590a94d"), "a8": ("Audi A8 Custom 2018", "everhard", "cd094d03f7684809900a929a9c88c8db"),
    "bmw7": ("BMW 7-series (F01)", "BlackSnow02", "0806c39847ae42e5996917f50527dda0"), "vklasse": ("Mercedes Benz V Class", "Car2022", "61583f5c172f4e25a963e52e1e67c11a"),
    "sprinter": ("2019 Mercedes-Benz Sprinter", "tonielpro520", "5788a290ddb5483fbbd5831aeef829a1"),
}
# Persönliche Standarte der Leitung auf den Kotflügel-Fahnen (sonst allgemeine Adler-Fahne)
STANDARTEN = {"kanzlei": "/assets/img/i5a9f8040f8005417-640.webp"}   # Standarte des Kronkanzlers
FLUG_TYPEN = {"a350", "a330", "a321", "a319", "global", "h225"}
# Hausfarbe je Ministerium (Bauch, Leitwerk, Winglets der Flugzeuge)
AKZENTE = {"kanzlei": "#1f2f45", "crownestates": "#3b2a4d", "krs": "#2b2f36", "polizei": "#1d4f91", "zoll": "#2e6b45",
           "katastrophenschutz": "#b85a00", "inquisition": "#6b1f24", "generalkonsulat": "#1f3a6e", "schatzamt": "#7a5a12", "heroldsamt": "#5a2a2a"}
# Behördenlackierung der Straßenfahrzeuge (sonst Schwarz mit Standarten)
SONDER = {"polizei": {"grund": "#eef0f3", "streifen": "#1d4f91", "zweit": "#9cc3f0", "text": "POLIZEI", "licht": "#1e5bff"},
          "zoll": {"grund": "#eef0f3", "streifen": "#2e6b45", "zweit": "#9fd1b1", "text": "ZOLL", "licht": "#1e5bff"},
          "katastrophenschutz": {"grund": "#f4f5f7", "streifen": "#e07000", "zweit": "#1f3a8a", "text": "KATASTROPHENSCHUTZ", "licht": "#1e5bff"}}

FZ_CSS = """<style>
.fz-raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,210px),1fr));gap:14px;margin:0 0 30px}
.fz-kachel{display:flex;flex-direction:column;align-items:flex-start;gap:10px;min-height:132px;border:1px solid var(--linie);border-radius:var(--r);padding:16px 18px;
 background:#fff;color:var(--ink);text-decoration:none;position:relative;transition:transform .2s,box-shadow .2s,border-color .2s}
a.fz-kachel:hover{transform:translateY(-2px);box-shadow:0 14px 30px -18px rgba(16,24,40,.45);border-color:#c6ccd6}
.fz-kachel img{height:46px;width:auto;max-width:calc(100% - 34px);object-fit:contain;object-position:left}
.fz-kachel b{font-size:14.5px;line-height:1.3}.fz-kachel small{color:var(--grau);font-size:12.5px;margin-top:auto}
.fz-kachel.leer{opacity:.45;filter:grayscale(1);background:transparent}
.fz-kachel .fz-zahl{position:absolute;top:12px;right:12px;background:var(--kopf);color:#fff;border-radius:999px;font-size:11.5px;font-weight:700;padding:2px 9px}
.fz-buehne{position:relative;height:min(62vh,560px);min-height:340px;border-radius:calc(var(--r) + 6px);overflow:hidden;background-color:#dfe4ea;
 background:radial-gradient(120% 90% at 50% 12%,#f7f9fb 0%,#dfe5ec 55%,#c3ccd8 100%);border:1px solid var(--glas-rand,var(--linie))}
.fz-buehne canvas{display:block;width:100%!important;height:100%!important;touch-action:none;cursor:grab}
.fz-buehne:not(.fertig)::after{content:"Modell wird gebaut …";position:absolute;inset:0;display:grid;place-items:center;color:var(--grau);font-size:14px}
.fz-leiste{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 0}
.fz-leiste button{all:unset;cursor:pointer;padding:7px 14px;border-radius:999px;font-size:13.5px;background:rgba(22,23,26,.05);color:#3a3e45}
.fz-leiste button:hover{background:rgba(22,23,26,.1)}.fz-leiste button[aria-pressed=true]{background:var(--kopf);color:#fff}
.fz-wahl{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.fz-wahl a{border:1px solid var(--linie);border-radius:999px;padding:6px 14px;font-size:13.5px;color:var(--ink);text-decoration:none;background:#fff}
.fz-wahl a.aktiv{background:var(--kopf);border-color:var(--kopf);color:#fff}
.fz-raster2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,340px);gap:28px;margin-top:24px}
@media(max-width:900px){.fz-raster2{grid-template-columns:1fr}.fz-buehne{height:52vh}}
.fz-hinweis{font-size:12px;color:var(--grau);margin-top:8px}
</style>"""


def _fz_einrichten(con):
    con.executescript("""CREATE TABLE IF NOT EXISTS regierung_fahrzeuge (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ressort TEXT NOT NULL, typ TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', kennung TEXT NOT NULL DEFAULT '',
        erstellt INTEGER NOT NULL, autor_id TEXT, autor_name TEXT NOT NULL DEFAULT '');""")
    con.commit()


def _fz_kennung(con, typ):
    vor = KATALOG[typ][5]
    n = con.execute("SELECT COUNT(*) FROM regierung_fahrzeuge WHERE typ=?", (typ,)).fetchone()[0] + 1
    return f"{vor}{n}" if typ in FLUG_TYPEN else f"{vor}{n:02d}"


def _modell_version(typ):
    p = os.path.join(DREI_D, "modelle", typ + ".glb")
    return int(os.path.getmtime(p)) if os.path.isfile(p) else 0


def _modell_nachweis(typ):
    q = MODELL_QUELLEN.get(typ)
    if not q:
        return ""
    titel, urheber, uid = q
    return (f'<p class="fz-hinweis">3D-Modell: „{esc(titel)}“ von {esc(urheber)} (sketchfab.com/3d-models/{esc(uid)}), Lizenz CC BY 4.0 '
            '(creativecommons.org/licenses/by/4.0), verändert: Lackierung und Beschriftung ersetzt.</p>')


async def drei_d(request):
    """three.js, Lader und Modelle aus statisch/three/ (nur .js/.glb/.txt, keine Pfade nach außen)."""
    name = request.match_info["datei"]
    if not re.fullmatch(r"(?:[a-z]+/)?[A-Za-z0-9_.-]+\.(?:js|glb|txt)", name) or ".." in name:
        raise web.HTTPNotFound()
    pfad = os.path.join(DREI_D, name)
    if not os.path.isfile(pfad):
        raise web.HTTPNotFound()
    art = {"glb": "model/gltf-binary", "js": "text/javascript", "txt": "text/plain"}[name.rsplit(".", 1)[1]]
    return web.FileResponse(pfad, headers={"Cache-Control": "no-cache", "Content-Type": art})


def _fz_typ_optionen():
    teile = []
    for gruppe in ("Flugbereitschaft", "Fahrbereitschaft"):
        teile.append(f'<optgroup label="{gruppe}">' + "".join(f'<option value="{t}">{esc(v[0])} – {esc(v[2])}</option>'
                                                              for t, v in KATALOG.items() if v[1] == gruppe) + "</optgroup>")
    return "".join(teile)


async def fahrzeuge(request):
    k = await anmeldung.konto(request)
    con = request.app["db"]
    alle, gruppen = ressorts()
    anzahl = dict(con.execute("SELECT ressort, COUNT(*) FROM regierung_fahrzeuge GROUP BY ressort").fetchall())
    teile = []
    for g, gname in gruppen.items():
        bs = [b for b in alle if b["gruppe"] == g]
        if not bs:
            continue
        kacheln = ""
        for b in bs:
            lg, n = logo_von(b["schl"]), anzahl.get(b["schl"], 0)
            bild = f'<img src="{PFAD}logo/{lg}-kopf.png" alt="">' if lg else f'<img src="{PFAD}logo/regierung-kurz.png" alt="">'
            if n:
                kacheln += (f'<a class="fz-kachel" href="{PFAD}fahrzeuge/{b["schl"]}/">{bild}<b>{esc(b["name"])}</b>'
                            f'<span class="fz-zahl">{n}</span><small>{"1 Fahrzeug" if n == 1 else f"{n} Fahrzeuge"} · in 3D ansehen</small></a>')
            else:
                kacheln += f'<div class="fz-kachel leer">{bild}<b>{esc(b["name"])}</b><small>Kein Fahrzeug festgelegt</small></div>'
        teile.append(f'<h3 class="rg-gruppe">{esc(gname)}</h3><div class="fz-raster">{kacheln}</div>')
    verwaltung = ""
    if ist_redaktion(k):
        liste = con.execute("SELECT * FROM regierung_fahrzeuge ORDER BY ressort, erstellt").fetchall()
        namen = {b["schl"]: b["name"] for b in alle}
        zeilen = "".join(
            f'<tr><td>{esc(namen.get(f["ressort"], f["ressort"]))}</td><td>{esc(KATALOG.get(f["typ"], ("?",))[0])}</td><td>{esc(f["kennung"])}</td><td>{esc(f["name"] or "–")}</td>'
            f'<td><form method="post" action="{PFAD}fahrzeuge/{f["id"]}/entfernen" onsubmit="return confirm(\'Fahrzeug entfernen?\')">{csrf_feld(request)}'
            f'<button class="btn gefahr" type="submit">{ic("trash-2")}Entfernen</button></form></td></tr>' for f in liste)
        verwaltung = (f'<section class="rg-abschnitt" id="festlegen"><h2>Fahrzeuge verwalten (Kronkanzler)</h2>'
                      + f'<p>{modal_knopf("fz-modal", "Fahrzeug festlegen", "file-plus", "btn")}</p>'
                      + '<dialog class="rw-modal" id="fz-modal" data-bei-fehler aria-labelledby="fz-modal-t"><div class="rw-modal-kopf"><h2 id="fz-modal-t">Fahrzeug festlegen</h2>'
                      + f'<button class="knopf-rund" type="button" data-modal-zu aria-label="Schließen">{ic("x")}</button></div><div class="rw-modal-inhalt">'
                      f'<form class="rg-form" method="post" action="{PFAD}fahrzeuge/festlegen">{csrf_feld(request)}'
                      f'<div class="rg-zwei"><label>Ministerium<select name="ressort" required>{opt([(b["schl"], b["name"]) for b in alle], request.query.get("ressort", ""))}</select></label>'
                      f'<label>Fahrzeug<select name="typ" required>{_fz_typ_optionen()}</select></label></div>'
                      '<div class="rg-zwei"><label>Taufname (optional, z. B. für Flugzeuge)<input name="name" maxlength="60" placeholder="z. B. Otto von Bismarck"></label>'
                      '<label>Kennung (leer = automatisch)<input name="kennung" maxlength="20" placeholder="z. B. 10+01 oder IG-R 101"></label></div>'
                      f'<div class="rg-knoepfe"><button class="btn" type="submit">{ic("check")}Festlegen</button>'
                      '<button class="btn zweit" type="button" data-modal-zu>Abbrechen</button></div></form></div></dialog>'
                      + (f'<table class="rg-tab"><thead><tr><th>Ministerium</th><th>Fahrzeug</th><th>Kennung</th><th>Taufname</th><th></th></tr></thead><tbody>{zeilen}</tbody></table>' if liste else "")
                      + "</section>")
    inhalt = (FZ_CSS + kopf("Regierungsfahrzeuge", "Flugbereitschaft und Fahrbereitschaft der Reichsregierung. Wählen Sie ein Ministerium, um seine Fahrzeuge in 3D anzusehen – "
                                                   "angeklickt werden können alle Ministerien, denen der Kronkanzler ein Fahrzeug zugewiesen hat.", "Flug- und Fahrbereitschaft")
              + "".join(teile) + verwaltung)
    return rahmen(request, k, "Regierungsfahrzeuge", "r-fahrzeuge", inhalt)


async def fahrzeug_ansicht(request):
    k = await anmeldung.konto(request)
    con = request.app["db"]
    alle, _ = ressorts()
    b = next((x for x in alle if x["schl"] == request.match_info["schl"]), None)
    fz = con.execute("SELECT * FROM regierung_fahrzeuge WHERE ressort=? ORDER BY erstellt", (b["schl"],)).fetchall() if b else []
    if not b or not fz:
        raise web.HTTPNotFound(text="Für dieses Ministerium ist kein Regierungsfahrzeug festgelegt.")
    wahl = request.query.get("fz", "")   # nicht „f“: das wertet rahmen() als Fehlermeldung aus
    f = next((x for x in fz if str(x["id"]) == wahl), fz[0])
    typ = KATALOG.get(f["typ"], KATALOG["sklasse"])
    wahlleiste = ('<div class="fz-wahl">' + "".join(f'<a href="?fz={x["id"]}" class="{"aktiv" if x["id"] == f["id"] else ""}">{esc(KATALOG.get(x["typ"], ("?",))[0])}'
                                                    f'{" · " + esc(x["kennung"]) if x["kennung"] else ""}</a>' for x in fz) + "</div>") if len(fz) > 1 else ""
    daten = {"typ": f["typ"], "kennung": f["kennung"], "name": f["name"], "behoerde": b["name"], "akzent": AKZENTE.get(b["schl"], "#1f2f45"),
             "sonder": SONDER.get(b["schl"]) if f["typ"] not in FLUG_TYPEN else None, "adler": f"{PFAD}logo/kanzler-kurz.png",
             "basis": f"{PFAD}3d/", "v": _modell_version(f["typ"]), "standarte": STANDARTEN.get(b["schl"], "")}
    v = int(os.path.getmtime(os.path.join(DREI_D, "fahrzeug.js")))
    buehne = (f'<div class="fz-buehne" id="fz-buehne" aria-label="3D-Ansicht: {esc(typ[0])}"></div>'
              '<div class="fz-leiste"><button type="button" data-ansicht="schraeg">Schräg</button><button type="button" data-ansicht="seite">Seite</button>'
              '<button type="button" data-ansicht="vorne">Vorne</button><button type="button" data-ansicht="oben">Oben</button>'
              '<button type="button" id="fz-dreh" aria-pressed="true">Drehen</button></div>'
              '<p class="fz-hinweis">Ziehen zum Drehen, Mausrad oder zwei Finger zum Zoomen. Die Lackierung des Ministeriums wird auf das Modell aufgebracht.</p>'
              + _modell_nachweis(f["typ"]) +
              f'<script type="application/json" id="fz-daten">{json.dumps(daten).replace("</", "<\\/")}</script>'
              f'<script type="importmap">{{"imports":{{"three":"{PFAD}3d/three.module.min.js"}}}}</script>'
              f'<script type="module" src="{PFAD}3d/fahrzeug.js?v={v}"></script>')
    blatt = ([("Ministerium", b["name"]), ("Fahrzeug", typ[0]), ("Bereich", f"{typ[1]} · {typ[2]}")] + ([("Kennung", f["kennung"])] if f["kennung"] else [])
             + ([("Taufname", f["name"])] if f["name"] else []) + list(typ[4]) + [("Festgelegt", f"{datum(f['erstellt'])} durch {f['autor_name']}")])
    dl = '<dl class="rg-daten">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(w)}</dd>" for a, w in blatt) + "</dl>"
    inhalt = (FZ_CSS + kopf(typ[0], esc(typ[3]), b.get("kurz") or b["name"]) + wahlleiste
              + f'<div class="fz-raster2"><div>{buehne}</div><div><h2 style="margin-top:0">Datenblatt</h2>{dl}'
              + (f'<p><a class="btn zweit" href="{PFAD}fahrzeuge/?ressort={b["schl"]}&modal=fz-modal#festlegen">{ic("pencil")}Fahrzeuge verwalten</a></p>' if ist_redaktion(k) else "")
              + f'<p><a class="btn zweit" href="{ministerium_url(b)}">{ic("landmark")}Zum Ministerium</a></p></div></div>')
    return rahmen(request, k, typ[0], "r-fahrzeuge", inhalt, krumen=[("Regierungsfahrzeuge", PFAD + "fahrzeuge/"), (b.get("kurz") or b["name"], None)])


async def fahrzeug_festlegen(request):
    k, form = await post_pruefen(request, ist_redaktion)
    con = request.app["db"]
    alle, _ = ressorts()
    ressort, typ = form.get("ressort", ""), form.get("typ", "")
    if ressort not in {b["schl"] for b in alle} or typ not in KATALOG:
        weiter(PFAD + "fahrzeuge/?modal=fz-modal", f="Bitte Ministerium und Fahrzeug wählen.")
    if con.execute("SELECT COUNT(*) FROM regierung_fahrzeuge WHERE ressort=?", (ressort,)).fetchone()[0] >= 12:
        weiter(PFAD + "fahrzeuge/?modal=fz-modal", f="Höchstens 12 Fahrzeuge je Ministerium.")
    kennung = (form.get("kennung") or "").strip()[:20] or _fz_kennung(con, typ)
    con.execute("INSERT INTO regierung_fahrzeuge (ressort, typ, name, kennung, erstellt, autor_id, autor_name) VALUES (?,?,?,?,?,?,?)",
                (ressort, typ, (form.get("name") or "").strip()[:60], kennung, int(time.time()), k["id"], k["name"]))
    con.commit()
    weiter(f"{PFAD}fahrzeuge/{ressort}/", f"{KATALOG[typ][0]} festgelegt.")


async def fahrzeug_entfernen(request):
    k, _ = await post_pruefen(request, ist_redaktion)
    con = request.app["db"]
    con.execute("DELETE FROM regierung_fahrzeuge WHERE id=?", (request.match_info["id"],))
    con.commit()
    weiter(PFAD + "fahrzeuge/", "Fahrzeug entfernt.")


def registrieren(app):
    einrichten(app["db"])
    r = app.router
    r.add_get("/regierung", ohne_schraegstrich)
    r.add_get(PFAD, start)
    r.add_get(PFAD + "logo/{name}.png", logo)
    r.add_get(PFAD + "bild/{name}", bild)
    r.add_get(PFAD + "gebaeude/{schl:[a-z]+}-{w:640|1280}.webp", gebaeude_foto)
    r.add_get(PFAD + "3d/{datei:.+}", drei_d)
    r.add_get(PFAD + "fahrzeuge/", fahrzeuge)
    r.add_post(PFAD + "fahrzeuge/festlegen", fahrzeug_festlegen)
    r.add_post(PFAD + "fahrzeuge/{id:\\d+}/entfernen", fahrzeug_entfernen)
    r.add_get(PFAD + "fahrzeuge/{schl:[a-z]+}/", fahrzeug_ansicht)
    r.add_get(PFAD + "aktuelles/", aktuelles)
    r.add_get(PFAD + "aktuelles/{id:\\d+}/", meldung)
    r.add_get(PFAD + "reichsregierung/", reichsregierung)
    r.add_get(PFAD + "reichsregierung/{id:[0-9a-z]+}/", kabinett_person)
    r.add_post(PFAD + "reichsregierung/{id:[0-9a-z]+}/lebenslauf", kabinett_lebenslauf)
    r.add_get(PFAD + "ministerien/", ministerien)
    r.add_get(PFAD + "organisation/", organisation)
    r.add_get(PFAD + "organigramm/", organigramm_alt)
    r.add_get(PFAD + "ressorts/", alt_ressorts)
    r.add_get(PFAD + "ressorts/{schl}/", alt_ressort)
    r.add_get(PFAD + "suche/", suche)
    r.add_get(PFAD + "intern/", intern)
    r.add_get(PFAD + "intern/neu/", intern_meldung)
    r.add_post(PFAD + "intern/neu/", intern_speichern)
    r.add_get(PFAD + "intern/{id:\\d+}/", intern_meldung)
    r.add_post(PFAD + "intern/{id:\\d+}/", intern_speichern)
    r.add_post(PFAD + "intern/{id:\\d+}/loeschen", intern_loeschen)


def registrieren_ministerien(app):
    """Unterseiten aller Ministerien ohne eigenes Modul. Erst NACH den Ministerien mit eigenem Modul (generalkonsulat) aufrufen,
    sonst fängt /regierung/{schl}/ deren Seiten ab."""
    r = app.router
    s = PFAD + "{schl:[a-z]+}/"
    r.add_get(s, ministerium_start)
    r.add_get(s + "aufgaben/", ministerium_aufgaben)
    r.add_get(PFAD + "kanzlei/das-amt/", kanzlei_amt)
    r.add_get(PFAD + "krs/das-amt/", krs_amt)
    r.add_get(s + "reichsaemter/", reichsaemter)
    r.add_get(s + "meldungen/", ministerium_meldungen)
    r.add_get(s + "meldungen/{id:\\d+}/", ministerium_meldung)
    r.add_get(s + "redaktion/", m_redaktion)
    r.add_get(s + "redaktion/neu/", m_redaktion_meldung)
    r.add_post(s + "redaktion/neu/", m_redaktion_speichern)
    r.add_get(s + "redaktion/{id:\\d+}/", m_redaktion_meldung)
    r.add_post(s + "redaktion/{id:\\d+}/", m_redaktion_speichern)
    r.add_post(s + "redaktion/{id:\\d+}/loeschen", m_redaktion_loeschen)
