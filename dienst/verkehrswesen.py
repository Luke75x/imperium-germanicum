"""Interner Bereich der Reichsbehörde für das Verkehrswesen (Portal im Stil der Amtsseite, /informationen/die-reichsbehoerden/intern/verkehr/).

    GET  …/verkehr/                         Übersicht: Fonds, Deckung, Fairness der Teilstaaten (Prognose für den nächsten Haushaltsmonat), Netz
    GET  …/verkehr/fonds/                   Fonds für das Transportwesen: Monatsläufe und Buchungen
    GET  …/verkehr/schiene/                 Netzkarte (Strecken nach Klasse oder Zustand, Anker- und Umschlagbahnhöfe, Grenzen der Teilstaaten)
    GET  …/verkehr/schiene/netz.json        Daten der Karte
    GET  …/verkehr/schiene/strecken/        Streckenabschnitte (Filter, Auswahl zum Modernisieren)
    GET  …/verkehr/schiene/bahnhoefe/       Anker- und Umschlagbahnhöfe
    GET  …/verkehr/schiene/modernisierung/  Modernisierungsturnus, Vorschlag, Verlauf
    POST …/verkehr/schiene/modernisieren    ids=… (mehrfach), weiter=…
    GET  …/verkehr/regeln/                  Regeln und Sätze (POST …/regeln/saetze: RP-Leitung)
Zugang: Behördenrolle des Verkehrswesens, Kaiser, Kronkanzler, Serveradministratoren (OOC, nur ansehen). Modernisieren: Generaldirektor für das
Verkehrswesen (Behördenrolle + Rolle Generaldirektor), Kaiser, Kronkanzler. Sätze: RP-Leitung (Discord-Administratoren) und Kaiser.
Logik und Daten: schiene.py.
"""
import json
import time
from urllib.parse import urlencode

from aiohttp import web

import amt
import anmeldung
import config
import geld
import schiene

log = schiene.log

esc = amt.esc
ic = amt.ic
mark, mark_kurz = geld.mark, geld.mark_kurz
PFAD = amt.BASIS + "verkehr/"
NAME = "Reichsbehörde für das Verkehrswesen"
ROLLE_VERKEHRSWESEN = "1579613390895325234"
ROLLE_GENERALDIREKTOR = "1555972124215353445"
SEITE = 100
amt.LOGO_EXTRA.add("verkehr")

amt.ICONS.setdefault("train-front", '<path d="M8 3.1V7a4 4 0 0 0 8 0V3.1"/><path d="m9 15-1-1"/><path d="m15 15 1-1"/><path d="M9 19c-2.8 0-5-2.2-5-5v-4a8 8 0 0 1 16 0v4c0 2.8-2.2 5-5 5Z"/>'
                     '<path d="m8 19-2 3"/><path d="m16 19 2 3"/>')
amt.ICONS.setdefault("map", '<path d="M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"/>'
                     '<path d="M15 5.764v15"/><path d="M9 3.236v15"/>')
amt.ICONS.setdefault("route", '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>')
amt.ICONS.setdefault("wrench", '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z"/>')
amt.ICONS.setdefault("book-open", '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>')
amt.ICONS.setdefault("wallet", '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/>'
                     '<path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>')
amt.ICONS.setdefault("building", '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/>'
                     '<path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>')
amt.ICONS.setdefault("landmark", '<line x1="3" x2="21" y1="22" y2="22"/><line x1="6" x2="6" y1="18" y2="11"/><line x1="10" x2="10" y1="18" y2="11"/>'
                     '<line x1="14" x2="14" y1="18" y2="11"/><line x1="18" x2="18" y1="18" y2="11"/><polygon points="12 2 20 7 4 7"/>')


# ---------------------------------------------------------------- Rechte

def _kaiser_kanzler(k):
    return bool(k) and (k["id"] == config.KAISER_ID or amt.ROLLE_KANZLER in k["rollen"])


def darf_sehen(k):
    return bool(k) and bool(k["mitglied"]) and (_kaiser_kanzler(k) or amt.ist_ooc_admin(k) or ROLLE_VERKEHRSWESEN in k["rollen"])


def darf_handeln(k):
    """Modernisieren (Geld aus dem Fonds): Generaldirektor, Kaiser, Kronkanzler. Reine Serveradministratoren nicht."""
    return bool(k) and bool(k["mitglied"]) and (_kaiser_kanzler(k) or {ROLLE_VERKEHRSWESEN, ROLLE_GENERALDIREKTOR} <= set(k["rollen"]))


def darf_saetze(k):
    return bool(k) and bool(k["mitglied"]) and (k["id"] == config.KAISER_ID or bool(k["admin"]))


def _zugang(handler):
    return anmeldung.angemeldet(darf_sehen, "Der interne Bereich steht nur Angehörigen der Reichsbehörde für das Verkehrswesen offen.")(handler)


# ---------------------------------------------------------------- Rahmen

def _portal():
    gruppen = [
        ("Reichsbehörde", [("v-start", "layout-dashboard", "Übersicht", ""), ("v-fonds", "wallet", "Fonds für das Transportwesen", "fonds/"),
                           ("v-ts", "landmark", "Investitionen der Teilstaaten", "teilstaaten/")]),
        ("Reichsamt für Eisenbahnverkehr", [("s-karte", "map", "Netzkarte", "schiene/"), ("s-strecken", "route", "Strecken", "schiene/strecken/"),
                                            ("s-bhf", "building", "Bahnhöfe", "schiene/bahnhoefe/"), ("s-mod", "wrench", "Modernisierung", "schiene/modernisierung/")]),
        ("Allgemein", [("v-regeln", "book-open", "Regeln und Sätze", "regeln/"), ("v-web", "landmark", "Webauftritt", "/regierung/verkehr/"),
                       ("v-amt", "arrow-left", "Zur Amtsseite", amt.BASIS)]),
    ]
    haupt = [("v-start", "layout-dashboard", "Übersicht", ""), ("s-karte", "map", "Netzkarte", "schiene/"), ("s-strecken", "route", "Strecken", "schiene/strecken/"),
             ("s-mod", "wrench", "Modernisierung", "schiene/modernisierung/")]
    return {"basis": PFAD, "gruppen": gruppen, "haupt": haupt, "logo": ("verkehr", NAME), "name": "Interner Bereich"}


def _seite(request, titel, aktiv, inhalt):
    return web.Response(content_type="text/html", text=amt.rahmen(titel, aktiv, CSS + inhalt, request["konto"], request["csrf"], portal=_portal()))


def _kopf(titel, unter, symbol):
    return f'<h1>{ic(symbol)} {esc(titel)}</h1><p class="az">{esc(unter)}</p>'


def _pz(x, st=0):
    return "–" if x is None else _zahl(x * 100, st) + " %"


def _pz_kappe(x):
    return "–" if x is None else ("über 1.000 %" if x > 10 else _pz(x))


def _zahl(x, st=0):
    return f"{x:,.{st}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _zustand_html(z):
    schl, name, farbe = schiene.stufe(z)
    return (f'<span class="sv-z" title="Zustand {round(z)} von 100"><span class="sv-zb"><i style="width:{max(2, min(100, z)):.0f}%;background:{farbe}"></i></span>'
            f'<b style="color:{farbe}">{esc(name)}</b> <small>{round(z)}</small></span>')


def _staat_optionen(objs, wahl):
    namen = sorted({(o["schl"], o["staat"]) for o in objs}, key=lambda x: (x[0] != "reich", x[1]))
    return '<option value="">Alle Teilstaaten</option>' + "".join(
        f'<option value="{esc(s)}"{" selected" if s == wahl else ""}>{esc(n)}</option>' for s, n in namen)


CSS = """<style>
.sv-z{display:inline-flex;align-items:center;gap:7px;white-space:nowrap}.sv-z small{color:var(--grau)}
.sv-zb{display:inline-block;width:58px;height:7px;border-radius:4px;background:#e8eaee;overflow:hidden}.sv-zb i{display:block;height:100%;border-radius:4px}
.sv-stapel{display:flex;height:14px;border-radius:7px;overflow:hidden;background:#e8eaee;margin:8px 0 6px}.sv-stapel i{display:block;height:100%}
.sv-leg{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13.5px;color:var(--grau);margin:4px 0 0}.sv-leg span{display:inline-flex;align-items:center;gap:6px}
.sv-leg i{display:inline-block;width:12px;height:12px;border-radius:3px}.sv-leg i.l{height:4px;width:18px;border-radius:2px}
.sv-leg i.k{border-radius:50%;border:2px solid #1d2733;background:#fff;width:10px;height:10px}.sv-leg i.q{border:2px solid #6b3d12;background:#f3d9b8;width:9px;height:9px;border-radius:2px}
form.sv-filter{display:flex;flex-wrap:wrap;gap:8px;align-items:end;margin:10px 0 14px}
form.sv-filter label{display:grid;gap:3px;font-size:12.5px;color:var(--grau)}
form.sv-filter select,form.sv-filter input{font:inherit;font-size:14.5px;padding:7px 9px;border:1px solid var(--linie);border-radius:8px;background:#fff;color:var(--ink);min-width:0}
.sv-auswahl{position:sticky;bottom:calc(var(--tab, 0px) + 10px);z-index:5;display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:14px 0;padding:10px 14px;border:1px solid var(--linie);
 border-radius:12px;background:rgba(255,255,255,.96);box-shadow:0 10px 26px -16px rgba(16,24,40,.5)}
.sv-auswahl .raum{flex:1}
.sv-verh{flex-basis:100%;display:grid;gap:4px;font-size:13px}.sv-verh:empty{display:none}
.sv-v-ok{color:#2e7d32}.sv-v-hoch{color:#b26a00}.sv-v-zu_hoch{color:#c62828;font-weight:600}.sv-v-reich,.sv-v-unbekannt{color:var(--grau)}
.sv-fort{height:12px;border-radius:6px;background:#e8eaee;overflow:hidden;margin:8px 0 4px}.sv-fort i{display:block;height:100%;background:var(--kopf)}
.sv-ok{color:#2e7d32}.sv-warn{color:#b26a00}.sv-rot{color:#c62828}
.sv-karte-wrap{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:14px;align-items:start}
.sv-karte{position:relative;border:1px solid var(--linie);border-radius:12px;overflow:hidden;background:#eef3f7;height:min(74vh,760px);touch-action:none;user-select:none}
.sv-karte svg{display:block;width:100%;height:100%;cursor:grab}.sv-karte svg.zieht{cursor:grabbing}
.sv-werkzeuge{position:absolute;right:10px;top:10px;display:grid;gap:6px;z-index:2}
.sv-werkzeuge button{width:34px;height:34px;border:1px solid var(--linie);border-radius:8px;background:#fff;font-size:18px;line-height:1;cursor:pointer;color:var(--ink)}
.sv-lade{position:absolute;inset:0;display:grid;place-items:center;color:var(--grau);font-size:14px}
.sv-panel{border:1px solid var(--linie);border-radius:12px;background:#fff;padding:14px 16px;font-size:14px}
.sv-panel h3{margin:0 0 8px;font-size:15.5px;line-height:1.3}.sv-panel fieldset{border:0;margin:0 0 12px;padding:0}
.sv-panel legend{font-size:12px;font-weight:650;letter-spacing:.05em;text-transform:uppercase;color:var(--grau);margin-bottom:6px}
.sv-panel label{display:flex;gap:8px;align-items:center;margin:3px 0;cursor:pointer}.sv-panel select{width:100%;font:inherit;padding:6px 8px;border:1px solid var(--linie);border-radius:8px}
.sv-seg{display:flex;border:1px solid var(--linie);border-radius:9px;overflow:hidden}.sv-seg button{flex:1;font:inherit;font-size:13.5px;border:0;background:#fff;padding:6px 8px;cursor:pointer}
.sv-seg button.an{background:var(--kopf);color:#fff}
.sv-info{border-top:1px solid var(--linie);padding-top:12px;margin-top:4px}.sv-info dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:8px 0}
.sv-info dt{color:var(--grau)}.sv-info dd{margin:0}
.sv-tip{position:absolute;pointer-events:none;background:rgba(20,28,40,.92);color:#fff;font-size:12.5px;padding:5px 8px;border-radius:6px;z-index:3;white-space:nowrap;display:none}
@media(max-width:980px){.sv-karte-wrap{grid-template-columns:1fr}.sv-karte{height:62vh}}
</style>"""


# ---------------------------------------------------------------- Prognose / Übersicht

