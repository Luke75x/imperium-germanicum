"""Staatshaushalt der simulierten Bevölkerung im Echtmaßstab (1 Krone = Wechselkurs €, Vorgabe 1,21 €).

Einnahmen: Jeden Monat zahlt die Bevölkerung jedes Teilstaats Steuern: BIP (Mio. €, karte_daten/bip.json) ÷ 12 × Steuerquote (24 %),
umgerechnet in Kronen zum Wechselkurs. Reichsabgabe: Jeder Teilstaat führt einen eigenen Prozentsatz seiner Steuereinnahmen an das Reich ab
(abgabequoten): Index aus Bevölkerung, Einkommen pro Kopf und Fläche (je Wurzel des Verhältnisses zum Durchschnitt, gewichtet,
Vorgabe 40/40/20), so normiert, dass die theoretische Abgabe im Schnitt den „Reichsanteil“ (43 %) ergibt (mindestens quote_min). Die tatsächliche
Abgabe ist hart auf quote_max (33 % des Etats) begrenzt, auch mit Zuschlag der Haushaltsnotlage; was ein Teilstaat ohne diese Grenze zahlen würde, wird
mitgeführt (quote_theorie, reich_theorie). Rest an die Staatskasse; die Reichsunmittelbaren Territorien (geld.ist_reichsgebiet) sind kein Teilstaat, sondern das
Reich selbst – dort erhält die Reichskasse alles.
Ausgaben: Pflichtausgaben (Soziales, Verteidigung, Infrastruktur, Bildung, Verwaltung der nicht spielenden Bevölkerung) als Quote der
Einnahmen (Vorgabe 97 %) gehen zurück an die Volkswirtschaft; die übrigen 3 % sind der frei verfügbare Spielraum für Reich und Landesherren.
Gegenkonto ist das Sonderkonto „volkswirtschaft“ (außerhalb des Geldumlaufs).
Buchungsweg (seit 06.12.2026, _buchen_posten/_reich_buchen): Teilstaat – gesamtes Steueraufkommen Volkswirtschaft → Staatskasse, daraus
Reichsabgabe → Reichskasse, Pflichtausgaben → Volkswirtschaft, Verteidigungsetat → eigene Verteidigungskasse. Reich – Steueraufkommen der
Reichsunmittelbaren Territorien → Reichskasse; Budget des Reiches = Territorien + Reichsabgaben, verteilt nach dem Reichsetat; seine Pflichtausgaben
und sein Verteidigungsetat werden als je EINE Buchung „Reich“ gebucht (keine Teilstaatsnamen in Reichskasse/Reichsverteidigungskasse). Läuft automatisch einmal je Kalendermonat
(Hintergrundaufgabe, abschaltbar), sonst über /schatzamt/haushalt/ (für alle mit staatlichem Zugriff lesbar, Stellschrauben nur Leitung). Tabellen: ak_laeufe (je Monat eindeutig), ak_posten (je Teilstaat).
nachbuchen() bringt einen schon gebuchten Monat auf die aktuellen Sätze (Differenzbuchungen; z. B. Umstellung auf den Echtmaßstab).
"""
import asyncio
import json
import logging
import os
import time
from datetime import date

from aiohttp import web

import amt
import anmeldung
import geld
import schatzamt as sa
from geld import mark