def _prognose(con, s, objs):
    """Bewertung mit dem Haushalt des nächsten zu buchenden Monats (geltende Etats)."""
    import aufkommen
    try:
        return schiene.bewertung(con, aufkommen.berechnen(con), s, objs)
    except Exception:
        schiene.log.exception("Prognose Transportwesen")
        return None


def _status(z, s):
    v = z["verhaeltnis"]
    if z["schl"] == "reich" or v is None:
        return '<span class="status s-neutral">Reichsetat</span>' if z["schl"] == "reich" else "–"
    if v >= float(s["fair_schwelle"]) / 100 + 0.1:
        return '<span class="status s-ok">Angemessen</span>'
    if v >= float(s["fair_schwelle"]) / 100:
        return '<span class="status s-offen">Knapp</span>'
    return f'<span class="status s-nein">Zu wenig · −{_zahl(z["verfall"], 1)} Pkt./Monat</span>'


def _fair_tabelle(bew, s, verlinken=True):
    zeilen = []
    for z in bew["zeilen"]:
        name = esc(z["name"])
        if verlinken and z["bedarf"]:
            name = f'<a href="{PFAD}schiene/strecken/?{urlencode({"staat": z["schl"]})}">{name}</a>'
        zeilen.append([name, mark_kurz(z["beitrag"]), mark_kurz(z["bedarf"]),
                       _pz_kappe(z["beitrag"] / z["bedarf"]) if z["bedarf"] else "–", _pz_kappe(z["verhaeltnis"]),
                       _zustand_html(z["netz"]) if z["netz"] is not None else "–", _status(z, s)])
    return amt.tabelle(["Haushalt", "Beitrag (Transportetat)", "Bedarf je Monat", "Deckung", "Im Vergleich zum Schnitt", "Netzzustand", "Bewertung"], zeilen)


@_zugang
async def start(request):
    con = request.app["db"]
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    f = schiene.fonds(con)
    t = schiene.turnus_stand(con, s, objs)
    bew = _prognose(con, s, objs)
    letzter = con.execute("SELECT * FROM sv_laeufe ORDER BY periode DESC LIMIT 1").fetchone()
    unterhalt = sum(o["unterhalt"] for o in objs)
    bedarf = unterhalt + sum(o["pflicht"] for o in objs) // 3
    idx = schiene.netzindex(objs)
    kz = [("Fonds für das Transportwesen", mark_kurz(f["saldo"])),
          ("Zufluss " + (letzter["periode"] if letzter else "im nächsten Monat"), mark_kurz(letzter["zufluss"] if letzter else (bew["beitrag"] if bew else 0))),
          ("Bedarf je Monat (Unterhalt + Pflicht)", mark_kurz(bedarf)),
          ("Deckung des Reiches (Prognose)", _pz(bew["deckung"]) if bew else "–"),
          ("Zustand des Schienennetzes", f"{round(idx)} / 100" if idx is not None else "–"),
          ("Modernisierung offen (" + t["turnus"] + ")", mark_kurz(t["offen"]) if t["aktiv"] else "ab " + t["turnus"])]
    hinweise = ""
    if not objs:
        hinweise += '<div class="warnung">Das Schienennetz ist noch nicht eingelesen (karte_daten/schiene.json fehlt).</div>'
    if not letzter:
        hinweise += ('<div class="hinweis">Der Fonds füllt sich beim nächsten Haushaltslauf des Schatzamts: Dann fließt der Etat „Transportwesen“ aller '
                     'Teilstaaten und des Reiches hinein, und der Unterhalt des Netzes wird bezahlt.</div>')
    if bew and bew["deckung"] < 1:
        hinweise += (f'<div class="warnung"><b>Zu wenig Geld für die Verkehrswege.</b> Nach den geltenden Etats deckt das Reich nur {_pz(bew["deckung"])} des Bedarfs. '
                     f'Dann wirkt das Transportwesen in allen Teilstaaten schwächer (Wirksamkeit {_pz(bew["wirksamkeit"])}).</div>')
    if t["aktiv"] and t["offen"] > 0:
        n_off = sum(1 for x in t["je"].values() if x["offen"] > 0)
        hinweise += (f'<div class="hinweis"><b>Modernisierungspflicht {esc(t["text"])}:</b> Bei {n_off} Haushalten sind noch zusammen {mark(t["offen"])} offen bis '
                     f'{t["ende"].strftime("%d.%m.%Y")}. Die Teilstaaten modernisieren selbst; was offen bleibt, kommt auf das nächste Quartal oben drauf. '
                     f'<a href="{PFAD}schiene/modernisierung/">Stand je Haushalt</a></div>')
    # Netz auf einen Blick
    km = {kl: sum(o["km"] for o in objs if o["art"] == "strecke" and o["k"] == kl) for kl in schiene.KLASSEN}
    gesamt_w = sum(o["wert"] for o in objs) or 1
    anteil = {st[1]: sum(o["wert"] for o in objs if o["stufe"] == st[1]) / gesamt_w for st in schiene.STUFEN}
    stapel = "".join(f'<i style="width:{anteil[st[1]] * 100:.2f}%;background:{st[3]}" title="{esc(st[2])} {_pz(anteil[st[1]])}"></i>' for st in schiene.STUFEN)
    leg = "".join(f'<span><i style="background:{st[3]}"></i>{esc(st[2])} {_pz(anteil[st[1]])}</span>' for st in schiene.STUFEN)
    netz = (f'<div class="kennzahlen">' + "".join(f'<div><b>{_zahl(km[kl])} km</b>{esc(m["mehrzahl"])}</div>' for kl, m in schiene.KLASSEN.items())
            + f'<div><b>{sum(o["art"] == "anker" for o in objs)}</b>Ankerbahnhöfe</div><div><b>{sum(o["art"] == "umschlag" for o in objs)}</b>Umschlagbahnhöfe</div></div>'
            + f'<p style="margin:14px 0 0">Zustand nach Wert der Anlagen</p><div class="sv-stapel">{stapel}</div><div class="sv-leg">{leg}</div>'
            + f'<p><a class="btn" href="{PFAD}schiene/">{ic("map")}Zur Netzkarte</a> <a class="btn zweit" href="{PFAD}schiene/strecken/?stufe=marode">'
            f'{ic("route")}Marode Strecken</a></p>')
    fair = ""
    if bew:
        fair = (f'<h2>Beiträge der Teilstaaten (nächster Haushaltsmonat)</h2><p class="text">Jeder Haushalt zahlt seinen Etat „Transportwesen“ in den Fonds. '
                f'Verglichen wird, wie viel er im Verhältnis zu seiner eigenen Infrastruktur beiträgt, mit dem Schnitt aller Teilstaaten. Wer unter '
                f'{s["fair_schwelle"]} % des Schnitts bleibt, ruht sich auf Kosten der anderen aus: Seine Infrastruktur verfällt schneller.</p>'
                + _fair_tabelle(bew, s))
    aemter = ('<h2>Reichsämter</h2>' + amt.tabelle(["Reichsamt", "Interner Bereich"], [
        ["Reichsamt für Eisenbahnverkehr", f'<a href="{PFAD}schiene/">Schienen- und Eisenbahnwesen</a>'],
        ["Reichsamt für Schifffahrt", '<span class="leerwert">folgt</span>'], ["Reichsamt für Autoverkehr", '<span class="leerwert">folgt</span>'],
        ["Reichsamt für Luftfahrt", '<span class="leerwert">folgt</span>']]))
    inhalt = (_kopf(NAME, "Interner Bereich · Fonds für das Transportwesen und Reichsämter", "train-front") + amt.meldung(request) + hinweise
              + f'<div class="kennzahlen">{"".join(f"<div><b>{esc(v)}</b>{esc(t_)}</div>" for t_, v in kz)}</div>'
              + "<h2>Schienennetz</h2>" + netz + fair + aemter)
    return _seite(request, "Übersicht", "v-start", inhalt)


SAEUMIG_CSS = """<style>
details.sv-saeumig{margin:6px 0 18px}details.sv-saeumig>summary{list-style:none;display:inline-flex;align-items:center;gap:8px;cursor:pointer}
details.sv-saeumig>summary::-webkit-details-marker{display:none}
details.sv-saeumig>summary .sv-zahl{display:inline-grid;place-items:center;min-width:22px;height:22px;padding:0 6px;border-radius:11px;background:#c62828;color:#fff;font-size:12.5px;font-weight:700}
details.sv-saeumig>summary .sv-zahl.null{background:#2e7d32}
.sv-kacheln{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:14px 0 6px}
.sv-kachel{display:grid;grid-template-columns:64px 1fr;gap:12px;align-items:start;padding:14px 16px;border:1px solid var(--linie);border-left:4px solid #c62828;border-radius:12px;background:#fff}
.sv-kachel.knapp{border-left-color:#d99a00}
.sv-kachel img{width:64px;height:72px;object-fit:contain;filter:drop-shadow(0 1px 3px rgba(0,0,0,.3))}
.sv-kachel .ohne{width:64px;height:72px;display:grid;place-items:center;border-radius:10px;background:#eef0f3;color:var(--grau);font-weight:700;font-size:20px}
.sv-kachel b{display:block;font-size:15px;line-height:1.3;margin-bottom:4px}.sv-kachel p{margin:2px 0;font-size:13.5px;color:var(--grau)}
.sv-kachel .gross{font-size:22px;font-weight:700;color:#c62828;line-height:1.1}.sv-kachel.knapp .gross{color:#b26a00}
</style>"""


def _saeumig_html(con, request):
    """Knopf „Wer zahlt zu wenig?“ mit Kacheln (Wappen) der Teilstaaten unter der Fairness-Schwelle – nach den geltenden Etats."""
    import wappen
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    bew = _prognose(con, s, objs)
    if not bew or not bew["referenz"]:
        return ""
    schwelle = float(s["fair_schwelle"]) / 100
    zu_wenig = sorted((z for z in bew["zeilen"] if z["verfall"] > 0), key=lambda z: z["verhaeltnis"])
    knapp = sorted((z for z in bew["zeilen"] if z["schl"] != "reich" and z["verhaeltnis"] is not None and not z["verfall"]
                    and z["verhaeltnis"] < schwelle + 0.1), key=lambda z: z["verhaeltnis"])

    def kachel(z, klasse=""):
        sid = z["schl"][3:]
        bild = (f'<img src="{wappen.URL}{wappen.datei(sid)}.png" alt="Wappen {esc(z["name"])}" loading="lazy">' if wappen.vorhanden(sid)
                else f'<span class="ohne">{esc(z["name"][:1])}</span>')
        fehlt = max(0, int(schwelle * bew["referenz"] * z["bedarf"]) - z["beitrag"])
        return (f'<div class="sv-kachel {klasse}">{bild}<div><b>{esc(z["name"])}</b><span class="gross">{_pz(z["verhaeltnis"])}</span>'
                f'<p>des Schnitts im Verhältnis zu seinem Netz</p><p>Zahlt {mark_kurz(z["beitrag"])} für ein Netz mit {mark_kurz(z["bedarf"])} Bedarf im Monat</p>'
                + (f'<p class="sv-rot">Verfall −{_zahl(z["verfall"], 1)} Punkte im Monat · bis zur Schwelle fehlen {mark_kurz(fehlt)}</p>' if z["verfall"]
                   else f'<p>Knapp über der Schwelle von {s["fair_schwelle"]}&nbsp;%</p>')
                + f'<p><a href="{PFAD}teilstaaten/{esc(z["schl"])}/">Einzelheiten</a></p></div></div>')
    inhalt = (f'<p class="text">Nach den geltenden Etats (nächster Haushaltslauf). Verglichen wird der Beitrag eines Teilstaats im Verhältnis zum Bedarf seines eigenen Netzes '
              f'mit dem Schnitt aller Teilstaaten. Wer unter {s["fair_schwelle"]} % bleibt, ruht sich auf Kosten der anderen aus – sein Netz verfällt schneller.</p>'
              + (f'<div class="sv-kacheln">{"".join(kachel(z) for z in zu_wenig)}</div>' if zu_wenig else
                 '<div class="hinweis">Zurzeit zahlt kein Teilstaat zu wenig.</div>')
              + (f'<h3>Knapp darüber</h3><div class="sv-kacheln">{"".join(kachel(z, "knapp") for z in knapp)}</div>' if knapp else ""))
    offen = " open" if request.query.get("zeigen") == "saeumig" else ""
    return (SAEUMIG_CSS + f'<details class="sv-saeumig" id="saeumig"{offen}><summary class="btn">{ic("triangle-alert")}Wer zahlt zu wenig?'
            f'<span class="sv-zahl{" null" if not zu_wenig else ""}">{len(zu_wenig)}</span></summary>{inhalt}</details>')


@_zugang
async def fonds_seite(request):
    con = request.app["db"]
    f = schiene.fonds(con)
    laeufe = con.execute("SELECT * FROM sv_laeufe ORDER BY periode DESC LIMIT 36").fetchall()
    import schatzamt as sa
    zl = [[esc(sa._monatsname(l["periode"])), mark(l["zufluss"]), mark(l["unterhalt_bezahlt"]) + (f' <small class="sv-rot">von {mark(l["unterhalt_soll"])}</small>'
                                                                                                   if l["unterhalt_bezahlt"] < l["unterhalt_soll"] else ""),
           _pz(l["deckung"]), _pz(l["wirksamkeit"]), mark(l["fonds_nach"]),
           f'{round(l["netz_vor"] or 0)} → {round(l["netz_nach"] or 0)}'] for l in laeufe]
    bu = con.execute("SELECT * FROM gk_buchungen WHERE von=? OR an=? ORDER BY id DESC LIMIT 60", (f["id"], f["id"])).fetchall()
    zb = [[amt.zeit_lesbar(b["zeit"]), esc(b["zweck"]), esc(geld.BUCHUNGSART.get(b["art"], b["art"])),
           f'<span class="{"sv-ok" if b["an"] == f["id"] else "sv-rot"}">{mark(b["betrag"] if b["an"] == f["id"] else -b["betrag"], vorzeichen=True)}</span>'] for b in bu]
    inhalt = (_kopf(schiene.FONDS_NAME, f'Sonderkonto {geld.nummer_anzeige(f["nummer"])}', "wallet")
              + f'<div class="kennzahlen"><div><b>{mark_kurz(f["saldo"])}</b>Kontostand</div>'
              f'<div><b>{mark_kurz(sum(l["zufluss"] for l in laeufe))}</b>Zuflüsse (angezeigte Monate)</div>'
              f'<div><b>{mark_kurz(sum(l["unterhalt_bezahlt"] for l in laeufe))}</b>Unterhalt bezahlt</div></div>'
              + '<p class="text">In den Fonds fließt bei jedem Haushaltslauf der Etat „Transportwesen“ aller Teilstaaten und des Reiches. Daraus werden der Unterhalt '
                'und die Modernisierung der Verkehrswege bezahlt. Was übrig bleibt, spart der Fonds an.</p>'
              + _saeumig_html(con, request)
              + "<h2>Monatsläufe</h2>" + amt.tabelle(["Monat", "Zufluss", "Unterhalt", "Deckung", "Wirksamkeit", "Fonds danach", "Netzzustand"], zl,
                                                    "Noch kein Monat gebucht.")
              + "<h2>Buchungen</h2>" + amt.tabelle(["Zeit", "Zweck", "Art", "Betrag"], zb, "Noch keine Buchungen."))
    return _seite(request, "Fonds", "v-fonds", inhalt)


# ---------------------------------------------------------------- Netzkarte

def _ksym(o):
    return schiene.KLASSEN[o["k"]]["name"] if o["art"] == "strecke" else o.get("typ") or schiene.BAHNHOF[o["art"]]["name"]


@_zugang
async def karte_seite(request):
    con = request.app["db"]
    k = request["konto"]
    wahl = request.query.get("o", "")
    leg_k = "".join(f'<label><input type="checkbox" data-ebene="{kl}" checked><i class="l" style="background:{m["farbe"]};display:inline-block;width:18px;height:4px;border-radius:2px"></i>'
                    f'{esc(m["mehrzahl"])}</label>' for kl, m in schiene.KLASSEN.items())
    leg_z = "".join(f'<span><i style="background:{st[3]}"></i>{esc(st[2])}</span>' for st in schiene.STUFEN)
    objs = schiene.objekte(con)
    inhalt = (_kopf("Netzkarte", "Reichsamt für Eisenbahnverkehr · Schienen- und Eisenbahnwesen", "map") + amt.meldung(request)
              + '<div class="sv-karte-wrap"><div class="sv-karte" id="sv-karte"><div class="sv-lade">Karte wird geladen …</div>'
              '<div class="sv-werkzeuge"><button type="button" data-zoom="1" aria-label="Vergrößern">+</button><button type="button" data-zoom="-1" aria-label="Verkleinern">−</button>'
              '<button type="button" data-zoom="0" aria-label="Ganze Karte">⤢</button></div><div class="sv-tip" id="sv-tip"></div></div>'
              '<aside class="sv-panel"><fieldset><legend>Ansicht</legend><div class="sv-seg" id="sv-modus"><button type="button" class="an" data-m="netz">Streckenart</button>'
              '<button type="button" data-m="zustand">Zustand</button></div><div class="sv-leg" id="sv-leg-z" style="display:none;margin-top:8px">' + leg_z + '</div></fieldset>'
              f'<fieldset><legend>Ebenen</legend>{leg_k}<label><input type="checkbox" data-ebene="anker" checked><i class="k" style="display:inline-block;border-radius:50%;'
              'border:2px solid #1d2733;background:#fff;width:9px;height:9px"></i>Ankerbahnhöfe</label><label><input type="checkbox" data-ebene="umschlag" checked>'
              '<i style="display:inline-block;border:2px solid #6b3d12;background:#f3d9b8;width:8px;height:8px;border-radius:2px"></i>Umschlagbahnhöfe</label></fieldset>'
              f'<fieldset><legend>Teilstaat</legend><select id="sv-staat">{_staat_optionen(objs, request.query.get("staat", ""))}</select></fieldset>'
              '<div class="sv-info" id="sv-info"><p class="leer" style="margin:0">Strecke oder Bahnhof anklicken, um Zustand und Kosten zu sehen.</p></div></aside></div>'
              f'<p class="text" style="font-size:12.5px;color:var(--grau)">Schienennetz: {esc(schiene.netz().get("quelle", ""))}, Stand {esc(schiene.netz().get("gebaut", ""))}. '
              'Mehrgleisige Strecken sind als eine Linie gezeichnet.</p>'
              + f'<script>window.SV={json.dumps({"daten": PFAD + "schiene/netz.json", "post": PFAD + "schiene/modernisieren", "csrf": request["csrf"], "kann": darf_handeln(k), "wahl": wahl, "weiter": PFAD + "schiene/",
                                                     "staat": request.query.get("staat", ""), "verh": _verh_daten(con, objs) if darf_handeln(k) else None})};</script>'
              + "<script>" + VERH_JS + "</script>" + KARTE_JS)
    return _seite(request, "Netzkarte", "s-karte", inhalt)


def _bbox(d):
    import re
    z = [float(v) for v in re.findall(r"-?\d+\.?\d*", d)]
    return [min(z[0::2]), min(z[1::2]), max(z[0::2]), max(z[1::2])]


_GEBIETE = {"zeit": None, "daten": None}


@_zugang
async def netz_json(request):
    import karte
    con = request.app["db"]
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    akt = karte.aktuell(con)
    st = akt["stand"]
    zuord = schiene.staat_von_gebiet(con)
    if _GEBIETE["zeit"] != akt["id"]:
        geb = []
        for g in st["gebiete"]:
            d = karte.GEO["gebiete"].get(g, {}).get("d")
            if d and g in zuord:
                geb.append([d, zuord[g][0]] + [round(v) for v in _bbox(d)])
        grenzen = [kt[2] for kt in karte.GEO["kanten"] if (kt[0] in zuord or kt[1] in zuord) and zuord.get(kt[0], ("",))[0] != zuord.get(kt[1], ("",))[0]]
        _GEBIETE.update(zeit=akt["id"], daten=(geb, grenzen))
    geb, grenzen = _GEBIETE["daten"]
    staaten = {}
    for s_ in st["staaten"]:
        schl = "reich" if geld.ist_reichsgebiet(s_) else "ts-" + s_["id"]
        staaten[schl] = {"n": s_["name"], "f": s_.get("farbe") or "#888888"}
    strecken = [[o["id"], o["k"], o["d"], round(o["zustand"], 1), o["schl"], o["km"], o["n"], round(o["unterhalt"] / 100), round(o["mod_kosten"] / 100)]
                for o in objs if o["art"] == "strecke"]
    bhf = [[o["id"], o["art"], o["x"], o["y"], round(o["zustand"], 1), o["schl"], o["n"], o.get("typ", ""), round(o["unterhalt"] / 100), round(o["mod_kosten"] / 100)]
           for o in objs if o["art"] != "strecke"]
    body = json.dumps({"staaten": staaten, "gebiete": geb, "grenzen": grenzen, "strecken": strecken, "bahnhoefe": bhf,
                       "klassen": {k: v["farbe"] for k, v in schiene.KLASSEN.items()}, "stufen": [[g, n, f] for g, _, n, f in schiene.STUFEN]},
                      ensure_ascii=False, separators=(",", ":"))
    r = web.Response(text=body, content_type="application/json", headers={"Cache-Control": "no-store"}, zlib_executor_size=64 * 1024)
    r.enable_compression()
    return r