esc = amt.esc
PFAD = sa.PFAD
log = logging.getLogger("aufkommen")
DATEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "karte_daten")
SYSTEM = {"id": "", "name": "Kaiserliches Schatz- und Währungsamt (automatisch)"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS ak_laeufe (id INTEGER PRIMARY KEY AUTOINCREMENT, periode TEXT NOT NULL UNIQUE, summe INTEGER NOT NULL,
    reich INTEGER NOT NULL, laender INTEGER NOT NULL, parameter TEXT NOT NULL, zeit INTEGER NOT NULL, autor_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ak_posten (id INTEGER PRIMARY KEY AUTOINCREMENT, lauf INTEGER NOT NULL, staat TEXT NOT NULL, name TEXT NOT NULL,
    bip REAL NOT NULL, summe INTEGER NOT NULL, reich INTEGER NOT NULL, land INTEGER NOT NULL);
"""


def einrichten(con):
    con.executescript(SCHEMA)
    for tab, spalte, typ in (("ak_laeufe", "kronsteuer", "INTEGER"), ("ak_laeufe", "ausgaben", "INTEGER"), ("ak_posten", "ausgaben_reich", "INTEGER"), ("ak_posten", "ausgaben_land", "INTEGER"),
                             ("ak_posten", "quote", "REAL"), ("ak_posten", "vert_reich", "INTEGER"), ("ak_posten", "vert_land", "INTEGER")):
        if spalte not in {r[1] for r in con.execute(f"PRAGMA table_info({tab})")}:
            con.execute(f"ALTER TABLE {tab} ADD COLUMN {spalte} {typ} NOT NULL DEFAULT 0")
    con.commit()


def kronen_je_mio_euro(con):
    return 1e6 / geld.wechselkurs(con)


_GEO = None
VORGABE_GEWICHTE = {"bevoelkerung": 40, "einkommen": 40, "flaeche": 20}


def _flaechen():
    global _GEO
    if _GEO is None:
        _GEO = {g: (v.get("a") or 0) for g, v in json.load(open(os.path.join(DATEN, "geo.json")))["gebiete"].items()}
    return _GEO


def staaten_bip(con):
    """[(Teilstaat, BIP Mio. €, Einwohner, Fläche km²)] der aktuellen Reichskarte."""
    import karte
    a = karte.aktuell(con)
    bip = json.load(open(os.path.join(DATEN, "bip.json")))
    bev = json.load(open(os.path.join(DATEN, "bevoelkerung.json")))
    fl = _flaechen()
    summe = {}
    for g, sid in a["stand"]["gebiete"].items():
        x = summe.setdefault(sid, [0.0, 0, 0.0])
        x[0] += bip.get(g, [0])[0]
        x[1] += bev.get(g, [0])[0]
        x[2] += fl.get(g, 0)
    return [(s, *summe.get(s["id"], [0, 0, 0])) for s in a["stand"]["staaten"]]


def abgabequoten(daten, p, summen_heller=None, zuschlag=None):
    """{Teilstaat-ID: tatsächliche Reichsabgabe in %}: theoretische Quote (abgabequoten_theorie), mit Notlage-Zuschlag, höchstens quote_max."""
    return abgabequoten_beide(daten, p, summen_heller, zuschlag)[0]


def abgabequoten_beide(daten, p, summen_heller=None, zuschlag=None):
    """(tatsächlich, theoretisch): {Teilstaat-ID: Reichsabgabe in %}. Theoretisch (ohne Obergrenze) – Index aus Bevölkerung, Einkommen pro Kopf und
    Fläche (Wurzel des Verhältnisses zum Durchschnitt der Teilstaaten bzw. zum BIP/Kopf des ganzen Reiches), gewichtet; normiert auf den Reichsanteil
    als nach Einnahmen gewichteten Durchschnitt; mindestens quote_min; dazu der Zuschlag der Haushaltsnotlage (Stufe 3). Tatsächlich: das Ganze, aber
    höchstens quote_max (Vorgabe 33 %). Reichsunmittelbare Territorien: 100 % (sie sind das Reich)."""
    w = dict(VORGABE_GEWICHTE, **(p.get("gewichte") or {}))
    wsum = sum(float(x) for x in w.values()) or 1
    lo, hi = float(p.get("quote_min", 20)), float(p.get("quote_max", 33))
    basis = float(p["reichsanteil"])
    ts = [(s, bip, ew, km) for s, bip, ew, km in daten if not geld.ist_reichsgebiet(s)]
    if not ts:
        return {}, {}
    ew_d = sum(x[2] for x in ts) / len(ts) or 1
    km_d = sum(x[3] for x in ts) / len(ts) or 1
    gesamt_ew = sum(x[2] for x in daten) or 1
    kopf_d = sum(x[1] for x in daten) / gesamt_ew or 1
    idx = {}
    for s, bip, ew, km in ts:
        kopf = (bip / ew) / kopf_d if ew else 1
        idx[s["id"]] = (float(w["bevoelkerung"]) * (ew / ew_d) ** .5 + float(w["einkommen"]) * kopf ** .5
                        + float(w["flaeche"]) * (km / km_d) ** .5) / wsum
    gew = summen_heller or {s["id"]: bip for s, bip, ew, km in ts}
    faktor = basis
    for _ in range(30):   # normieren, sodass der gewichtete theoretische Schnitt (nach Untergrenze) dem Reichsanteil entspricht
        q = {i: max(lo, faktor * x) for i, x in idx.items()}
        schnitt = sum(q[i] * gew.get(i, 0) for i in q) / (sum(gew.get(i, 0) for i in q) or 1)
        if abs(schnitt - basis) < 1e-6 or not schnitt:
            break
        faktor *= basis / schnitt
    theo = {i: round(v, 1) for i, v in q.items()}
    for sid, plus in (zuschlag or {}).items():   # Haushaltsnotlage (Stufe 3): Zuschlag auf die Reichsabgabe
        if sid in theo:
            theo[sid] = min(100.0, round(theo[sid] + float(plus), 1))
    out = {i: min(hi, v) for i, v in theo.items()}   # harte Obergrenze (auch mit Zuschlag)
    rg = {s["id"]: 100.0 for s, *_ in daten if geld.ist_reichsgebiet(s)}
    out.update(rg)
    theo.update(rg)
    return out, theo


def berechnen(con, p=None, periode=None, entwurf=None):
    """Monatlicher Haushalt je Teilstaat (siehe _berechnen) einschließlich der Entwicklung (entwicklung.py): erst ein Durchlauf ohne Entwicklung für Pläne und
    Richtwerte, daraus die Faktoren für Einwohner, BIP pro Kopf und Zufriedenheit, dann der eigentliche Durchlauf. Je Posten x["entwicklung"] (Teilstaaten) und
    x["entwicklung_reich"] (Reichsunmittelbare Territorien)."""
    import entwicklung
    import etatplan
    periode = periode or etatplan.naechster_lauf(con)
    basis = _berechnen(con, p, periode, entwurf, None)
    entw = entwicklung.berechne(con, basis, periode)
    liste = _berechnen(con, p, periode, entwurf, entw)
    for x in liste:
        x["entwicklung"] = entw["details"].get("ts-" + x["staat"])
        x["entwicklung_reich"] = entw["details"].get("reich")
    return liste


def _berechnen(con, p, periode, entwurf, entw):
    """Monatlicher Haushalt je Teilstaat (Heller) im Monat periode (Etatverteilung dieses Monats; Vorgabe: nächster zu buchender Monat; entwurf = probeweise mit einem Etatentwurf, siehe etatplan.plan): Einnahmen summe/reich/land, Pflichtausgaben ausgaben_reich/ausgaben_land und
    Verteidigungsetat vert_reich/vert_land (wird aus den Pflichtausgaben abgezweigt: verteidigung.py)."""
    import etatplan
    import verteidigung
    p = p or geld.einstellung(con, "aufkommen")
    v = verteidigung.einstellungen(con)
    quote, aq = float(p["steuerquote"]) / 100, float(p.get("ausgabenquote", 97)) / 100
    kr = kronen_je_mio_euro(con)
    daten = staaten_bip(con)
    roh = {s["id"]: (bip, ew) for s, bip, ew, km in daten}   # Werte der Karte (ohne Entwicklung)
    if entw:   # Entwicklung: Einwohner × Bevölkerungsfaktor, BIP × Bevölkerungsfaktor × BIP-pro-Kopf-Faktor
        fa = entw["faktoren"]
        daten = [(s, bip * f["bev"] * f["kopf"], int(round(ew * f["bev"])), km)
                 for s, bip, ew, km in daten for f in [fa.get("reich" if geld.ist_reichsgebiet(s) else "ts-" + s["id"], {"bev": 1.0, "kopf": 1.0})]]
    zpt = lambda schl: (entw["faktoren"].get(schl, {}).get("zuf_pt", 0.0) if entw else 0.0)
    import notlage
    zusch = notlage.zuschlaege(con)
    quoten, quoten_theo = abgabequoten_beide(daten, p, zuschlag=zusch)
    basis = []
    for s, bip, ew, km in daten:
        summe = int(round(bip / 12 * quote * kr * 100))
        reich_direkt = geld.ist_reichsgebiet(s)
        q = quoten.get(s["id"], float(p["reichsanteil"]))
        reich = summe if reich_direkt else int(round(summe * q / 100))
        land = summe - reich
        aus_r, aus_l = int(round(reich * aq)), int(round(land * aq))
        # Vorgabe des Verteidigungsanteils (alte Regel: Anteil am BIP); gilt, solange Reich bzw. Teilstaat die Verteilung nicht angepasst haben
        vert = int(round(bip / 12 * float(v["quote_bip"]) / 100 * kr * 100))
        vr0 = min(aus_r, int(round(vert * float(v["anteil_reich"]) / 100)))
        vl0 = 0 if reich_direkt else min(aus_l, vert - int(round(vert * float(v["anteil_reich"]) / 100)))
        basis.append({"s": s, "bip": bip, "ew": ew, "km": km, "bip0": roh[s["id"]][0], "ew0": roh[s["id"]][1], "q": q, "qt": quoten_theo.get(s["id"], q), "rd": reich_direkt, "summe": summe, "reich": reich, "land": land,
                      "aus_r": aus_r, "aus_l": aus_l, "vr0": vr0, "vl0": vl0})
    tot_ar = sum(b["aus_r"] for b in basis)
    vv_reich = sum(b["vr0"] for b in basis) / tot_ar * 100 if tot_ar else 0
    import schiene
    bedarf_kat = {"transport": schiene.bedarf_je(con), "verteidigung": verteidigung.bedarf_je(con)}   # Bedarf je Haushalt (Heller je Monat): Richtwerte
    bed = lambda schl: {k: d.get(schl, 0) for k, d in bedarf_kat.items()}
    rl_vg = round(100 - aq * 100, 2)

    def pool(anteil_basis, schl):   # Ausgabenbudget, auf das sich die Prozente der Verteilung beziehen (vor den Wirkungen des Etats)
        rl = etatplan.ruecklage_satz(con, schl, periode, entwurf)
        return anteil_basis * max(0.0, 1 - (rl_vg if rl is None else rl) / 100)
    plan_reich = etatplan.plan(con, "reich", vv_reich, periode, entwurf)
    richt_reich = etatplan.richtwerte(vv_reich, bed("reich"), pool(sum(b["reich"] for b in basis), "reich"))
    w_reich = etatplan.bewerten(plan_reich, richt_reich)   # Boni/Mali des Reichsetats: Reichsunmittelbare Territorien + Rücklage der Reichskasse
    # Rücklage: eigener Satz der Fassung (+ sparen, − aus der Kasse entnehmen) oder Vorgabe 100 − ausgabenquote; dazu die Etatwirkung (Pp.)
    rl_vorgabe = round(100 - aq * 100, 2)
    rl_r = etatplan.ruecklage_satz(con, "reich", periode, entwurf)
    rl_r = rl_vorgabe if rl_r is None else rl_r
    aq_r = max(0.0, 1 - rl_r / 100 - w_reich["summe"]["ruecklage"] / 100)
    z_reich = etatplan.zufriedenheit(con, "reich", plan_reich, richt_reich, zpt("reich"))   # Bevölkerungszufriedenheit (Reichsunmittelbare Territorien)
    zw = []
    for b in basis:
        s = b["s"]
        plan_l = richt_l = w_l = z_l = None
        if not b["rd"]:
            vv = b["vl0"] / b["aus_l"] * 100 if b["aus_l"] else 0
            plan_l = etatplan.plan(con, "ts-" + s["id"], vv, periode, entwurf)
            richt_l = etatplan.richtwerte(vv, bed("ts-" + s["id"]), pool(b["land"], "ts-" + s["id"]))
            w_l = etatplan.bewerten(plan_l, richt_l)
            z_l = etatplan.zufriedenheit(con, "ts-" + s["id"], plan_l, richt_l, zpt("ts-" + s["id"]))
        # Wirkung auf das Steueraufkommen: im Teilstaat dessen eigener Etat, in den Reichsunmittelbaren Territorien der Reichsetat; dazu die Zufriedenheit
        f_ein = 1 + ((w_reich if b["rd"] else w_l)["summe"]["einnahmen"] + (z_reich if b["rd"] else z_l)["effekt"]) / 100
        summe = int(round(b["summe"] * f_ein))
        reich = summe if b["rd"] else int(round(summe * b["q"] / 100))
        land = summe - reich
        kasse = None if b["rd"] else geld.stellenkonto(con, "ts-" + s["id"])
        rl_l, frei_l, deckel_l = None, 0, False
        aq_l = aq
        if not b["rd"]:
            rl_l = etatplan.ruecklage_satz(con, "ts-" + s["id"], periode, entwurf)
            rl_l = rl_vorgabe if rl_l is None else rl_l
            aq_l = max(0.0, 1 - rl_l / 100 - w_l["summe"]["ruecklage"] / 100)
            frei_l = etatplan.kasse_frei(con, kasse)
            if aq_l > 1 and land and land * (aq_l - 1) > frei_l:   # Entnahme höchstens bis zu den freien Mitteln der Staatskasse
                aq_l, deckel_l = 1 + frei_l / land, True
        zw.append((b, s, plan_l, richt_l, w_l, z_l, summe, reich, land, kasse, rl_l, frei_l, deckel_l, aq_l))
    tot_reich = sum(t[7] for t in zw)
    frei_r = etatplan.kasse_frei(con, geld.sonder(con, "reichskasse"), reich=True)
    deckel_r = False
    if aq_r > 1 and tot_reich and tot_reich * (aq_r - 1) > frei_r:
        aq_r, deckel_r = 1 + frei_r / tot_reich, True
    out = []
    for b, s, plan_l, richt_l, w_l, z_l, summe, reich, land, kasse, rl_l, frei_l, deckel_l, aq_l in zw:
        aus_r, aus_l = int(round(reich * aq_r)), int(round(land * aq_l))
        budget_r, budget_l = aus_r, aus_l
        ver_r = etatplan.verteilung(aus_r, plan_reich)
        ver_l = etatplan.verteilung(aus_l, plan_l) if plan_l else {}
        aus_r = sum(ver_r.values())                   # nicht zugewiesene Prozente werden nicht ausgegeben, sie bleiben in der Kasse (Rücklage)
        aus_l = sum(ver_l.values()) if plan_l else aus_l
        vr, vl = ver_r["verteidigung"], ver_l.get("verteidigung", 0)
        out.append({"staat": s["id"], "name": s["name"], "reichsgebiet": b["rd"], "bip": b["bip"], "ew": b["ew"], "bip_karte": b["bip0"], "ew_karte": b["ew0"], "km2": b["km"], "quote": b["q"], "quote_theorie": b["qt"],
                    "reich_theorie": summe if b["rd"] else int(round(summe * b["qt"] / 100)),
                    "zuschlag": zusch.get(s["id"], 0), "summe": summe, "reich": reich, "land": land, "summe_basis": b["summe"],
                    "ausgaben_reich": aus_r - vr, "ausgaben_land": aus_l - vl, "vert_reich": vr, "vert_land": vl,
                    "pool_reich": aus_r, "pool_land": aus_l, "budget_reich": budget_r, "budget_land": budget_l, "verteilung_reich": ver_r, "verteilung_land": ver_l,
                    "plan_land": plan_l, "richt_land": richt_l, "wirkung_land": w_l, "plan_reich": plan_reich, "richt_reich": richt_reich,
                    "wirkung_reich": w_reich, "zufriedenheit_land": z_l, "zufriedenheit_reich": z_reich, "kasse": kasse,
                    "rl_satz_land": rl_l, "frei_land": frei_l, "gedeckelt_land": deckel_l, "rl_satz_reich": rl_r, "frei_reich_kasse": frei_r,
                    "gedeckelt_reich": deckel_r, "rl_vorgabe": rl_vorgabe})
    _bedarf_abgleichen(con, out, bedarf_kat, zpt)
    return sorted(out, key=lambda x: -x["summe"])


def _bedarf_abgleichen(con, out, bedarf_kat, zpt):
    """Richtwerte der Politikfelder mit Bedarf genau auf den Bedarf: Erfüllung = Etat des Felds ÷ Bedarf je Monat (Deckung).
    Transportwesen: Instandhaltung des Schienennetzes; Verteidigung: Instandhaltung des Militärgeräts (Etat = Zufluss der Verteidigungskasse).
    Das Budget steht erst nach den Wirkungen des Etats fest; daher hier nachträglich: Richtwert = Anteil × Bedarf ÷ tatsächlicher Etat,
    Boni/Mali und Zufriedenheit neu bewertet (die Wirkung aufs Steueraufkommen dieses Monats bleibt die der ersten Rechnung)."""
    import etatplan

    def neu(plan, richt, schl, etats, w_alt, z_alt):
        if not plan or not richt:
            return
        geaendert = False
        for kat, betrag in etats.items():
            bedarf = bedarf_kat.get(kat, {}).get(schl, 0)
            if bedarf > 0 and betrag > 0 and float(plan.get(kat, 0)) > 0:
                richt[kat] = max(0.05, float(plan[kat]) * bedarf / betrag)
                geaendert = True
        if not geaendert:
            return
        w = etatplan.bewerten(plan, richt)
        w_alt.clear()
        w_alt.update(w)
        z = etatplan.zufriedenheit(con, schl, plan, richt, zpt(schl))
        z_alt.clear()
        z_alt.update(z)
    if out:
        x0 = out[0]
        neu(x0["plan_reich"], x0["richt_reich"], "reich",
            {"transport": sum(int((x["verteilung_reich"] or {}).get("transport", 0)) for x in out), "verteidigung": sum(int(x["vert_reich"]) for x in out)},
            x0["wirkung_reich"], x0["zufriedenheit_reich"])
    for x in out:
        if not x["reichsgebiet"] and x["plan_land"]:
            neu(x["plan_land"], x["richt_land"], "ts-" + x["staat"],
                {"transport": int(x["verteilung_land"].get("transport", 0)), "verteidigung": int(x["vert_land"])}, x["wirkung_land"], x["zufriedenheit_land"])


def _buchen_posten(con, x, k, monat, bezug, faktor=1, sammel=None):
    """Bucht Einnahmen und Ausgaben eines Postens (faktor −1 = Gegenbuchung bei Differenzen).
    Teilstaat: Volkswirtschaft → Staatskasse (gesamtes Steueraufkommen), daraus Reichsabgabe → Reichskasse, Pflichtausgaben → Volkswirtschaft,
    Verteidigungsetat → eigene Verteidigungskasse. Reichsunmittelbare Territorien: Steueraufkommen → Reichskasse.
    Die Ausgaben des Reiches (Politikfelder, Verteidigung) werden nicht je Posten gebucht, sondern in `sammel` aufsummiert und von
    `_reich_buchen` als je eine Buchung „Reich“ ausgeführt – sie sind Ausgaben des Reiches aus seinem ganzen Budget, nicht des Teilstaats."""
    vw, rk = geld.sonder(con, "volkswirtschaft"), geld.sonder(con, "reichskasse")
    zusatz = "" if faktor > 0 else " – Berichtigung"

    def buche(von, an, betrag, art, text):
        if betrag > 0 and von and an:
            v, a = (von, an) if faktor > 0 else (an, von)
            geld.buchen(con, v["id"], a["id"], betrag, art, text + zusatz, k, bezug=bezug, minus=True)

    if x["kasse"]:
        kasse = x["kasse"]
        buche(vw, kasse, x["reich"] + x["land"], "steueraufkommen", f"Steueraufkommen {monat}: {x['name']}")
        buche(kasse, rk, x["reich"], "reichsabgabe", f"Reichsabgabe {monat}: {x['name']}")
        buche(kasse, vw, x["ausgaben_land"], "staatsausgaben", f"Pflichtausgaben {monat}: {x['name']}")
        buche(kasse, geld.stellenkonto(con, "vt-" + x["staat"]), x.get("vert_land", 0), "verteidigungsetat", f"Verteidigungsetat {monat}: {x['name']}")
    else:
        buche(vw, rk, x["reich"], "steueraufkommen", f"Steueraufkommen {monat}: {x['name']}")
    if sammel is None:
        sammel = {}
    s = sammel.setdefault(faktor, {"ausgaben": 0, "vert": 0})
    s["ausgaben"] += x["ausgaben_reich"]
    s["vert"] += x.get("vert_reich", 0)
    return sammel


def _reich_buchen(con, sammel, k, monat, bezug):
    """Ausgaben des Reiches aus `_buchen_posten` als je eine Buchung: Pflichtausgaben → Volkswirtschaft, Verteidigungsetat → Reichsverteidigungskasse."""
    vw, rk, vk = geld.sonder(con, "volkswirtschaft"), geld.sonder(con, "reichskasse"), geld.stellenkonto(con, "verteidigung")
    for faktor, s in sorted((sammel or {}).items(), reverse=True):
        zusatz = "" if faktor > 0 else " – Berichtigung"
        for an, betrag, art, text in ((vw, s["ausgaben"], "staatsausgaben", f"Pflichtausgaben {monat}: Reich"),
                                      (vk, s["vert"], "verteidigungsetat", f"Verteidigungsetat {monat}: Reich")):
            if betrag > 0 and an:
                v, a = (rk, an) if faktor > 0 else (an, rk)
                geld.buchen(con, v["id"], a["id"], betrag, art, text + zusatz, k, bezug=bezug, minus=True)


def kronsteuer_buchen(con, periode, k):
    """Kronsteuer der simulierten Bevölkerung (Einstellung „kronsteuer_bevoelkerung“, Kr je Einwohner und Monat) von der Volkswirtschaft an die
    Crown Estates des Kaisers; einmal je Haushaltsmonat. Gibt den gebuchten Betrag (Heller) zurück (0, wenn schon gebucht oder kein Haushalt)."""
    l = con.execute("SELECT * FROM ak_laeufe WHERE periode=?", (periode,)).fetchone()
    if not l or l["kronsteuer"]:
        return 0
    import karte
    ew = sum(x["ew"] for x in berechnen(con, periode=periode))   # Einwohner einschließlich der Entwicklung
    betrag = int(round(ew * float(geld.einstellung(con, "kronsteuer_bevoelkerung")) * 100))
    if betrag <= 0:
        return 0
    geld.buchen(con, geld.sonder(con, "volkswirtschaft")["id"], geld.sonder(con, "crown_estates")["id"], betrag, "kronsteuer",
                f"Kronsteuer der Bevölkerung {sa._monatsname(periode)} ({ew:,} Einwohner)".replace(",", "."), k, bezug=f"AK-{periode}", minus=True)
    con.execute("UPDATE ak_laeufe SET kronsteuer=? WHERE id=?", (betrag, l["id"]))
    geld.protokoll(con, k, "Kronsteuer", f"{sa._monatsname(periode)}: {mark(betrag)} an die Crown Estates des Kaisers")
    con.commit()
    return betrag


def ausfuehren(con, periode, k):
    """Bucht Einnahmen und Pflichtausgaben eines Monats (einmalig je Monat). Gibt die Lauf-ID zurück oder None, wenn schon gebucht."""
    if con.execute("SELECT 1 FROM ak_laeufe WHERE periode=?", (periode,)).fetchone():
        return None
    geld.teilstaaten_sichern(con)
    p = dict(geld.einstellung(con, "aufkommen"), wechselkurs=geld.einstellung(con, "wechselkurs"))
    liste = berechnen(con, p, periode)
    cur = con.execute("INSERT INTO ak_laeufe (periode, summe, reich, laender, ausgaben, parameter, zeit, autor_name) VALUES (?,?,?,?,?,?,?,?)",
                      (periode, sum(x["summe"] for x in liste), sum(x["reich"] for x in liste), sum(x["land"] for x in liste),
                       sum(x["ausgaben_reich"] + x["ausgaben_land"] for x in liste), json.dumps(p), int(time.time()), k["name"]))
    lauf, monat = cur.lastrowid, sa._monatsname(periode)
    sammel = {}
    for x in liste:
        _buchen_posten(con, x, k, monat, f"AK-{periode}", sammel=sammel)
        con.execute("INSERT INTO ak_posten (lauf, staat, name, bip, summe, reich, land, ausgaben_reich, ausgaben_land, quote, vert_reich, vert_land) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (lauf, x["staat"], x["name"], x["bip"], x["summe"], x["reich"], x["land"], x["ausgaben_reich"], x["ausgaben_land"], x["quote"],
                     x["vert_reich"], x["vert_land"]))
    _reich_buchen(con, sammel, k, monat, f"AK-{periode}")
    import etatplan
    for x in liste:   # Verteilung auf die Politikfelder des Monats festhalten (Reich aufsummiert über alle Posten)
        if x["reichsgebiet"] or x["verteilung_land"]:
            etatplan.verteilung_speichern(con, lauf, {"staat": x["staat"], "verteilung_land": x["verteilung_land"]})
    etatplan.zuf_speichern(con, lauf, liste)   # Bevölkerungszufriedenheit des Monats
    import entwicklung
    entwicklung.speichern(con, periode, liste)   # Entwicklung (Gesundheit, Bildung, Sicherheit, Bevölkerung) des Monats
    import energie
    energie.speichern(con, periode, liste)       # Energiebilanz des Monats
    import schiene
    con.execute("SAVEPOINT schiene")             # Fonds für das Transportwesen, Unterhalt und Zustand des Schienennetzes (Fehler dort halten den Lauf nicht auf)
    try:
        schiene.monatslauf(con, periode, liste, k)
        con.execute("RELEASE schiene")
    except Exception:
        log.exception("Schienennetz: Monatslauf %s fehlgeschlagen", periode)
        con.execute("ROLLBACK TO schiene")
        con.execute("RELEASE schiene")
    import krisen
    krisen.pruefen(con, periode, liste)          # Krisen eröffnen: Handlungszwang für die Landesherren
    for kat, _ in etatplan.KATEGORIEN:
        con.execute("INSERT OR REPLACE INTO ep_verteilung (lauf, schl, kategorie, betrag) VALUES (?,?,?,?)",
                    (lauf, "reich", kat, sum(x["verteilung_reich"].get(kat, 0) for x in liste)))
    geld.protokoll(con, k, "Staatshaushalt", f"{monat}: Einnahmen {mark(sum(x['summe'] for x in liste))}, Pflichtausgaben "
                                             f"{mark(sum(x['ausgaben_reich'] + x['ausgaben_land'] for x in liste))}, Verteidigung "
                                             f"{mark(sum(x['vert_reich'] + x['vert_land'] for x in liste))}")
    con.commit()
    kronsteuer_buchen(con, periode, k)              # Kronsteuer der Bevölkerung an die Crown Estates
    import verteidigung
    verteidigung.instandhaltung(con, periode, k)   # Instandhaltung des Militärgeräts im selben Monat
    return lauf


def verteidigung_einbuchen(con, periode, k):
    """Für einen schon gebuchten Monat ohne Verteidigungsetat: zweigt den Etat nachträglich aus den Pflichtausgaben ab
    (Berichtigung der Pflichtausgaben, dann Kasse → Verteidigungskasse). Reich/Teilstaat-Aufteilung der Einnahmen bleibt unverändert."""
    import verteidigung
    l = con.execute("SELECT * FROM ak_laeufe WHERE periode=?", (periode,)).fetchone()
    if not l:
        return 0
    v = verteidigung.einstellungen(con)
    kr = kronen_je_mio_euro(con)
    monat, summe, sammel = sa._monatsname(periode), 0, {}
    for a in con.execute("SELECT * FROM ak_posten WHERE lauf=? AND vert_reich=0 AND vert_land=0", (l["id"],)).fetchall():
        rd = geld.ist_reichsgebiet({"id": a["staat"], "name": a["name"]})
        vert = int(round(a["bip"] / 12 * float(v["quote_bip"]) / 100 * kr * 100))
        vr = min(a["ausgaben_reich"], int(round(vert * float(v["anteil_reich"]) / 100)))
        vl = 0 if rd else min(a["ausgaben_land"], vert - int(round(vert * float(v["anteil_reich"]) / 100)))
        x = {"staat": a["staat"], "name": a["name"], "reichsgebiet": rd, "kasse": None if rd else geld.stellenkonto(con, "ts-" + a["staat"]),
             "reich": 0, "land": 0, "ausgaben_reich": 0, "ausgaben_land": 0, "vert_reich": 0, "vert_land": 0}
        _buchen_posten(con, dict(x, ausgaben_reich=vr, ausgaben_land=vl), k, monat, f"AK-{periode}", faktor=-1, sammel=sammel)
        _buchen_posten(con, dict(x, vert_reich=vr, vert_land=vl), k, monat, f"AK-{periode}", sammel=sammel)
        con.execute("UPDATE ak_posten SET ausgaben_reich=ausgaben_reich-?, ausgaben_land=ausgaben_land-?, vert_reich=?, vert_land=? WHERE id=?",
                    (vr, vl, vr, vl, a["id"]))
        summe += vr + vl
    _reich_buchen(con, sammel, k, monat, f"AK-{periode}")
    con.execute("UPDATE ak_laeufe SET ausgaben=ausgaben-? WHERE id=?", (summe, l["id"]))
    geld.protokoll(con, k, "Verteidigungsetat nachgebucht", f"{monat}: {mark(summe)} aus den Pflichtausgaben an die Verteidigungskassen")
    con.commit()
    return summe


def nachbuchen(con, periode, k):
    """Bringt einen bereits gebuchten Monat auf die aktuellen Sätze: bucht je Teilstaat die Differenz zu den gespeicherten Posten."""
    l = con.execute("SELECT * FROM ak_laeufe WHERE periode=?", (periode,)).fetchone()
    if not l:
        return ausfuehren(con, periode, k)
    alt = {r["staat"]: r for r in con.execute("SELECT * FROM ak_posten WHERE lauf=?", (l["id"],))}
    p = dict(geld.einstellung(con, "aufkommen"), wechselkurs=geld.einstellung(con, "wechselkurs"))
    liste = berechnen(con, p, periode)
    monat, sammel = sa._monatsname(periode), {}
    for x in liste:
        a = alt.get(x["staat"])
        d = dict(x)
        for f in ("reich", "land", "ausgaben_reich", "ausgaben_land", "vert_reich", "vert_land"):
            d[f] = x[f] - (a[f] if a else 0)
        plus = {f: max(0, d[f]) for f in ("reich", "land", "ausgaben_reich", "ausgaben_land", "vert_reich", "vert_land")}
        minus = {f: max(0, -d[f]) for f in ("reich", "land", "ausgaben_reich", "ausgaben_land", "vert_reich", "vert_land")}
        _buchen_posten(con, dict(x, **plus), k, monat, f"AK-{periode}", sammel=sammel)
        if any(minus.values()):
            _buchen_posten(con, dict(x, **minus), k, monat, f"AK-{periode}", faktor=-1, sammel=sammel)
        if a:
            con.execute("UPDATE ak_posten SET bip=?, summe=?, reich=?, land=?, ausgaben_reich=?, ausgaben_land=?, quote=?, vert_reich=?, vert_land=? WHERE id=?",
                        (x["bip"], x["summe"], x["reich"], x["land"], x["ausgaben_reich"], x["ausgaben_land"], x["quote"], x["vert_reich"], x["vert_land"], a["id"]))
        else:
            con.execute("INSERT INTO ak_posten (lauf, staat, name, bip, summe, reich, land, ausgaben_reich, ausgaben_land, quote, vert_reich, vert_land) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (l["id"], x["staat"], x["name"], x["bip"], x["summe"], x["reich"], x["land"], x["ausgaben_reich"], x["ausgaben_land"], x["quote"],
                     x["vert_reich"], x["vert_land"]))
    _reich_buchen(con, sammel, k, monat, f"AK-{periode}")
    con.execute("UPDATE ak_laeufe SET summe=?, reich=?, laender=?, ausgaben=?, parameter=? WHERE id=?",
                (sum(x["summe"] for x in liste), sum(x["reich"] for x in liste), sum(x["land"] for x in liste),
                 sum(x["ausgaben_reich"] + x["ausgaben_land"] for x in liste), json.dumps(p), l["id"]))
    geld.protokoll(con, k, "Staatshaushalt nachgebucht", f"{monat} auf die aktuellen Sätze gebracht: Einnahmen {mark(sum(x['summe'] for x in liste))}")
    con.commit()
    return l["id"]


async def automatik(app):
    """Hintergrund: einmal je Kalendermonat automatisch buchen (Einstellung „automatisch“)."""
    await asyncio.sleep(20)
    while True:
        try:
            con = app["db"]
            if geld.einstellung(con, "aufkommen").get("automatisch"):
                periode = date.today().strftime("%Y-%m")
                if ausfuehren(con, periode, SYSTEM):
                    log.info("Staatshaushalt %s automatisch gebucht", periode)
        except Exception:
            log.exception("Staatshaushalt: automatischer Lauf fehlgeschlagen")
        await asyncio.sleep(1800)


# ---------------------------------------------------------------- Seiten

def _gebiet(sid, name):
    return name


def summen(liste):
    s = lambda f: sum(x[f] for x in liste)
    return {"ein": s("summe"), "reich": s("reich"), "land": s("land"), "aus_reich": s("ausgaben_reich"), "aus_land": s("ausgaben_land"),
            "vert_reich": s("vert_reich"), "vert_land": s("vert_land")}


def _zahl(x):
    return f"{x:,.0f}".replace(",", ".")


def _ew(x):
    return f'{x / 1e6:,.2f}'.replace(",", "X").replace(".", ",").replace("X", ".") + " Mio." if x >= 1e5 else _zahl(x)


def _pz(x):
    return f"{x:.1f} %".replace(".", ",")


def lage(con, liste, besoldung_reich=0):
    """Monatliche Haushaltslage des Reiches (Heller): Einnahmen, Pflichtausgaben, Etats der Behörden, Besoldung über die Reichskasse."""
    import etat
    s = summen(liste)
    frei_reich = s["reich"] - s["aus_reich"] - s["vert_reich"]
    etats = sum(etat.etats(con).values())
    return {"ein": s["ein"], "reich": s["reich"], "frei_reich": frei_reich, "etats": etats, "besoldung": besoldung_reich,
            "saldo": frei_reich - etats - besoldung_reich, "frei_land": s["land"] - s["aus_land"] - s["vert_land"],
            "verteidigung": s["vert_reich"] + s["vert_land"]}


def prognose_html(con, liste, besoldung_reich=0):
    l = lage(con, liste, besoldung_reich)
    kz = [("Steuereinnahmen im Monat", l["ein"]), ("davon an das Reich", l["reich"]), ("Reich frei verfügbar¹", l["frei_reich"]),
          ("Etats der Behörden (Monat)", l["etats"]), ("Besoldung über die Reichskasse", l["besoldung"]),
          ("Überschuss des Reiches" if l["saldo"] >= 0 else "Defizit des Reiches", l["saldo"]),
          ("Teilstaaten frei verfügbar¹", l["frei_land"]), ("Verteidigungsetat (Reich + Teilstaaten)", l["verteidigung"]),
          ("Reichskasse heute", geld.sonder(con, "reichskasse")["saldo"])]
    return '<div class="kennzahlen">' + "".join(f"<div><b>{mark(v)}</b>{esc(t)}</div>" for t, v in kz) + "</div>"


# Kompakte Reichsabgabe-Tabelle (5 statt 9 Spalten) und eingeklappte Erklärung. SCHNELL ZURÜCK: NEUE_TABELLE = False + systemctl restart imperium-dienst.
NEUE_TABELLE = True


def tabelle_html(liste):
    """Reichsabgabe je Teilstaat: Kennzahlen, Abgabequote, Einnahmen, Anteil Reich/Teilstaat."""
    zeilen = []
    for x in sorted(liste, key=lambda x: (not x["reichsgebiet"], -x["summe"])):
        kopf = x["bip"] * 1e6 / x["ew"] if x["ew"] else 0
        quote = ('<b>100 %</b> <span class="az">Reich</span>' if x["reichsgebiet"] else f'<b>{_pz(x["quote"])}</b>'
                 + (f' <span class="sa-minus" title="Zuschlag wegen Haushaltsnotlage">⚠ +{x["zuschlag"]:g}</span>' if x.get("zuschlag") else "")
                 + (f'<br><span class="az" title="Abgabe ohne die Obergrenze: {_pz(x["quote_theorie"])} = {mark(x["reich_theorie"])} im Monat">'
                    f'ohne Grenze {_pz(x["quote_theorie"])}</span>' if x["quote_theorie"] > x["quote"] + 0.05 else ""))
        an_reich = geld.mark_kurz(x["reich"]) + (f'<br><span class="az" title="Abgabe ohne die Obergrenze">ohne Grenze {geld.mark_kurz(x["reich_theorie"])}</span>'
                                                 if not x["reichsgebiet"] and x["reich_theorie"] > x["reich"] else "")
        if NEUE_TABELLE:   # kompakt: Kennzahlen des Gebiets in eine Zeile, „frei“ unter „bleibt“
            frei = geld.mark_kurz(x["land"] - x["ausgaben_land"] - x["vert_land"]) if x["land"] else "–"
            zeilen.append((f'{__import__("wappen").klein(x["staat"], x["name"])}<b>{esc(_gebiet(x["staat"], x["name"]))}</b><br><span class="az">{_ew(x["ew"])} Einw. · {_zahl(kopf)} € je Kopf · {_zahl(x["km2"])} km²</span>',
                           quote, geld.mark_kurz(x["summe"]), an_reich,
                           (geld.mark_kurz(x["land"]) + f'<br><span class="az" title="Nach Pflichtausgaben (¹)">davon frei¹ {frei}</span>') if x["land"] else "–"))
            continue
        zeilen.append((esc(_gebiet(x["staat"], x["name"])), _ew(x["ew"]), f"{_zahl(kopf)} €", f'{_zahl(x["km2"])} km²', quote,
                       geld.mark_kurz(x["summe"]), an_reich, geld.mark_kurz(x["land"]) if x["land"] else "–",
                       geld.mark_kurz(x["land"] - x["ausgaben_land"] - x["vert_land"]) if x["land"] else "–"))
    if NEUE_TABELLE:
        return amt.tabelle(["Gebiet", "Reichsabgabe", "Steuern / Monat", "an das Reich", "bleibt dem Teilstaat"], zeilen, klasse="sa-haushalt")
    return amt.tabelle(["Gebiet", "Einwohner", "BIP je Kopf", "Fläche", "Reichsabgabe", "Steuern / Monat", "an das Reich", "bleibt dem Teilstaat",
                        "davon frei¹"], zeilen, klasse="sa-haushalt")


def erklaerung_html(p):
    w = dict(VORGABE_GEWICHTE, **(p.get("gewichte") or {}))
    kopf, fuss = (('<details class="sa-auf"><summary>So entsteht die Reichsabgabe (mit Erklärung zu ¹)</summary><div class="sa-erkl" style="border:0;padding:0;margin:0"><ol>', '</ol></div></details>')
                  if NEUE_TABELLE else ('<div class="sa-erkl"><b>So entsteht die Reichsabgabe</b><ol>', '</ol></div>'))
    return (kopf +
            f'<li>Jeder Teilstaat nimmt im Monat <b>{esc(str(p["steuerquote"]))} %</b> seiner Wirtschaftsleistung (BIP ÷ 12) an Steuern ein.</li>'
            f'<li>Davon führt er einen eigenen Prozentsatz an das Reich ab. Er richtet sich nach <b>Bevölkerung ({w["bevoelkerung"]} %)</b>, '
            f'<b>Einkommen pro Kopf ({w["einkommen"]} %)</b> und <b>Fläche ({w["flaeche"]} %)</b> im Vergleich zum Durchschnitt: '
            'große, reiche und weitläufige Teilstaaten zahlen einen höheren Satz.</li>'
            f'<li>Rechnerisch ergibt das im Schnitt <b>{esc(str(p["reichsanteil"]))} %</b>, mindestens {esc(str(p.get("quote_min", 20)))} %. '
            f'<b>Höchstens {esc(str(p.get("quote_max", 33)))} % des Etats</b> gehen aber an das Reich – diese Obergrenze gilt immer, auch bei einem Zuschlag '
            'wegen Haushaltsnotlage. Was ein Teilstaat ohne die Grenze zahlen müsste, steht jeweils darunter („ohne Grenze“). '
            'Die Reichsunmittelbaren Territorien sind das Reich selbst.</li>'
            f'<li>¹ Pflichtausgaben für die Bevölkerung ({esc(str(p.get("ausgabenquote", 97)))} %) sind abgezogen – ein Teil davon ist als '
            f'<a href="{PFAD}verteidigung/">Verteidigungsetat</a> zweckgebunden; der Rest steht Reich und Landesherren frei zur Verfügung. '
            f'Wie das Ausgabenbudget auf Politikfelder verteilt wird, bestimmen Reich und Teilstaaten in der <a href="{PFAD}etatverteilung/">Etatverteilung</a>. '
            'Aus dem Anteil des Reiches werden die Etats der Behörden bezahlt, die Behörden zahlen davon ihre Mitarbeiter.</li>' + fuss)


def rp_html(request, con):
    """Stellschrauben des Staatshaushalts für die RP-Leitungssicht (/schatzamt/rp/stellschrauben/)."""
    p = geld.einstellung(con, "aufkommen")
    c = amt.csrf_feld(request)
    w = dict(VORGABE_GEWICHTE, **(p.get("gewichte") or {}))
    feld = lambda i, n, t, v: f'<div><label for="{i}">{t}</label><input type="text" id="{i}" name="{n}" value="{esc(str(v))}"></div>'
    periode = date.today().strftime("%Y-%m")
    gebucht = con.execute("SELECT 1 FROM ak_laeufe WHERE periode=?", (periode,)).fetchone()
    form = (''
             f'<form class="sa-formular" method="post" action="{PFAD}haushalt/">{c}'
             '<h3>Einnahmen und Ausgaben</h3><div class="zeilen">'
             + feld("q", "steuerquote", "Steuerquote (% des BIP)", p["steuerquote"])
             + feld("a", "ausgabenquote", "Pflichtausgaben (% der Einnahmen)", p.get("ausgabenquote", 97))
             + feld("w", "wechselkurs", "Wechselkurs (€ je Krone)", geld.einstellung(con, "wechselkurs"))
             + '</div><h3>Reichsabgabe der Teilstaaten</h3><div class="zeilen">'
             + feld("r", "reichsanteil", "Rechnerischer Durchschnitt an das Reich (%)", p["reichsanteil"])
             + feld("mi", "quote_min", "Mindestens (%)", p.get("quote_min", 20)) + feld("ma", "quote_max", "Obergrenze der Abgabe (% des Etats)", p.get("quote_max", 33))
             + '</div><div class="zeilen">'
             + feld("gb", "g_bevoelkerung", "Gewicht Bevölkerung", w["bevoelkerung"]) + feld("ge", "g_einkommen", "Gewicht Einkommen pro Kopf", w["einkommen"])
             + feld("gf", "g_flaeche", "Gewicht Fläche", w["flaeche"])
             + f'</div><label><input type="checkbox" name="automatisch" value="1"{" checked" if p.get("automatisch") else ""}> Jeden Monat automatisch buchen</label>'
             f'<p class="sa-hinweis">Richtwerte Deutschland: Steuerquote rund 24 % des BIP, davon etwa 43 % an Bund und EU. Änderungen gelten ab dem nächsten gebuchten Monat.</p>'
             f'<div class="aktionen"><button class="btn" type="submit">{amt.ic("check")}Speichern</button></div></form>')

    buchen_form = "" if gebucht else (f'<form method="post" action="{PFAD}haushalt/buchen">{c}<div class="aktionen">'
                                    f'<button class="btn zweit" type="submit">{amt.ic("check")}Haushalt {esc(sa._monatsname(periode))} jetzt buchen</button></div></form>')
    return "<h2>Staatshaushalt</h2>" + form + buchen_form


@sa.seite("staat")
async def seite(request, k):
    import besoldung
    con = request.app["db"]
    p = geld.einstellung(con, "aufkommen")
    liste = berechnen(con, p)
    try:
        besoldung_reich = sum(x["brutto"] for x in await besoldung.berechnen(request.app, con) if x["zahlstelle"] == "reichskasse")
    except Exception:
        besoldung_reich = 0
    periode = date.today().strftime("%Y-%m")
    gebucht = con.execute("SELECT * FROM ak_laeufe WHERE periode=?", (periode,)).fetchone()
    eur = lambda h: f'{h / 100 * geld.wechselkurs(con) / 1e9:,.1f} Mrd. €'.replace(",", "X").replace(".", ",").replace("X", ".")
    leitung = geld.ist_leitung(k)
    c = amt.csrf_feld(request)
    w = dict(VORGABE_GEWICHTE, **(p.get("gewichte") or {}))
    status = (f'<p class="sa-status ok">{amt.ic("check")}Der Haushalt für {esc(sa._monatsname(periode))} ist gebucht.</p>' if gebucht else
              f'<p class="sa-status">{amt.ic("clock")}Der Haushalt für {esc(sa._monatsname(periode))} ist noch nicht gebucht'
              + (' – er wird automatisch gebucht.' if p.get("automatisch") else '.') + '</p>')
    feld = lambda i, n, t, v: f'<div><label for="{i}">{t}</label><input type="text" id="{i}" name="{n}" value="{esc(str(v))}"></div>'
    stell = ""
    laeufe = con.execute("SELECT * FROM ak_laeufe ORDER BY id DESC LIMIT 24").fetchall()
    inhalt = (f'<h1>{amt.ic("chart-column")} Staatshaushalt</h1>{amt.meldung(request)}'
              f'<p class="az">Monatliche Steuereinnahmen aus der Wirtschaftsleistung der Bevölkerung – im Jahr {eur(summen(liste)["ein"] * 12)} '
              f'(1 Kr = {esc(str(geld.einstellung(con, "wechselkurs")))} €).</p>'
              + status + prognose_html(con, liste, besoldung_reich) + erklaerung_html(p)
              + '<h2>Reichsabgabe der Teilstaaten</h2><div style="overflow-x:auto">' + tabelle_html(liste) + '</div>' + stell
              + f'<details class="sa-auf"><summary>{amt.ic("clock")}Gebuchte Monate ({len(laeufe)})</summary>'
              + amt.tabelle(["Monat", "Einnahmen", "Reich", "Teilstaaten", "Pflichtausgaben", "Gebucht"],
                            [(esc(sa._monatsname(l["periode"])), geld.mark_kurz(l["summe"]), geld.mark_kurz(l["reich"]),
                              geld.mark_kurz(l["laender"]), geld.mark_kurz(l["ausgaben"]),
                              f'{amt._zeit(l["zeit"])} · {esc(l["autor_name"])}') for l in laeufe], "Noch kein Monat gebucht.") + '</details>')
    return sa.ant(request, k, "Staatshaushalt", "sa-staatshaushalt", inhalt)


async def speichern(request):
    k = await anmeldung.konto(request)
    if not sa.ist_rp(k):
        raise web.HTTPForbidden()
    form = await sa.formular(request)
    con = request.app["db"]
    werte = {n: geld.prozent_lesen(form.get(n)) for n in ("steuerquote", "reichsanteil", "ausgabenquote", "quote_min", "quote_max",
                                                          "g_bevoelkerung", "g_einkommen", "g_flaeche")}
    try:
        w = float(str(form.get("wechselkurs", "")).replace(",", "."))
    except ValueError:
        w = 0
    if any(v is None for v in werte.values()) or not 0.01 <= w <= 1000 or werte["quote_min"] > werte["reichsanteil"] or werte["quote_max"] < werte["quote_min"] or not 0 < werte["quote_max"] <= 100 \
            or not (werte["g_bevoelkerung"] + werte["g_einkommen"] + werte["g_flaeche"]):
        sa.weiter(sa.RP_STELL, "Bitte gültige Werte angeben (Mindestens ≤ Durchschnitt, Mindestens ≤ Obergrenze, mindestens ein Gewicht über 0).", True)
    ganz = lambda x: int(x) if x == int(x) else x
    geld.einstellung_setzen(con, "aufkommen", {
        "steuerquote": ganz(werte["steuerquote"]), "reichsanteil": ganz(werte["reichsanteil"]), "ausgabenquote": ganz(werte["ausgabenquote"]),
        "quote_min": ganz(werte["quote_min"]), "quote_max": ganz(werte["quote_max"]),
        "gewichte": {"bevoelkerung": ganz(werte["g_bevoelkerung"]), "einkommen": ganz(werte["g_einkommen"]), "flaeche": ganz(werte["g_flaeche"])},
        "automatisch": form.get("automatisch") == "1"}, k)
    geld.einstellung_setzen(con, "wechselkurs", f"{w:g}".replace(".", ","), k)
    con.commit()
    sa.weiter(sa.RP_STELL, "Gespeichert; die Sätze gelten ab dem nächsten gebuchten Monat.")


async def buchen(request):
    k = await anmeldung.konto(request)
    if not sa.ist_rp(k):
        raise web.HTTPForbidden()
    await sa.formular(request)
    con = request.app["db"]
    periode = date.today().strftime("%Y-%m")
    lauf = ausfuehren(con, periode, k)
    sa.weiter(sa.RP_STELL, f"Haushalt {sa._monatsname(periode)} gebucht." if lauf else "Dieser Monat ist bereits gebucht.", not lauf)


def finanzen_html(con):
    """Für die staatliche Seite „Reichsfinanzen“: letzter gebuchter Monat je Teilstaat."""
    l = con.execute("SELECT * FROM ak_laeufe ORDER BY id DESC LIMIT 1").fetchone()
    if not l:
        return ""
    return (f'<h2>Staatshaushalt · {esc(sa._monatsname(l["periode"]))}</h2>'
            f'<p class="az">Steuereinnahmen {mark(l["summe"])} – davon Reich {mark(l["reich"])}, Teilstaaten {mark(l["laender"])}; '
            f'Pflichtausgaben {mark(l["ausgaben"])}. <a href="{PFAD}haushalt/">Reichsabgabe je Teilstaat →</a></p>')


def registrieren(app):
    einrichten(app["db"])
    geld.einrichten(app["db"])   # Sonderkonto „volkswirtschaft“
    geld.BUCHUNGSART["staatsausgaben"] = "Pflichtausgaben (simuliert)"
    geld.BUCHUNGSART["reichsabgabe"] = "Reichsabgabe"
    app.router.add_get(PFAD + "haushalt/", seite)
    app.router.add_post(PFAD + "haushalt/", speichern)
    app.router.add_post(PFAD + "haushalt/buchen", buchen)

    async def alt(request):   # alte Adresse
        raise web.HTTPMovedPermanently(PFAD + "haushalt/")
    app.router.add_get(PFAD + "amt/aufkommen/", alt)

    async def start(app_):
        app_["aufkommen_aufgabe"] = asyncio.get_event_loop().create_task(automatik(app_))

    async def stopp(app_):
        app_["aufkommen_aufgabe"].cancel()
    app.on_startup.append(start)
    app.on_cleanup.append(stopp)