KARTE_JS = r"""<script>
(function(){
const C=window.SV, box=document.getElementById('sv-karte'), tip=document.getElementById('sv-tip'), info=document.getElementById('sv-info');
const NS='http://www.w3.org/2000/svg';
let D=null, svg, vb, voll, modus='netz', staatWahl=C.staat||'', wahl=null;
const an={hs:1,haupt:1,gueter:1,neben:1,anker:1,umschlag:1};
const BREITE={hs:2.8,haupt:2.1,gueter:1.9,neben:1.1};
const fmt=n=>n.toLocaleString('de-DE');
const kr=n=>{const a=Math.abs(n);return a>=1e9?(n/1e9).toLocaleString('de-DE',{maximumFractionDigits:2})+' Mrd. Kr':a>=1e6?(n/1e6).toLocaleString('de-DE',{maximumFractionDigits:2})+' Mio. Kr':fmt(n)+' Kr'};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function stufe(z){for(const s of D.stufen){if(z>=s[0])return s}return D.stufen[D.stufen.length-1]}
function farbe(o,isB){if(modus==='zustand')return stufe(o[isB?4:3])[2];return isB?null:D.klassen[o[1]]}
function el(t,a){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e}
function setVB(){svg.setAttribute('viewBox',vb.join(' '));const s=vb[2]/box.clientWidth;document.querySelectorAll('#g-bhf [data-i]').forEach(c=>{const a=c.dataset.a==='anker';
 const z=Math.min(1.6,Math.max(0.55,Math.sqrt((voll||vb)[2]/vb[2])*0.55));const r=(a?4.4:3.4)*z*s;if(a){c.setAttribute('r',r)}else{const x=+c.dataset.x,y=+c.dataset.y;c.setAttribute('x',x-r);c.setAttribute('y',y-r);c.setAttribute('width',2*r);c.setAttribute('height',2*r)}});
 const w=document.querySelector('#g-wahl circle,#g-wahl rect');if(w){const r=8*s;if(w.tagName==='circle')w.setAttribute('r',r);else{w.setAttribute('x',+w.dataset.x-r);w.setAttribute('y',+w.dataset.y-r);w.setAttribute('width',2*r);w.setAttribute('height',2*r)}}}
function zeichnen(){
 const gG=svg.querySelector('#g-gebiete'), gS=svg.querySelector('#g-strecken'), gT=svg.querySelector('#g-treffer'), gB=svg.querySelector('#g-bhf');
 const grp={};D.gebiete.forEach(g=>{(grp[g[1]]=grp[g[1]]||[]).push(g[0])});let h='';
 for(const k in grp){const st=D.staaten[k]||{f:'#999'};const dim=staatWahl&&k!==staatWahl;   // je Teilstaat eine Gruppe: Deckkraft gilt einmal, keine inneren Linien
  h+=`<g opacity="${dim?0.05:0.17}" fill="${st.f}" stroke="${st.f}" stroke-width="1" vector-effect="non-scaling-stroke">`+grp[k].map(d=>`<path d="${d}" vector-effect="non-scaling-stroke"/>`).join('')+'</g>'}
 gG.innerHTML=h;
 const ord=['neben','gueter','haupt','hs'];let s='',t='';
 ord.forEach(kl=>{if(!an[kl])return;D.strecken.forEach((o,i)=>{if(o[1]!==kl)return;const dim=staatWahl&&o[4]!==staatWahl;
  s+=`<path d="${o[2]}" stroke="${farbe(o)}" stroke-width="${BREITE[kl]}" stroke-opacity="${dim?0.15:1}" fill="none" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`;
  if(!dim)t+=`<path d="${o[2]}" data-i="${i}" stroke="transparent" stroke-width="11" fill="none" vector-effect="non-scaling-stroke"/>`})});
 gS.innerHTML=s;gT.innerHTML=t;
 let b='';D.bahnhoefe.forEach((o,i)=>{if(!an[o[1]])return;const dim=staatWahl&&o[5]!==staatWahl;if(dim)return;
  const zf=stufe(o[4])[2];
  if(o[1]==='anker')b+=`<circle data-i="${i}" data-a="anker" cx="${o[2]}" cy="${o[3]}" r="1" fill="${modus==='zustand'?zf:'#fff'}" stroke="#1d2733" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`;
  else b+=`<rect data-i="${i}" data-a="umschlag" data-x="${o[2]}" data-y="${o[3]}" x="${o[2]}" y="${o[3]}" width="1" height="1" fill="${modus==='zustand'?zf:'#f3d9b8'}" stroke="#6b3d12" stroke-width="1.5" vector-effect="non-scaling-stroke"/>`});
 gB.innerHTML=b;markieren();setVB();
}
function markieren(){const g=svg.querySelector('#g-wahl');g.innerHTML='';if(!wahl)return;
 if(wahl.t==='s'){const o=D.strecken[wahl.i];g.innerHTML=`<path d="${o[2]}" stroke="#111" stroke-width="7" stroke-opacity=".35" fill="none" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`}
 else{const o=D.bahnhoefe[wahl.i];g.innerHTML=o[1]==='anker'?`<circle cx="${o[2]}" cy="${o[3]}" r="1" fill="none" stroke="#111" stroke-width="2.5" vector-effect="non-scaling-stroke"/>`
  :`<rect data-x="${o[2]}" data-y="${o[3]}" x="${o[2]}" y="${o[3]}" width="1" height="1" fill="none" stroke="#111" stroke-width="2.5" vector-effect="non-scaling-stroke"/>`}}
function zeigen(t,i){wahl={t,i};markieren();setVB();
 const o=t==='s'?D.strecken[i]:D.bahnhoefe[i];const z=t==='s'?o[3]:o[4];const st=stufe(z);const schl=t==='s'?o[4]:o[5];
 const name=t==='s'?o[6]:o[6];const art=t==='s'?({hs:'Schnellfahrstrecke',haupt:'Hauptstrecke',gueter:'Güterstrecke',neben:'Nebenstrecke'}[o[1]]):(o[7]||(o[1]==='anker'?'Ankerbahnhof':'Umschlagbahnhof'));
 const u=t==='s'?o[7]:o[8], m=t==='s'?o[8]:o[9];
 let h=`<h3>${esc(t==='s'?art+' '+name:name)}</h3><dl><dt>Art</dt><dd>${esc(art)}</dd><dt>Teilstaat</dt><dd>${esc((D.staaten[schl]||{}).n||'')}</dd>`;
 if(t==='s')h+=`<dt>Länge</dt><dd>${o[5].toLocaleString('de-DE')} km</dd>`;
 h+=`<dt>Zustand</dt><dd><b style="color:${st[2]}">${st[1]}</b> (${Math.round(z)} von 100)</dd><dt>Unterhalt</dt><dd>${kr(u)} je Monat</dd><dt>Modernisieren</dt><dd>${m>0?kr(m):'nicht nötig'}</dd></dl>`;
 if(C.kann&&m>0)h+=`<form method="post" action="${C.post}" onsubmit="return confirm('Für ${kr(m)} aus dem Fonds modernisieren?')"><input type="hidden" name="csrf" value="${C.csrf}">
  <input type="hidden" name="ids" value="${o[0]}"><input type="hidden" name="weiter" value="${C.weiter}?o=${o[0]}"><button class="btn" type="submit">${schl==='reich'?'Modernisieren':'Ergänzung: modernisieren'}</button></form>`;
 if(C.kann&&m>0){const v=svVerh(C.verh,schl,m*100);if(v)h+=`<p class="sv-v-${v.st}" style="font-size:13px;margin:8px 0 0">${esc(v.t)}</p>`}
 info.innerHTML=h}
function zoomAuf(b,rand){const w=b[2]-b[0],h=b[3]-b[1];const r=box.clientWidth/box.clientHeight;let W=w*(1+rand),H=h*(1+rand);if(W/H<r)W=H*r;else H=W/r;
 vb=[(b[0]+b[2])/2-W/2,(b[1]+b[3])/2-H/2,W,H];setVB()}
function zoom(f,cx,cy){const nw=vb[2]/f,nh=vb[3]/f;if(nw<2||nw>voll[2]*3)return;vb=[cx-(cx-vb[0])*nw/vb[2],cy-(cy-vb[1])*nh/vb[3],nw,nh];setVB()}
function pt(e){const r=svg.getBoundingClientRect();return[vb[0]+(e.clientX-r.left)/r.width*vb[2],vb[1]+(e.clientY-r.top)/r.height*vb[3]]}
function start(){
 box.querySelector('.sv-lade').remove();
 svg=el('svg',{});['g-gebiete','g-grenzen','g-strecken','g-wahl','g-treffer','g-bhf'].forEach(id=>svg.appendChild(el('g',{id})));box.prepend(svg);
 svg.querySelector('#g-grenzen').innerHTML=D.grenzen.map(d=>`<path d="${d}" fill="none" stroke="#2b3440" stroke-width="1.3" stroke-opacity=".8" vector-effect="non-scaling-stroke"/>`).join('');
 const b=[1e9,1e9,-1e9,-1e9];D.gebiete.forEach(g=>{b[0]=Math.min(b[0],g[2]);b[1]=Math.min(b[1],g[3]);b[2]=Math.max(b[2],g[4]);b[3]=Math.max(b[3],g[5])});
 zoomAuf(b,0.04);voll=vb.slice();zeichnen();
 // Bedienung
 const ptr=new Map();let ziehen=null,bewegt=false,pinch=null;
 svg.addEventListener('pointerdown',e=>{svg.setPointerCapture(e.pointerId);ptr.set(e.pointerId,[e.clientX,e.clientY]);bewegt=false;
  if(ptr.size===1)ziehen={x:e.clientX,y:e.clientY,vb:vb.slice()};else if(ptr.size===2){const p=[...ptr.values()];pinch={d:Math.hypot(p[0][0]-p[1][0],p[0][1]-p[1][1]),vb:vb.slice()};ziehen=null}});
 svg.addEventListener('pointermove',e=>{if(!ptr.has(e.pointerId)){hover(e);return}ptr.set(e.pointerId,[e.clientX,e.clientY]);const r=svg.getBoundingClientRect();
  if(pinch&&ptr.size===2){const p=[...ptr.values()];const d=Math.hypot(p[0][0]-p[1][0],p[0][1]-p[1][1]);const f=d/pinch.d;const mx=(p[0][0]+p[1][0])/2,my=(p[0][1]+p[1][1])/2;
   const cx=pinch.vb[0]+(mx-r.left)/r.width*pinch.vb[2],cy=pinch.vb[1]+(my-r.top)/r.height*pinch.vb[3];const nw=pinch.vb[2]/f,nh=pinch.vb[3]/f;
   vb=[cx-(mx-r.left)/r.width*nw,cy-(my-r.top)/r.height*nh,nw,nh];bewegt=true;setVB();return}
  if(ziehen){const dx=e.clientX-ziehen.x,dy=e.clientY-ziehen.y;if(Math.abs(dx)+Math.abs(dy)>3){bewegt=true;svg.classList.add('zieht')}
   vb=[ziehen.vb[0]-dx/r.width*vb[2],ziehen.vb[1]-dy/r.height*vb[3],vb[2],vb[3]];setVB()}});
 const ende=e=>{ptr.delete(e.pointerId);if(ptr.size<2)pinch=null;if(!ptr.size){svg.classList.remove('zieht');
  if(!bewegt){const t=document.elementFromPoint(e.clientX,e.clientY);if(t&&t.dataset&&t.dataset.i!==undefined){zeigen(t.closest('#g-bhf')?'b':'s',+t.dataset.i)}}ziehen=null}};
 svg.addEventListener('pointerup',ende);svg.addEventListener('pointercancel',ende);
 svg.addEventListener('pointerleave',()=>tip.style.display='none');
 svg.addEventListener('wheel',e=>{e.preventDefault();const p=pt(e);zoom(e.deltaY<0?1.25:0.8,p[0],p[1])},{passive:false});
 box.querySelectorAll('[data-zoom]').forEach(b=>b.onclick=()=>{const z=+b.dataset.zoom;if(!z){vb=voll.slice();setVB();return}zoom(z>0?1.5:1/1.5,vb[0]+vb[2]/2,vb[1]+vb[3]/2)});
 window.addEventListener('resize',()=>setVB());
 if(staatWahl){const b=[1e9,1e9,-1e9,-1e9];D.gebiete.forEach(g=>{if(g[1]!==staatWahl)return;b[0]=Math.min(b[0],g[2]);b[1]=Math.min(b[1],g[3]);b[2]=Math.max(b[2],g[4]);b[3]=Math.max(b[3],g[5])});
  if(b[0]<1e9)zoomAuf(b,0.12)}
 if(C.wahl){let i=D.strecken.findIndex(o=>o[0]===C.wahl);if(i>=0)zeigen('s',i);else{i=D.bahnhoefe.findIndex(o=>o[0]===C.wahl);if(i>=0)zeigen('b',i)}}
}
function hover(e){const t=e.target;if(t&&t.dataset&&t.dataset.i!==undefined){const b=!!t.closest('#g-bhf');const o=b?D.bahnhoefe[+t.dataset.i]:D.strecken[+t.dataset.i];
  const z=b?o[4]:o[3];const r=box.getBoundingClientRect();tip.textContent=(b?o[6]:o[6])+' · '+stufe(z)[1]+' ('+Math.round(z)+')';tip.style.display='block';
  tip.style.left=(e.clientX-r.left+12)+'px';tip.style.top=(e.clientY-r.top+12)+'px'}else tip.style.display='none'}
document.querySelectorAll('#sv-modus button').forEach(b=>b.onclick=()=>{modus=b.dataset.m;document.querySelectorAll('#sv-modus button').forEach(x=>x.classList.toggle('an',x===b));
 document.getElementById('sv-leg-z').style.display=modus==='zustand'?'flex':'none';if(D)zeichnen()});
document.querySelectorAll('[data-ebene]').forEach(c=>c.onchange=()=>{an[c.dataset.ebene]=c.checked?1:0;if(D)zeichnen()});
document.getElementById('sv-staat').onchange=e=>{staatWahl=e.target.value;if(!D)return;zeichnen();
 if(staatWahl){const b=[1e9,1e9,-1e9,-1e9];D.gebiete.forEach(g=>{if(g[1]!==staatWahl)return;b[0]=Math.min(b[0],g[2]);b[1]=Math.min(b[1],g[3]);b[2]=Math.max(b[2],g[4]);b[3]=Math.max(b[3],g[5])});
  if(b[0]<1e9)zoomAuf(b,0.12)}else{vb=voll.slice();setVB()}};
fetch(C.daten,{credentials:'same-origin'}).then(r=>r.json()).then(d=>{D=d;start()}).catch(()=>{box.querySelector('.sv-lade').textContent='Die Karte konnte nicht geladen werden.'});
})();
</script>"""


# ---------------------------------------------------------------- Listen

def _filter_objs(objs, q, arten):
    staat, kl, st, such = q.get("staat", ""), q.get("klasse", ""), q.get("stufe", ""), q.get("q", "").strip().lower()
    out = [o for o in objs if o["art"] in arten]
    if staat:
        out = [o for o in out if o["schl"] == staat]
    if kl:
        out = [o for o in out if (o["k"] if o["art"] == "strecke" else o["art"]) == kl]
    if st:
        out = [o for o in out if o["stufe"] == st]
    if such:
        out = [o for o in out if such in o["n"].lower()]
    sort = q.get("sort", "zustand")
    schl = {"zustand": lambda o: o["zustand"], "kosten": lambda o: -o["mod_kosten"], "name": lambda o: o["n"].lower(),
            "laenge": lambda o: -o.get("km", 0), "staat": lambda o: (o["staat"], o["zustand"])}.get(sort, lambda o: o["zustand"])
    return sorted(out, key=schl)


def _liste_seite(request, titel, aktiv, arten, klassen, spalte_km):
    con = request.app["db"]
    k = request["konto"]
    q = request.query
    alle = schiene.objekte(con)
    objs = _filter_objs(alle, q, arten)
    try:
        seite = max(1, int(q.get("seite", "1")))
    except ValueError:
        seite = 1
    teil = objs[(seite - 1) * SEITE: seite * SEITE]
    kann = darf_handeln(k)
    f = schiene.fonds(con)
    kl_opt = '<option value="">Alle</option>' + "".join(f'<option value="{esc(a)}"{" selected" if q.get("klasse") == a else ""}>{esc(b)}</option>' for a, b in klassen)
    st_opt = '<option value="">Alle</option>' + "".join(f'<option value="{st[1]}"{" selected" if q.get("stufe") == st[1] else ""}>{esc(st[2])}</option>' for st in schiene.STUFEN)
    so_opt = "".join(f'<option value="{a}"{" selected" if q.get("sort", "zustand") == a else ""}>{b}</option>' for a, b in
                     [("zustand", "Schlechtester Zustand zuerst"), ("kosten", "Teuerste Modernisierung zuerst"), ("name", "Name")]
                     + ([("laenge", "Längste zuerst")] if spalte_km else []) + [("staat", "Teilstaat")])
    filt = (f'<form class="sv-filter" method="get"><label>Teilstaat<select name="staat">{_staat_optionen(alle, q.get("staat", ""))}</select></label>'
            f'<label>Art<select name="klasse">{kl_opt}</select></label><label>Zustand<select name="stufe">{st_opt}</select></label>'
            f'<label>Sortierung<select name="sort">{so_opt}</select></label><label>Name<input type="search" name="q" value="{esc(q.get("q", ""))}" placeholder="z. B. Hamburg"></label>'
            f'<button class="btn zweit" type="submit">{ic("search")}Anzeigen</button></form>')
    zeilen = []
    for o in teil:
        box = (f'<input type="checkbox" name="ids" value="{esc(o["id"])}" data-k="{o["mod_kosten"]}" data-s="{esc(o["schl"])}" aria-label="Auswählen">'
               if kann and o["mod_kosten"] > 0 else "")
        name = f'<a href="{PFAD}schiene/?o={esc(o["id"])}">{esc(o["n"])}</a>'
        z = ([box] if kann else []) + [name, esc(_ksym(o)), esc(o["staat"])] + ([_zahl(o["km"], 1) + " km"] if spalte_km else []) + [
            _zustand_html(o["zustand"]), mark_kurz(o["unterhalt"]), mark_kurz(o["mod_kosten"]) if o["mod_kosten"] else "–"]
        zeilen.append(z)
    kopf = ([""] if kann else []) + ["Name", "Art", "Teilstaat"] + (["Länge"] if spalte_km else []) + ["Zustand", "Unterhalt / Monat", "Modernisieren"]
    seiten = ""
    n_seiten = max(1, (len(objs) + SEITE - 1) // SEITE)
    if n_seiten > 1:
        def url(nr):
            p = dict(q)
            p["seite"] = str(nr)
            return "?" + urlencode(p)
        seiten = ('<p class="seiten">' + (f'<a class="btn zweit" href="{url(seite - 1)}">Zurück</a> ' if seite > 1 else "")
                  + f"Seite {seite} von {n_seiten}" + (f' <a class="btn zweit" href="{url(seite + 1)}">Weiter</a>' if seite < n_seiten else "") + "</p>")
    summe = (f'<p class="text">{_zahl(len(objs))} Treffer' + (f', zusammen {_zahl(sum(o["km"] for o in objs))} km' if spalte_km else "")
             + f'. Unterhalt zusammen {mark_kurz(sum(o["unterhalt"] for o in objs))} je Monat, alle modernisieren {mark_kurz(sum(o["mod_kosten"] for o in objs))}.</p>')
    tab = amt.tabelle(kopf, zeilen, "Keine Treffer.")
    weiter = request.path_qs
    if kann:
        tab = auswahl_form(PFAD + "schiene/modernisieren", request["csrf"], weiter, tab, f["saldo"], verh=_verh_daten(con, alle),
                           knopf="Auswahl modernisieren")
    inhalt = (_kopf(titel, "Reichsamt für Eisenbahnverkehr · Schienen- und Eisenbahnwesen", "route" if spalte_km else "building") + amt.meldung(request)
              + filt + summe + tab + seiten)
    return _seite(request, titel, aktiv, inhalt)


def _verh_daten(con, objs=None):
    """Für die Auswahl-Leiste und die Karte: {schl: [eingezahlt, rückfluss, Name, Fairness-Verfall, Netz], '_s': Schnitt} (Heller)."""
    inv = schiene.investitionen(con, objs=objs)
    d = {schl: [x["eingezahlt"], x["rueckfluss"], x["name"], round(x["verfall"], 2), round(x["netz"] or 0)]
         for schl, x in inv.items() if not schl.startswith("_")}
    d["_s"] = inv["_schnitt"]
    d["_g"] = [schiene.GRENZE_SCHNITT, schiene.GRENZE_HOCH]
    return d


def auswahl_form(aktion, csrf, weiter, tabelle, fonds_saldo, verh=None, offen=None, ziel=None, knopf="Auswahl modernisieren"):
    """Tabelle mit Kontrollkästchen (name=ids, data-k = Kosten, data-s = Haushalt) und Leiste: Summe, Fonds, offene Pflicht oder Verhältnismäßigkeit."""
    attr = (f' data-verh="{esc(json.dumps(verh))}"' if verh else "") + (f' data-offen="{offen}"' if offen is not None else "")
    return (f'<form method="post" action="{esc(aktion)}" id="sv-wahl-form"{attr}><input type="hidden" name="csrf" value="{esc(csrf)}">'
            f'<input type="hidden" name="weiter" value="{esc(weiter)}">' + (f'<input type="hidden" name="ziel" value="{esc(ziel)}">' if ziel else "") + tabelle
            + f'<div class="sv-auswahl"><span id="sv-wahl-text">Nichts ausgewählt</span><span class="raum"></span><span>Fonds: {mark_kurz(fonds_saldo)}</span>'
              f'<button class="btn" type="submit" id="sv-wahl-knopf" disabled>{ic("wrench")}{esc(knopf)}</button><div id="sv-wahl-verh" class="sv-verh"></div></div></form>'
            + AUSWAHL_JS)


VERH_JS = r"""function svVerh(V,schl,betrag){if(!V)return null;if(schl==='reich')return{st:'reich',t:'Reichsunmittelbare Territorien: zählt für die Pflicht des Reiches.'};
const x=V[schl],S=V._s;if(!x||!x[0]||!S)return{st:'unbekannt',t:(x?x[2]+': ':'')+'noch keine Einzahlungen bekannt.'};
const vor=x[1]/x[0],nach=(x[1]+betrag)/x[0],rel=nach/S,g=V._g||[1.15,1.5];const st=rel<=g[0]?'ok':rel<=g[1]?'hoch':'zu_hoch';
const z=v=>v.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2});
let t=x[2]+': je eingezahlter Krone flössen '+z(nach)+' Kr zurück (bisher '+z(vor)+', Schnitt '+z(S)+') – '+Math.round(rel*100)+' % des Schnitts. '+
({ok:'Verhältnismäßig.',hoch:'Über dem Schnitt.',zu_hoch:'Unverhältnismäßig.'}[st]);if(x[3]>0)t+=' Zahlt im Vergleich zu wenig ein.';if(x[4]&&x[4]<40)t+=' Netz marode.';return{st,t}}"""

AUSWAHL_JS = """<script>""" + VERH_JS + """
(function(){const f=document.getElementById('sv-wahl-form');if(!f)return;const t=document.getElementById('sv-wahl-text'),k=document.getElementById('sv-wahl-knopf'),
vb=document.getElementById('sv-wahl-verh');const V=f.dataset.verh?JSON.parse(f.dataset.verh):null,offen=f.dataset.offen!==undefined?+f.dataset.offen:null;
const kr=n=>{n=n/100;return n>=1e9?(n/1e9).toLocaleString('de-DE',{maximumFractionDigits:2})+' Mrd. Kr':n>=1e6?(n/1e6).toLocaleString('de-DE',{maximumFractionDigits:2})+' Mio. Kr':Math.round(n).toLocaleString('de-DE')+' Kr'};
function neu(){const c=[...f.querySelectorAll('input[name=ids]:checked')];const s=c.reduce((a,x)=>a+(+x.dataset.k),0);
let txt=c.length?c.length+' ausgewählt · '+kr(s):'Nichts ausgewählt',zu=false;
if(offen!==null){const mx=c.reduce((a,x)=>Math.max(a,+x.dataset.k),0);zu=c.length&&(s-mx>=offen);txt+=' · offene Pflicht '+kr(offen)+(zu?' – zu viel ausgewählt':'')}
t.textContent=txt;t.className=zu?'sv-rot':'';k.disabled=!c.length||zu;f.dataset.s=kr(s);
if(vb){const je={};c.forEach(x=>{je[x.dataset.s]=(je[x.dataset.s]||0)+(+x.dataset.k)});const h=[];
 for(const schl in je){const v=svVerh(V,schl,je[schl]);if(v)h.push('<span class="sv-v-'+v.st+'">'+v.t.replace(/[&<>]/g,'')+'</span>')}vb.innerHTML=h.join('')}}
f.addEventListener('change',neu);f.addEventListener('submit',e=>{if(!confirm('Auswahl für '+f.dataset.s+' aus dem Fonds modernisieren?'))e.preventDefault()});neu()})();</script>"""


@_zugang
async def strecken_seite(request):
    return _liste_seite(request, "Strecken", "s-strecken", ("strecke",), [(k, v["name"]) for k, v in schiene.KLASSEN.items()], True)


@_zugang
async def bahnhoefe_seite(request):
    return _liste_seite(request, "Bahnhöfe", "s-bhf", ("anker", "umschlag"), [(k, v["name"]) for k, v in schiene.BAHNHOF.items()], False)


# ---------------------------------------------------------------- Modernisierung

def _pflicht_status(x, aktiv):
    if not aktiv:
        return "–"
    if x["offen"] <= 0:
        return '<span class="status s-ok">Erfüllt</span>'
    if x["uebertrag"] > 0:
        return f'<span class="status s-nein">Rückstand {mark_kurz(x["uebertrag"])}</span>'
    return '<span class="status s-offen">Offen</span>'


def _quartal_tabelle(con, schl=None):
    if schl:
        rows = con.execute("SELECT turnus, pflicht, uebertrag, bezahlt, rueckstand, abgeschlossen FROM sv_turnus_ts WHERE schl=? ORDER BY turnus DESC LIMIT 12",
                           (schl,)).fetchall()
    else:
        rows = con.execute("SELECT turnus, SUM(pflicht), SUM(uebertrag), SUM(bezahlt), SUM(rueckstand), MIN(abgeschlossen), "
                           "SUM(CASE WHEN rueckstand>0 THEN 1 ELSE 0 END) FROM sv_turnus_ts GROUP BY turnus ORDER BY turnus DESC LIMIT 12").fetchall()
    z = []
    for r in rows:
        bez = r[3] if r[3] is not None else schiene.bezahlt_im(con, r[0], schl)
        erg = ("läuft" if r[5] is None else (f'<span class="sv-rot">Rückstand {mark(r[4])}' + (f' ({r[6]} Haushalte)' if not schl else "") + "</span>")
               if r[4] else '<span class="sv-ok">erfüllt</span>')
        z.append([esc(schiene.quartal_text(r[0])), mark(r[1]), mark(r[2]), mark(bez), erg])
    return amt.tabelle(["Quartal", "Pflicht", "Übertrag", "Modernisiert", "Ergebnis"], z, "Noch kein Quartal.")


def _mod_verlauf(con, schl=None, n=100):
    sql = "SELECT * FROM sv_modernisierungen" + (" WHERE schl=?" if schl else "") + " ORDER BY id DESC LIMIT ?"
    namen = schiene_namen(con)
    zm = [[amt.zeit_lesbar(m["zeit"]), esc(m["name"]), esc(namen.get(m["schl"], m["schl"])),
           "Pflicht" if m["rolle"] == "pflicht" else '<b>Ergänzung</b>', f'{round(m["zustand_vor"])} → 100', mark(m["kosten"]), esc(m["autor_name"])]
          for m in con.execute(sql, ((schl, n) if schl else (n,)))]
    return amt.tabelle(["Zeit", "Anlage", "Haushalt", "Art", "Zustand", "Kosten", "Veranlasst von"], zm, "Noch nichts modernisiert.")


def schiene_namen(con):
    namen = {"reich": "Reichsunmittelbare Territorien"}
    for g, (schl, name) in schiene.staat_von_gebiet(con).items():
        namen.setdefault(schl, name)
    return namen


@_zugang
async def modernisierung_seite(request):
    con = request.app["db"]
    k = request["konto"]
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    t = schiene.turnus_stand(con, s, objs)
    f = schiene.fonds(con)
    kann = darf_handeln(k)
    namen = schiene_namen(con)
    je_obj = schiene.nach_staat(objs)
    if t["aktiv"]:
        fort = min(1.0, t["bezahlt"] / t["soll"]) if t["soll"] else 1.0
        kopf = (f'<div class="kennzahlen"><div><b>{mark_kurz(t["pflicht"])}</b>Pflicht aller Haushalte</div><div><b>{mark_kurz(t["uebertrag"])}</b>Übertrag aus Vorquartalen</div>'
                f'<div><b>{mark_kurz(t["bezahlt"])}</b>Schon modernisiert</div><div><b>{mark_kurz(t["offen"])}</b>Noch offen bis {t["ende"].strftime("%d.%m.%Y")}</div>'
                f'<div><b>{mark_kurz(f["saldo"])}</b>Im Fonds</div></div><div class="sv-fort"><i style="width:{fort * 100:.1f}%"></i></div>'
                f'<p class="text">{esc(t["text"])}: {_pz(fort)} der Pflicht erfüllt.</p>')
    else:
        kopf = (f'<div class="hinweis">Die Modernisierungspflicht beginnt mit dem {esc(t["text"])}.</div><div class="kennzahlen"><div><b>{mark_kurz(f["saldo"])}</b>Im Fonds</div>'
                f'<div><b>{mark_kurz(sum(o["pflicht"] for o in objs))}</b>Pflicht je Quartal, alle Haushalte (nach heutigem Netz)</div></div>')
    erkl = ('<p class="text">Jeder Teilstaat modernisiert sein eigenes Netz selbst (Schatzamt → Mein Teilstaat → Land → Verkehr); bezahlt wird aus dem Fonds, '
            'höchstens bis zu seiner offenen Pflicht. Was in einem Quartal offen bleibt, kommt auf das nächste oben drauf, und das Netz des Teilstaats verfällt schneller. '
            'Die Pflicht der Reichsunmittelbaren Territorien erfüllt die Reichsbehörde. Darüber hinaus kann der Generaldirektor in jedem Teilstaat '
            f'<a href="{PFAD}teilstaaten/">Ergänzungen</a> veranlassen.</p>')
    zeilen = []
    for schl in sorted(je_obj, key=lambda x: (x != "reich", namen.get(x, x))):
        x = t["je"].get(schl) or {"pflicht": sum(o["pflicht"] for o in je_obj[schl]), "uebertrag": 0, "soll": 0, "bezahlt": 0, "offen": 0}
        fort = min(1.0, x["bezahlt"] / x["soll"]) if x["soll"] else (1.0 if t["aktiv"] else 0)
        zeilen.append([f'<a href="{PFAD}teilstaaten/{esc(schl)}/">{esc(namen.get(schl, schl))}</a>', mark_kurz(x["pflicht"]), mark_kurz(x["uebertrag"]),
                       mark_kurz(x["bezahlt"]), mark_kurz(x["offen"]), f'<span class="sv-zb" style="width:90px"><i style="width:{fort * 100:.0f}%;background:var(--kopf)"></i></span>',
                       _pflicht_status(x, t["aktiv"])])
    tabelle = amt.tabelle(["Haushalt", "Pflicht", "Übertrag", "Modernisiert", "Offen", "Fortschritt", "Stand"], zeilen)
    # Pflicht der Reichsunmittelbaren Territorien (Reichsbehörde)
    reich = je_obj.get("reich", [])
    xr = t["je"].get("reich", {"offen": 0})
    ziel = xr["offen"] if t["aktiv"] else sum(o["pflicht"] for o in reich)
    vor, summe = schiene.vorschlag(reich, ziel)
    zv = [[esc(o["n"]), esc(_ksym(o)), _zustand_html(o["zustand"]), mark_kurz(o["mod_kosten"])] for o in vor[:100]]
    reich_html = (f'<h2>Pflicht der Reichsunmittelbaren Territorien</h2><p class="text">Vorschlag für {"die offene Pflicht" if t["aktiv"] else "eine Quartalspflicht"} '
                  f'({mark_kurz(summe)}): zuerst die maroden Anlagen, Schnellfahrstrecken und Ankerbahnhöfe vorn.</p>'
                  + amt.tabelle(["Name", "Art", "Zustand", "Kosten"], zv, "Nichts offen.") + (f'<p class="text">… und {len(vor) - 100} weitere.</p>' if len(vor) > 100 else ""))
    if kann and vor:
        ok = f["saldo"] >= summe
        reich_html += (f'<form method="post" action="{PFAD}schiene/modernisieren" onsubmit="return confirm(\'Vorschlag für {mark_kurz(summe)} aus dem Fonds modernisieren?\')">'
                       f'<input type="hidden" name="csrf" value="{esc(request["csrf"])}"><input type="hidden" name="weiter" value="{PFAD}schiene/modernisierung/">'
                       + "".join(f'<input type="hidden" name="ids" value="{esc(o["id"])}">' for o in vor)
                       + f'<p><button class="btn" type="submit"{"" if ok else " disabled"}>{ic("wrench")}Vorschlag modernisieren</button>'
                       + ("" if ok else f' <span class="sv-rot">Der Fonds reicht dafür nicht ({mark_kurz(f["saldo"])}).</span>') + "</p></form>")
    inhalt = (_kopf("Modernisierung", "Reichsamt für Eisenbahnverkehr · Pflicht je Haushalt, Turnus von drei Monaten", "wrench") + amt.meldung(request) + kopf + erkl
              + f'<h2>{esc(t["text"])} – Pflicht je Haushalt</h2>' + tabelle + reich_html
              + "<h2>Quartale</h2>" + _quartal_tabelle(con) + "<h2>Zuletzt modernisiert</h2>" + _mod_verlauf(con))
    return _seite(request, "Modernisierung", "s-mod", inhalt)


async def modernisieren(request):
    k = await anmeldung.konto(request)
    form = await request.post()
    import secrets
    if not k or not secrets.compare_digest(str(form.get("csrf", "")), request["csrf"] or ""):
        raise web.HTTPForbidden(text="Ungültige Anfrage.")
    if not darf_handeln(k):
        raise web.HTTPForbidden(text="Modernisieren dürfen der Generaldirektor für das Verkehrswesen, der Kronkanzler und der Kaiser.")
    weiter = str(form.get("weiter", "")) or PFAD + "schiene/"
    if not weiter.startswith(PFAD):
        weiter = PFAD + "schiene/"
    basis, _, rest = weiter.partition("?")
    from urllib.parse import parse_qsl
    q = [(a, b) for a, b in parse_qsl(rest) if a not in ("m", "f")]
    con = request.app["db"]
    ids = form.getall("ids", [])
    try:   # Hinweis zur Verhältnismäßigkeit (Ergänzungen in Teilstaaten), vor dem Buchen berechnet
        objs = {o["id"]: o for o in schiene.objekte(con)}
        je = {}
        for i in ids:
            if i in objs and objs[i]["schl"] != "reich":
                je[objs[i]["schl"]] = je.get(objs[i]["schl"], 0) + objs[i]["mod_kosten"]
        inv = schiene.investitionen(con, objs=list(objs.values())) if je else {}
        warn = [schiene.verhaeltnis(inv, schl, b) for schl, b in je.items()]
        warn = [w["text"].split(" – ")[0].replace("Je eingezahlter", inv[schl]["name"] + ": je eingezahlter") for w, schl in zip(warn, je) if w["stufe"] == "zu_hoch"]
    except Exception:
        log.exception("Verhältnismäßigkeit")
        warn = []
    try:
        n, summe = schiene.modernisieren(con, k, ids)
        q.append(("m", f"{n} {'Anlage' if n == 1 else 'Anlagen'} für {mark(summe)} modernisiert."
                       + (" Hinweis – unverhältnismäßig: " + "; ".join(warn) + "." if warn else "")))
    except geld.Fehler as e:
        request.app["db"].rollback()
        q += [("m", str(e)), ("f", "1")]
    raise web.HTTPSeeOther(basis + "?" + urlencode(q))


# ---------------------------------------------------------------- Investitionen der Teilstaaten (Generaldirektor)

def _quote(x):
    return "–" if x is None else f"{x:.2f} Kr".replace(".", ",")


@_zugang
async def teilstaaten_seite(request):
    con = request.app["db"]
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    inv = schiene.investitionen(con, s, objs)
    t = schiene.turnus_stand(con, s, objs)
    schnitt = inv["_schnitt"]
    zeilen = []
    for schl, x in sorted(((a, b) for a, b in inv.items() if not a.startswith("_")), key=lambda ab: (ab[0] != "reich", ab[1]["name"])):
        rel = (x["quote"] / schnitt) if (x["quote"] is not None and schnitt and schl != "reich") else None
        st = ("" if rel is None else '<span class="status s-ok">Im Rahmen</span>' if rel <= schiene.GRENZE_SCHNITT else
              '<span class="status s-offen">Über dem Schnitt</span>' if rel <= schiene.GRENZE_HOCH else '<span class="status s-nein">Weit über dem Schnitt</span>')
        pf = t["je"].get(schl)
        zeilen.append([f'<a href="{PFAD}teilstaaten/{esc(schl)}/">{esc("Reichsunmittelbare Territorien" if schl == "reich" else x["name"])}</a>',
                       mark_kurz(x["eingezahlt"]), mark_kurz(x["anspruch"]), mark_kurz(x["pflicht"]), mark_kurz(x["ergaenzung"]),
                       _quote(x["quote"]), (_pz(rel) if rel is not None else "–"), st,
                       (_pflicht_status(pf, t["aktiv"]) if pf else "–")])
    zeitraum = ("Prognose für einen Monat nach dem geltenden Haushalt (es gab noch keinen Monatslauf)" if inv["_prognose"]
                else "seit dem ersten Monatslauf")
    inhalt = (_kopf("Investitionen der Teilstaaten", "Reichsbehörde für das Verkehrswesen · Was jeder Haushalt einzahlt und was in ihn zurückfließt", "landmark")
              + amt.meldung(request)
              + f'<p class="text">Eingezahlt ist der Etat „Transportwesen“, der in den Fonds geflossen ist. Zurück fließt, was das eigene Netz braucht '
                f'(Anspruch: Unterhalt und die anteilige Modernisierungspflicht – egal, wann der Teilstaat sie erledigt), dazu die Ergänzungen der Reichsbehörde. '
                f'Zeitraum: {esc(zeitraum)}. Schnitt der Teilstaaten: '
                f'<b>{_quote(schnitt)}</b> je eingezahlter Krone. Eine Ergänzung gilt bis {round(schiene.GRENZE_SCHNITT * 100)} % des Schnitts als verhältnismäßig.</p>'
              + amt.tabelle(["Haushalt", "Eingezahlt", "Anspruch", "Modernisiert", "Ergänzungen", "Rückfluss je Kr", "Im Vergleich", "Bewertung",
                             "Pflicht " + t["turnus"]], zeilen))
    return _seite(request, "Teilstaaten", "v-ts", inhalt)


@_zugang
async def teilstaat_seite(request):
    con = request.app["db"]
    k = request["konto"]
    schl = request.match_info["schl"]
    s = schiene.einstellungen(con)
    objs = schiene.objekte(con, s)
    eigene = [o for o in objs if o["schl"] == schl]
    if not eigene:
        raise web.HTTPNotFound(text="Kein Schienennetz in diesem Haushalt.")
    inv = schiene.investitionen(con, s, objs)
    x = inv.get(schl) or {"name": eigene[0]["staat"], "eingezahlt": 0, "unterhalt": 0, "anspruch": 0, "pflicht": 0, "ergaenzung": 0, "rueckfluss": 0,
                          "quote": None, "verfall": 0}
    name = "Reichsunmittelbare Territorien" if schl == "reich" else eigene[0]["staat"]
    t = schiene.turnus_stand(con, s, objs, schl)
    kz = [("Eingezahlt", mark_kurz(x["eingezahlt"])), ("Anspruch (Unterhalt + Pflicht)", mark_kurz(x["anspruch"])), ("Pflicht schon modernisiert", mark_kurz(x["pflicht"])),
          ("Ergänzungen der Reichsbehörde", mark_kurz(x["ergaenzung"])), ("Rückfluss je eingezahlter Krone", _quote(x["quote"])),
          ("Schnitt der Teilstaaten", _quote(inv["_schnitt"])), ("Netzzustand", f'{round(schiene.netzindex(eigene))} / 100')]
    v0 = schiene.verhaeltnis(inv, schl, 0)
    marode = [o for o in eigene if o["stufe"] == "marode"]
    beispiele = []
    for betrag in sorted({sum(o["mod_kosten"] for o in marode), max((o["mod_kosten"] for o in eigene), default=0), int(x["eingezahlt"] * 0.25)} - {0}):
        v = schiene.verhaeltnis(inv, schl, betrag)
        if v.get("rel") is not None:
            beispiele.append([mark_kurz(betrag), _quote(v["quote_nach"]), _pz(v["rel"]),
                              {"ok": '<span class="status s-ok">Verhältnismäßig</span>', "hoch": '<span class="status s-offen">Über dem Schnitt</span>',
                               "zu_hoch": '<span class="status s-nein">Unverhältnismäßig</span>'}[v["stufe"]]])
    pf = (f'<p class="text">{esc(t["text"])}: Pflicht {mark(t["pflicht"])}, Übertrag {mark(t["uebertrag"])}, modernisiert {mark(t["bezahlt"])}, '
          f'<b>offen {mark(t["offen"])}</b> bis {t["ende"].strftime("%d.%m.%Y")}.</p>' if t["aktiv"] else
          f'<p class="text">Die Modernisierungspflicht beginnt mit dem {esc(t["text"])}.</p>')
    km = sum(o["km"] for o in eigene if o["art"] == "strecke")
    inhalt = (_kopf(name, "Investitionen und Netz · Ergänzungen der Reichsbehörde", "landmark") + amt.meldung(request)
              + f'<div class="kennzahlen">{"".join(f"<div><b>{esc(v)}</b>{esc(t_)}</div>" for t_, v in kz)}</div>'
              + (f'<div class="warnung">{esc(v0["text"])}</div>' if v0.get("stufe") in ("hoch", "zu_hoch") else
                 f'<div class="hinweis">{esc(v0["text"])}</div>' if v0.get("text") else "")
              + "<h2>Modernisierungspflicht</h2>" + pf
              + (("<h2>Was wäre eine Ergänzung?</h2><p class=\"text\">So verändert eine Ergänzung den Rückfluss je eingezahlter Krone:</p>"
                  + amt.tabelle(["Ergänzung", "Rückfluss je Kr danach", "Im Vergleich zum Schnitt", "Bewertung"], beispiele)) if beispiele and schl != "reich" else "")
              + f'<h2>Netz</h2><p class="text">{_zahl(km)} km Strecke, {sum(o["art"] == "anker" for o in eigene)} Ankerbahnhöfe, '
                f'{sum(o["art"] == "umschlag" for o in eigene)} Umschlagbahnhöfe; davon marode: {len(marode)} Anlagen ({mark_kurz(sum(o["mod_kosten"] for o in marode))} zu modernisieren).</p>'
              + f'<p><a class="btn" href="{PFAD}schiene/strecken/?{urlencode({"staat": schl})}">{ic("route")}Strecken auswählen</a> '
                f'<a class="btn zweit" href="{PFAD}schiene/bahnhoefe/?{urlencode({"staat": schl})}">{ic("building")}Bahnhöfe auswählen</a> '
                f'<a class="btn zweit" href="{PFAD}schiene/?staat={esc(schl)}">{ic("map")}Auf der Netzkarte</a></p>'
              + "<h2>Quartale</h2>" + _quartal_tabelle(con, schl) + "<h2>Modernisierungen</h2>" + _mod_verlauf(con, schl, 50))
    return _seite(request, name, "v-ts", inhalt)


# ---------------------------------------------------------------- Mein Teilstaat → Land → Verkehr (Schatzamt)

TS_POST = "/schatzamt/teilstaat/verkehr/modernisieren"


def ts_zeile(con, schl):
    """Zeile für „Auf einen Blick“ (Mein Teilstaat): (Klasse, Text, Zusatz) oder None."""
    try:
        t = schiene.turnus_stand(con, schl=schl)
    except Exception:
        log.exception("Verkehr: Turnus")
        return None
    if not t["aktiv"] or not t["soll"]:
        return None
    if t["offen"] <= 0:
        return ("ok", f"<b>Schienennetz:</b> Modernisierungspflicht für das {esc(t['text'])} erfüllt.", "")
    from datetime import date
    knapp = (t["ende"] - date.today()).days <= 31
    return ("warn" if (knapp or t["uebertrag"]) else "",
            f"<b>Schienennetz:</b> Modernisierungspflicht – noch {esc(mark(t['offen']))} offen bis {t['ende'].strftime('%d.%m.%Y')}.",
            ("Darin ist ein Rückstand aus dem Vorquartal: Das Netz verfällt schneller. " if t["uebertrag"] else "")
            + "Bezahlt wird aus dem Fonds für das Transportwesen; was offen bleibt, kommt auf das nächste Quartal oben drauf.")


def ts_markierung(con, schl):
    z = ts_zeile(con, schl)
    return bool(z and z[0] == "warn")


def ts_rumpf(request, k, con, sid, liste=None):
    """Abschnitt „Verkehr“ im Reiter Land: eigenes Schienennetz, Beitrag, Fairness, Modernisierungspflicht (selbst auslösen, Geld aus dem Fonds)."""
    import etatplan
    schl = "ts-" + sid
    s = schiene.einstellungen(con)
    alle = schiene.objekte(con, s)
    objs = sorted((o for o in alle if o["schl"] == schl), key=lambda o: o["zustand"])
    if not objs:
        return '<h2>Verkehr</h2><p class="sa-hinweis">In diesem Teilstaat liegt kein Schienennetz des Reiches.</p>'
    t = schiene.turnus_stand(con, s, alle, schl)
    f = schiene.fonds(con)
    darf = etatplan.darf_aendern(con, k, schl, "verkehr")
    if liste is None:
        import aufkommen
        liste = aufkommen.berechnen(con)
    bew = schiene.bewertung(con, liste, s, alle)
    z = next((z for z in bew["zeilen"] if z["schl"] == schl), None)
    km = sum(o["km"] for o in objs if o["art"] == "strecke")
    unterhalt = sum(o["unterhalt"] for o in objs)
    kz = [("Streckennetz", f"{_zahl(km)} km"), ("Anker- / Umschlagbahnhöfe", f'{sum(o["art"] == "anker" for o in objs)} / {sum(o["art"] == "umschlag" for o in objs)}'),
          ("Zustand", f"{round(schiene.netzindex(objs))} / 100"), ("Unterhalt je Monat (aus dem Fonds)", mark_kurz(unterhalt)),
          ("Ihr Transportetat je Monat (in den Fonds)", mark_kurz(z["beitrag"]) if z else "–")]
    if z and z["verhaeltnis"] is not None:
        kz.append(("Im Vergleich zum Schnitt", _pz(z["verhaeltnis"])))
    teile = [f'<h2>{ic("train-front")} Verkehr · Schienennetz</h2>',
             '<p class="az">Ihr Etat „Transportwesen“ fließt jeden Monat in den gemeinsamen Fonds für das Transportwesen des Reiches. Daraus wird der Unterhalt '
             'Ihres Netzes automatisch bezahlt. Die regelmäßige Modernisierung übernimmt der Teilstaat selbst: Jedes Quartal muss er Anlagen im Wert von '
             f'{_zahl(float(s["pflicht"]), 1)} % seines Netzes modernisieren – bezahlt ebenfalls aus dem Fonds.</p>',
             f'<div class="kennzahlen">{"".join(f"<div><b>{esc(v)}</b>{esc(t_)}</div>" for t_, v in kz)}</div>']
    if z and z["verfall"] > 0:
        teile.append(f'<div class="warnung"><b>Zu geringer Beitrag.</b> Im Verhältnis zu seinem Netz zahlt der Teilstaat nur {_pz(z["verhaeltnis"])} des Schnitts '
                     f'aller Teilstaaten ein. Wer sich auf Kosten der anderen ausruht, dessen Infrastruktur verfällt schneller: '
                     f'−{_zahl(z["verfall"], 1)} Zustandspunkte im Monat zusätzlich. Abhilfe: den Etat „Transportwesen“ erhöhen.</div>')
    if t["aktiv"]:
        fort = min(1.0, t["bezahlt"] / t["soll"]) if t["soll"] else 1.0
        teile.append(f'<h3>Modernisierungspflicht · {esc(t["text"])}</h3><div class="kennzahlen"><div><b>{mark_kurz(t["pflicht"])}</b>Pflicht</div>'
                     f'<div><b>{mark_kurz(t["uebertrag"])}</b>Übertrag (Rückstand)</div><div><b>{mark_kurz(t["bezahlt"])}</b>Schon modernisiert</div>'
                     f'<div><b>{mark_kurz(t["offen"])}</b>Offen bis {t["ende"].strftime("%d.%m.%Y")}</div></div>'
                     f'<div class="sv-fort"><i style="width:{fort * 100:.1f}%"></i></div>')
        if t["uebertrag"]:
            teile.append('<div class="warnung">Aus dem Vorquartal ist Pflicht offen geblieben. Solange der Rückstand besteht, verfällt Ihr Netz schneller.</div>')
    else:
        teile.append(f'<div class="hinweis">Die Modernisierungspflicht beginnt mit dem {esc(t["text"])}: Dann sind je Quartal '
                     f'{mark(sum(o["pflicht"] for o in objs))} fällig.</div>')
    kann = darf and t["aktiv"] and t["offen"] > 0
    weiter = f"/schatzamt/teilstaat/land/?ziel={schl}#verkehr"
    if kann:
        vor, summe = schiene.vorschlag(objs, t["offen"])
        ok = f["saldo"] >= summe
        teile.append(f'<form method="post" action="{TS_POST}" onsubmit="return confirm(\'Vorschlag für {mark_kurz(summe)} aus dem Fonds modernisieren?\')">'
                     f'<input type="hidden" name="csrf" value="{esc(request["csrf"])}"><input type="hidden" name="ziel" value="{schl}">'
                     f'<input type="hidden" name="weiter" value="{esc(weiter)}">' + "".join(f'<input type="hidden" name="ids" value="{esc(o["id"])}">' for o in vor)
                     + f'<p><button class="btn" type="submit"{"" if ok else " disabled"}>{ic("wrench")}Vorschlag modernisieren: {len(vor)} '
                       f'{"Anlage" if len(vor) == 1 else "Anlagen"} für {mark_kurz(summe)}</button> <span class="az">Marode zuerst, wichtige Strecken vorn.</span>'
                     + ("" if ok else ' <span class="sv-rot">Der Fonds reicht zurzeit nicht.</span>') + "</p></form>")
    elif darf and t["aktiv"]:
        teile.append('<p class="sa-hinweis">Die Pflicht dieses Quartals ist erfüllt. Weitere Modernisierungen veranlasst bei Bedarf die Reichsbehörde für das '
                     'Verkehrswesen.</p>')
    alle_zeigen = request.query.get("sv") == "alle"
    zeig = objs if alle_zeigen else objs[:40]
    zeilen = []
    for o in zeig:
        box = ([f'<input type="checkbox" name="ids" value="{esc(o["id"])}" data-k="{o["mod_kosten"]}" data-s="{schl}" aria-label="Auswählen">'
                if o["mod_kosten"] > 0 else ""] if kann else [])
        zeilen.append(box + [esc(o["n"]), esc(_ksym(o)), (_zahl(o["km"], 1) + " km") if o["art"] == "strecke" else "–", _zustand_html(o["zustand"]),
                             mark_kurz(o["unterhalt"]), mark_kurz(o["mod_kosten"]) if o["mod_kosten"] else "–"])
    tab = amt.tabelle(([""] if kann else []) + ["Anlage", "Art", "Länge", "Zustand", "Unterhalt / Monat", "Modernisieren"], zeilen)
    if kann:
        tab = auswahl_form(TS_POST, request["csrf"], weiter, tab, f["saldo"], offen=t["offen"], ziel=schl, knopf="Auswahl modernisieren")
    # eigener Block: Das Schatzamt macht aus „Überschrift + Formular mit Feldern“ sonst ein Dialogfenster (rp_glas.sheets_js)
    teile.append(f'<h3>Anlagen ({"alle " + str(len(objs)) if alle_zeigen else "die 40 schlechtesten von " + str(len(objs))})</h3><div class="sv-liste">{tab}</div>')
    if not alle_zeigen and len(objs) > 40:
        teile.append(f'<p><a href="/schatzamt/teilstaat/land/?ziel={schl}&sv=alle#verkehr">Alle {len(objs)} Anlagen zeigen</a></p>')
    namen = {"pflicht": "Pflicht", "ergaenzung": "Ergänzung der Reichsbehörde"}
    zm = [[amt.zeit_lesbar(m["zeit"]), esc(m["name"]), namen.get(m["rolle"], m["rolle"]), f'{round(m["zustand_vor"])} → 100', mark(m["kosten"]), esc(m["autor_name"])]
          for m in con.execute("SELECT * FROM sv_modernisierungen WHERE schl=? ORDER BY id DESC LIMIT 20", (schl,))]
    teile.append("<h3>Zuletzt modernisiert</h3>" + amt.tabelle(["Zeit", "Anlage", "Art", "Zustand", "Kosten", "Veranlasst von"], zm, "Noch nichts modernisiert."))
    return CSS + "".join(teile)


async def ts_modernisieren(request):
    import etatplan
    import schatzamt as sa
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    schl = str(form.get("ziel", ""))
    if not schl.startswith("ts-") or not etatplan.darf_aendern(con, k, schl, "verkehr"):
        raise web.HTTPForbidden(text="Die Pflichtmodernisierung löst der Regent aus oder wer dafür die Befugnis „Verkehr bearbeiten“ hat.")
    back = f"/schatzamt/teilstaat/land/?ziel={schl}#verkehr"
    try:
        n, summe = schiene.modernisieren(con, k, form.getall("ids", []), schl=schl)
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, f"{n} {'Anlage' if n == 1 else 'Anlagen'} für {mark(summe)} aus dem Fonds modernisiert.")


# ---------------------------------------------------------------- Regeln und Sätze

SATZ_NAMEN = [("wert_hs", "Wert je km Schnellfahrstrecke", "Kr"), ("wert_haupt", "Wert je km Hauptstrecke", "Kr"), ("wert_gueter", "Wert je km Güterstrecke", "Kr"),
              ("wert_neben", "Wert je km Nebenstrecke", "Kr"), ("wert_anker", "Wert je Ankerbahnhof", "Kr"), ("wert_umschlag", "Wert je Umschlagbahnhof", "Kr"),
              ("unterhalt", "Unterhalt je Monat", "% des Werts"), ("pflicht", "Modernisierungspflicht je Quartal", "% des Werts"),
              ("modernisierung", "Kosten einer Modernisierung von Zustand 0", "% des Werts"),
              ("alterung_hs", "Alterung Schnellfahrstrecke", "Pkt./Monat"), ("alterung_haupt", "Alterung Hauptstrecke", "Pkt./Monat"),
              ("alterung_gueter", "Alterung Güterstrecke", "Pkt./Monat"), ("alterung_neben", "Alterung Nebenstrecke", "Pkt./Monat"),
              ("alterung_anker", "Alterung Ankerbahnhof", "Pkt./Monat"), ("alterung_umschlag", "Alterung Umschlagbahnhof", "Pkt./Monat"),
              ("verfall_unterhalt", "Zusätzlicher Verfall, wenn der Unterhalt fehlt (ganz)", "Pkt./Monat"),
              ("verfall_fair", "Zusätzlicher Verfall bei zu geringem Beitrag (höchstens)", "Pkt./Monat"),
              ("verfall_rueckstand", "Zusätzlicher Verfall bei Modernisierungsrückstand (höchstens)", "Pkt./Monat"),
              ("fair_schwelle", "Fairness: Verfall unter … des Schnitts", "%"), ("fair_voll", "Fairness: voller Verfall ab … des Schnitts", "%"),
              ("netz_neutral", "Netzzustand ohne Wirkung", "Punkte"), ("netz_staerke", "Wirkung je Punkt Netzzustand auf das Transportniveau", "Punkte"),
              ("wirk_max", "Transportniveau bei Wirksamkeit 0", "−Punkte"), ("start_turnus", "Erstes Pflichtquartal", "JJJJ-Qn")]


@_zugang
async def regeln_seite(request):
    con = request.app["db"]
    k = request["konto"]
    s = schiene.einstellungen(con)
    regeln = f"""<h2>So funktioniert es</h2><div class="text">
<p><b>Fonds für das Transportwesen.</b> Beim Haushaltslauf des Schatzamts (einmal im Monat) fließt der Etat „Transportwesen“ jedes Teilstaats und des Reiches in eine
gemeinsame Kasse. Daraus bezahlt die Reichsbehörde den Unterhalt und die Modernisierung der Verkehrswege. Was nicht ausgegeben wird, spart der Fonds an.</p>
<p><b>Netz.</b> Strecken (Schnellfahr-, Haupt-, Güter- und Nebenstrecken), Ankerbahnhöfe (Hauptbahnhöfe und Verkehrsknoten) und Umschlagbahnhöfe (Rangier- und
Güterbahnhöfe, Terminals) haben je einen Zustand von 0 bis 100: <b>modern</b> ab 70, <b>gemäßigt</b> ab 40, darunter <b>marode</b>. Jede Anlage altert jeden Monat ein wenig.</p>
<p><b>Unterhalt.</b> Jeden Monat {_zahl(float(s["unterhalt"]), 2)} % des Werts einer Anlage. Er wird beim monatlichen Haushaltslauf automatisch aus dem Fonds
bezahlt. Reicht der Fonds dafür nicht, verfällt das ganze Netz schneller.</p>
<p><b>Modernisierung.</b> Modernisieren setzt eine Anlage auf Zustand 100 und kostet umso mehr, je schlechter sie ist. Die regelmäßige Modernisierung übernimmt
jeder Teilstaat selbst (Schatzamt → Mein Teilstaat → Land → Verkehr): Jedes Kalenderquartal muss er Anlagen seines eigenen Netzes im Wert von
{_zahl(float(s["pflicht"]), 1)} % des Netzwerts modernisieren. Bezahlt wird aus dem Fonds, höchstens bis zur offenen Pflicht. Was im Quartal nicht erledigt wird,
kommt auf das nächste Quartal oben drauf; solange ein Rückstand besteht, verfällt das Netz dieses Teilstaats zusätzlich. Die Pflicht der Reichsunmittelbaren
Territorien erfüllt die Reichsbehörde.</p>
<p><b>Ergänzungen.</b> Darüber hinaus kann der Generaldirektor in jedem Teilstaat aus dem Fonds modernisieren. Dabei sieht er, wie viel der Teilstaat eingezahlt hat
und was ihm zusteht (Unterhalt und anteilige Pflicht seines Netzes) samt früheren Ergänzungen, und ob die Ergänzung im Vergleich zum Schnitt der Teilstaaten verhältnismäßig wäre
(bis {round(schiene.GRENZE_SCHNITT * 100)} % des Schnitts; über {round(schiene.GRENZE_HOCH * 100)} % gilt sie als unverhältnismäßig).</p>
<p><b>Fairness.</b> Für jeden Teilstaat wird verglichen, wie viel er im Verhältnis zu seiner eigenen Infrastruktur (Unterhalt und anteilige Pflicht) einzahlt, mit dem Schnitt
aller Teilstaaten. Liegt er unter {s["fair_schwelle"]} % des Schnitts, verfällt seine Infrastruktur – nur in diesem Teilstaat – schneller, bis zu
{_zahl(float(s["verfall_fair"]), 1)} Punkte im Monat (ab {s["fair_voll"]} % und weniger).</p>
<p><b>Wirksamkeit.</b> Decken die Beiträge des ganzen Reiches den Bedarf nicht, wirkt das Transportwesen in allen Teilstaaten schwächer: Transportniveau und BIP pro Kopf
sinken (siehe Entwicklung im Schatzamt). Auch der Zustand des eigenen Netzes wirkt auf das Transportniveau eines Teilstaats.</p>
<p><b>Daten.</b> Das Netz stammt aus OpenStreetMap (© OpenStreetMap-Mitwirkende, ODbL); der Startzustand der Anlagen ist eine Annahme.</p></div>"""
    zeilen = []
    for schl, name, einheit in SATZ_NAMEN:
        w = s.get(schl)
        anz = _zahl(float(w), 2 if isinstance(w, float) and float(w) % 1 else 0) if isinstance(w, (int, float)) else esc(str(w))
        if darf_saetze(k):
            anz = f'<input name="{schl}" value="{esc(str(w))}" style="width:150px;font:inherit;padding:5px 8px;border:1px solid var(--linie);border-radius:7px">'
        zeilen.append([esc(name), anz, esc(einheit)])
    tab = amt.tabelle(["Satz", "Wert", "Einheit"], zeilen)
    if darf_saetze(k):
        tab = (f'<form method="post" action="{PFAD}regeln/saetze"><input type="hidden" name="csrf" value="{esc(request["csrf"])}">{tab}'
               f'<p><button class="btn" type="submit">{ic("check")}Sätze speichern</button></p></form>')
    inhalt = _kopf("Regeln und Sätze", "Fonds für das Transportwesen · Schienen- und Eisenbahnwesen", "book-open") + amt.meldung(request) + regeln + "<h2>Sätze</h2>" + tab
    return _seite(request, "Regeln", "v-regeln", inhalt)


async def saetze_speichern(request):
    k = await anmeldung.konto(request)
    form = await request.post()
    import secrets
    if not k or not secrets.compare_digest(str(form.get("csrf", "")), request["csrf"] or "") or not darf_saetze(k):
        raise web.HTTPForbidden(text="Die Sätze ändert die RP-Leitung.")
    con = request.app["db"]
    s = schiene.einstellungen(con)
    neu = dict(s)
    for schl, name, _ in SATZ_NAMEN:
        roh = str(form.get(schl, "")).strip()
        if not roh:
            continue
        if schl == "start_turnus":
            import re
            if not re.fullmatch(r"\d{4}-Q[1-4]", roh):
                amt._umleiten(PFAD + "regeln/", f"{name}: bitte im Format 2027-Q1.", True)
            neu[schl] = roh
            continue
        try:
            v = float(roh.replace(".", "").replace(",", ".")) if schl.startswith("wert_") else float(roh.replace(",", "."))
        except ValueError:
            amt._umleiten(PFAD + "regeln/", f"{name}: keine Zahl.", True)
        if v < 0:
            amt._umleiten(PFAD + "regeln/", f"{name}: darf nicht negativ sein.", True)
        neu[schl] = int(v) if schl.startswith("wert_") else v
    geld.einstellung_setzen(con, "verkehr", neu, k)
    con.commit()
    schiene._CACHE.clear()
    amt._umleiten(PFAD + "regeln/", "Sätze gespeichert.")


# ---------------------------------------------------------------- Registrierung

def nav(k):
    return [("b-verkehr", "train-front", "Verkehrswesen", "verkehr/")] if darf_sehen(k) else []   # relativ zu amt.BASIS


def registrieren(app):
    schiene.registrieren(app)
    amt.NAV_EXTRA.append(("Behörden", nav))
    r = app.router
    r.add_get(PFAD, start)
    r.add_get(PFAD + "fonds/", fonds_seite)
    r.add_get(PFAD + "schiene/", karte_seite)
    r.add_get(PFAD + "schiene/netz.json", netz_json)
    r.add_get(PFAD + "schiene/strecken/", strecken_seite)
    r.add_get(PFAD + "schiene/bahnhoefe/", bahnhoefe_seite)
    r.add_get(PFAD + "schiene/modernisierung/", modernisierung_seite)
    r.add_post(PFAD + "schiene/modernisieren", modernisieren)
    r.add_get(PFAD + "regeln/", regeln_seite)
    r.add_get(PFAD + "teilstaaten/", teilstaaten_seite)
    r.add_get(PFAD + "teilstaaten/{schl}/", teilstaat_seite)
    r.add_post(TS_POST, ts_modernisieren)
    r.add_post(PFAD + "regeln/saetze", saetze_speichern)

    async def ohne(request):
        raise web.HTTPMovedPermanently(PFAD)
    r.add_get(PFAD[:-1], ohne)
