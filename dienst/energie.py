"""Energiesystem: Angebot (Kraftwerke), Bedarf (Bevölkerung, Industrie, Veredelung, Militär), Versorgungslage und ihre Folgen – je Haushalt (Teilstaat „ts-<sid>“ und Reich „reich“ = Reichsunmittelbare Territorien).

Einheit: GWh je Monat.

Bedarf (Sätze nur in der RP-Leitungsansicht: /schatzamt/rp/energie/)
  · Bevölkerung: pauschal Einwohner × kWh je Kopf und Monat (Haushalte, Heizung, Alltag).
  · Industrie: BIP (Mio. €, monatlich) × GWh je Mio. € – die Grundlast der Wirtschaft.
  · Veredelung: jede Veredelung im Handel (Stahl, Aluminium, Treibstoff) verbraucht Energie je Tonne; sie wird nur ausgeführt, solange der Teilstaat
    noch freie Energie hat, und zählt im laufenden Monat zum Bedarf.
  · Militär: wenige MWh je Gerät und Monat (Instandhaltung); bei Unterversorgung sinkt zusätzlich die Einsatzbereitschaft (verteidigung.instandhaltung).
Angebot: Kraftwerke (Tabelle en_kraftwerke). Beim ersten Zugriff bekommt jeder Haushalt seine reale Stromerzeugung als Grundausstattung (karte_daten/energie.json,
  erzeugt von werkzeuge/energie_grundausstattung.py aus Eurostat und Kraftwerksregistern; ohne Kernkraft, ohne Reserve – ein Defizit ist der reale Wert des Gebiets). Ausbau: Landesherren (Reich: Schatzamt-Leitung) bauen Kraftwerke sofort und zahlen den ganzen Preis auf einmal aus der Staats- bzw. Reichskasse an die Volkswirtschaft
  (Buchung „Energieausbau“ in Kasse & Umsätze, keine Raten, keine Überziehung). Gebaut wird nur, soweit der frei verfügbare Betrag des INDUSTRIE-ETATS des Monats reicht:
  Industrie-Etat − Instandhaltung (je erzeugter GWh, jeden Monat) − schon in diesem Monat Gebautes. Diese Lasten verringern, was der Industrie-Etat für die Industrie selbst
  übrig lässt (entwicklung.entwickeln: ind_faktor), und die „verfügbaren“ Mittel der Industrie-Scheibe im Tortendiagramm (etatplan). Stilllegung sowie alle Sätze ändert nur die RP-Leitung (/schatzamt/rp/energie/).
Veredelungs-Boni (monatlich, aus dem Lager des Haushalts): Treibstoff steigert die Energieerzeugung (bis +100 %), Aluminium die Effizienz der Industrie (bis +100 %, d. h. weniger
  Energiebedarf), Stahl senkt die Preise für Militärgerät (bis −10 %). Bonus = Lagerbestand ÷ Richtmenge (feste Tonnenzahl für 100 %, Sätze richt_*, Vorgabe 100.000 t), höchstens 100 %. Zum Monatswechsel
  wird die Richtmenge aus dem Lager verbraucht (monatswechsel), danach ist der Bonus weg; Überschuss darüber bleibt. Herstellen und Zukaufen (Handel) füllen das Lager, Verkaufen leert es.
Energiemarkt (/schatzamt/energie/markt/): Haushalte mit Überschuss bieten GWh zu einem selbst gesetzten Preis an; Haushalte mit Versorgung unter „kauf_unter“ % kaufen,
  höchstens ihren Fehlbetrag, in Prozent des Angebots (mehrere Käufer teilen sich ein Angebot, bis es leer ist), aus der Staats- bzw. Reichskasse (darf überzogen werden) an die Kasse des Verkäufers. Angebote und Käufe gelten nur für den laufenden Monat.
Versorgung bei Knappheit: zuerst die Bevölkerung, dann das Militär, zuletzt Industrie und Veredelung.
Folgen (entwicklung.entwickeln ruft wirkungen_fuer): Unterversorgung der Bevölkerung senkt die Zufriedenheit, mangelnde Gesamtversorgung verschiebt die Zielwerte der
  Infrastruktur (Wasser, Müll, Straßen) nach unten, fehlende Energie für die Industrie das Industrieniveau und das BIP pro Kopf. Fossile Kraftwerke belasten das Klima (CO₂).
Statistik: Monatswerte (en_monat, beim Buchen des Haushaltsmonats), Verlauf, Vergleich aller Haushalte. Reiter „Energie“ bei „Mein Teilstaat“ und im Reichshaushalt.
Tabellen: en_kraftwerke, en_monat, en_nutzung.
"""
import asyncio
import json
import logging
import math
import time

from aiohttp import web

import amt
import anmeldung
import geld
import schatzamt as sa

esc = amt.esc
log = logging.getLogger("energie")
PFAD = sa.PFAD + "energie/"
RPE = sa.PFAD + "rp/energie/"

amt.ICONS.setdefault("zap", '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>')
geld.BUCHUNGSART.setdefault("energie", "Energieausbau")
geld.BUCHUNGSART.setdefault("energiehandel", "Energiehandel")

geld.VORGABEN.setdefault("energie", {
    "haushalt_kwh": 318,          # kWh je Einwohner und Monat (Eurostat 2023: Inlandsnachfrage ohne Industrieanteil, bezogen auf die Einwohner des Spielgebiets)
    "industrie_gwh_je_mio": 0.0494,  # GWh je Mio. € BIP (Eurostat 2023: Industrieanteil der Inlandsnachfrage, bezogen auf das BIP)
    "mil_mwh_je_geraet": 8,       # MWh je Militärgerät und Monat
    "ver_stahl": 2.0, "ver_aluminium": 15.0, "ver_treibstoff": 0.6,   # MWh je Tonne Erzeugnis (Veredelung)
    "zuf_max": 45, "infra_max": 60, "ind_max": 70,   # größte Abzüge (Zufriedenheit in Punkten, Zielwerte der Indikatoren, Industrie)
    "leistung_faktor": 120,       # % der Tabellenleistung aller Kraftwerke, auch der bestehenden (20.11.2026: +20 %; Instandhaltung bleibt auf der Tabellenleistung)
    "bau_faktor": 100,            # % der Baukosten
    "instand_faktor": 100,        # % der Instandhaltungssätze (Kr je erzeugter GWh, siehe INSTAND)
    "kauf_unter": 60,             # Versorgung in %, unter der am Energiemarkt gekauft werden darf
    "richt_treibstoff": 100000, "richt_aluminium": 100000, "richt_stahl": 100000,   # Tonnen im Lager für 100 % Bonus (und Verbrauch je Monatswechsel)
})
SAETZE = [("haushalt_kwh", "Verbrauch je Einwohner (kWh/Monat)"), ("industrie_gwh_je_mio", "Industrie (GWh je Mio. € BIP)"), ("mil_mwh_je_geraet", "Militärgerät (MWh/Monat je Gerät)"),
          ("ver_stahl", "Veredelung Stahl (MWh/t)"), ("ver_aluminium", "Veredelung Aluminium (MWh/t)"),
          ("ver_treibstoff", "Veredelung Treibstoff (MWh/t)"), ("zuf_max", "Höchstabzug Zufriedenheit (Punkte)"), ("infra_max", "Höchstabzug Infrastruktur (Punkte)"),
          ("ind_max", "Höchstabzug Industrie (Punkte)"), ("leistung_faktor", "Leistung aller Kraftwerke (% der Tabelle)"), ("bau_faktor", "Baukosten (% der Tabelle)"), ("instand_faktor", "Instandhaltung (% der Tabelle)"),
          ("kauf_unter", "Zukauf am Markt erlaubt unter Versorgung (%)"),
          ("richt_treibstoff", "Treibstoff für 100 % Bonus (t)"), ("richt_aluminium", "Aluminium für 100 % Bonus (t)"), ("richt_stahl", "Stahl für 100 % Bonus (t)")]
BONUSWAREN = [("treibstoff", "Treibstoff"), ("aluminium", "Aluminium"), ("stahl", "Stahl")]
BONUS_MAX = {"treibstoff": 100.0, "aluminium": 100.0, "stahl": 10.0}   # % bei vollem Bonus: Energieerzeugung +, Effizienz der Industrie +, Preise für Militärgerät −
VEREDELUNG = {"stahl": "ver_stahl", "aluminium": "ver_aluminium", "treibstoff": "ver_treibstoff"}

# Jedes Kraftwerk hat eine feste Leistung (Schlüssel, Name, Leistung je Anlage in GWh/Monat, Preis je Anlage in Mio. Kr – hohe Preise, keine Bauzeit –, Klima-Gewicht)
TYPEN = [("kohle", "Kohlekraftwerk", 320, 9600, 1.00), ("gas", "Gaskraftwerk", 200, 4000, 0.55), ("oel", "Ölkraftwerk", 45, 900, 0.80), ("kern", "Kernkraftwerk", 800, 88000, 0.03),
         ("wasser", "Wasserkraftwerk", 35, 2450, 0.0), ("wind", "Windpark", 22, 660, 0.0), ("solar", "Solarpark", 9, 225, 0.0), ("biomasse", "Biomassekraftwerk", 10, 350, 0.25)]
TYP = {t[0]: t for t in TYPEN}
# Instandhaltung in Kr je erzeugter GWh und Monat (Richtwerte für Betrieb und Wartung der Anlagen; Grundlage der Lasten auf den Industrie-Etat)
# Fossile und Kernkraftwerke braucht ein Bodenerzvorkommen im Gebiet (Förderung laut Handel/Lagerstätten): Rohstoff-Schlüssel und Name. Uran gibt es noch nirgends.
ANFORDERUNG = {"kohle": ("braunkohle", "Braunkohle"), "gas": ("erdgas", "Erdgas"), "oel": ("erdoel", "Erdöl"), "kern": ("uran", "Uran")}
INSTAND = {"kohle": 9000, "gas": 5000, "oel": 8000, "kern": 12000, "wasser": 3000, "wind": 6000, "solar": 4500, "biomasse": 15000}
FARBEN = ["#6b7280", "#eb6834", "#8b5a2b", "#e34948", "#2a78d6", "#1baf7a", "#eda100", "#008300"]
FOSSIL = ("kohle", "gas", "oel")
TRAEGER = {"kohle": "Kohle", "gas": "Erdgas", "oel": "Erdöl", "kern": "Kernenergie", "wasser": "Wasserkraft", "wind": "Windkraft", "solar": "Solarenergie", "biomasse": "Biomasse"}
KLIMA_NEUTRAL = 0.3375   # gewichteter Klima-Anteil der Standardmischung
SCHEMA = """
CREATE TABLE IF NOT EXISTS en_kraftwerke (id INTEGER PRIMARY KEY AUTOINCREMENT, schl TEXT NOT NULL, typ TEXT NOT NULL, gwh REAL NOT NULL, ab TEXT NOT NULL DEFAULT '',
    bezahlt INTEGER NOT NULL DEFAULT 0, von TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS en_kw_s ON en_kraftwerke (schl);
CREATE TABLE IF NOT EXISTS en_monat (periode TEXT NOT NULL, schl TEXT NOT NULL, angebot REAL NOT NULL, bev REAL NOT NULL, ind REAL NOT NULL, mil REAL NOT NULL,
    ver REAL NOT NULL, v_hh REAL NOT NULL, v_ind REAL NOT NULL, v_ges REAL NOT NULL, ew INTEGER NOT NULL DEFAULT 0, mix TEXT NOT NULL DEFAULT '', PRIMARY KEY (periode, schl));
CREATE TABLE IF NOT EXISTS en_nutzung (id INTEGER PRIMARY KEY AUTOINCREMENT, periode TEXT NOT NULL, schl TEXT NOT NULL, art TEXT NOT NULL, gwh REAL NOT NULL,
    text TEXT NOT NULL DEFAULT '', autor TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS en_nu_s ON en_nutzung (schl, periode);
CREATE TABLE IF NOT EXISTS en_lauf (periode TEXT PRIMARY KEY, zeit INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS en_speicher (periode TEXT NOT NULL, schl TEXT NOT NULL, anfang REAL NOT NULL, entladung REAL NOT NULL, ladung REAL NOT NULL, ende REAL NOT NULL, PRIMARY KEY (periode, schl));
CREATE TABLE IF NOT EXISTS en_raten (id INTEGER PRIMARY KEY AUTOINCREMENT, schl TEXT NOT NULL, text TEXT NOT NULL, gesamt INTEGER NOT NULL, offen INTEGER NOT NULL,
    rate INTEGER NOT NULL, zuletzt TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS en_angebote (id INTEGER PRIMARY KEY AUTOINCREMENT, periode TEXT NOT NULL, schl TEXT NOT NULL, menge REAL NOT NULL, rest REAL NOT NULL,
    preis INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'offen', autor TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS en_an_p ON en_angebote (periode, status);
CREATE TABLE IF NOT EXISTS en_geschaefte (id INTEGER PRIMARY KEY AUTOINCREMENT, periode TEXT NOT NULL, angebot INTEGER NOT NULL, verkaeufer TEXT NOT NULL, kaeufer TEXT NOT NULL,
    menge REAL NOT NULL, preis INTEGER NOT NULL, summe INTEGER NOT NULL, autor TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS en_ge_p ON en_geschaefte (periode, verkaeufer, kaeufer);
"""


def einrichten(con):
    con.executescript(SCHEMA)
    if "aus_kasse" not in [r[1] for r in con.execute("PRAGMA table_info(en_kraftwerke)")]:
        con.execute("ALTER TABLE en_kraftwerke ADD COLUMN aus_kasse INTEGER NOT NULL DEFAULT 0")
    con.execute("DELETE FROM en_kraftwerke WHERE von='Erstausstattung'")   # frühere erfundene Erstausstattung (mit Reserve und Kernkraft) – wird real neu angelegt
    con.commit()


def einstellungen(con):
    return dict(geld.VORGABEN["energie"], **geld.einstellung(con, "energie"))


def _gwh(x):
    return f"{_de(x, 1)} GWh"


def _de(x, st=1):
    return f"{x:,.{st}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def ueberschuss_pz(b):
    """Überschuss in % des Bedarfs als HTML „(+X %)“ – nur bei Überschuss, sonst leer."""
    if b["bedarf"] <= 0 or b["frei"] <= 0.0005 * b["bedarf"]:
        return ""
    return f' <small>(+{_de(b["frei"] / b["bedarf"] * 100, 0)} %)</small>'


def verkauf_klein(b):
    """Kleine Zahl neben dem Überschuss: wie viel davon verkauft ist (und wie viel noch im Angebot steht)."""
    teile = []
    if b["verkauf"] > 0.0005:
        teile.append(f'{gwh_text(b["verkauf"])} verkauft')
    if b["reserviert"] > 0.0005:
        teile.append(f'{gwh_text(b["reserviert"])} im Angebot')
    return f' <small>({esc(", ".join(teile))})</small>' if teile else ""


def gwh_text(x):
    """GWh, ab 10.000 als TWh."""
    return f"{_de(x / 1000, 1)} TWh" if abs(x) >= 10000 else f"{_de(x, 0 if abs(x) >= 100 else 1)} GWh"


# ---------------------------------------------------------------- Bevölkerung, Bedarf

_ZB = {"t": 0.0, "d": None}


def _staaten(con):
    if time.time() - _ZB["t"] > 120 or _ZB["d"] is None:
        import aufkommen
        _ZB["d"] = aufkommen.staaten_bip(con)
        _ZB["t"] = time.time()
    return _ZB["d"]


def bevoelkerung(con, schl, periode):
    """(Einwohner, BIP in Mio. € je Jahr) des Haushalts im Monat: Werte der Karte × Bevölkerungsfaktor der Entwicklung (letzter gebuchter Stand)."""
    import entwicklung
    ew = bip = 0.0
    for s, b, e, km in _staaten(con):
        if (schl == "reich" and geld.ist_reichsgebiet(s)) or schl == "ts-" + s["id"]:
            ew += e
            bip += b
    f = entwicklung.zustand_vor(con, schl, periode).get("bev_faktor", 1.0)
    return ew * f, bip * f


def _mil_einheiten(con, schl):
    stelle = "verteidigung" if schl == "reich" else "vt-" + schl[3:]
    try:
        r = con.execute("SELECT COALESCE(SUM(anzahl),0) n FROM vt_bestand WHERE stelle=?", (stelle,)).fetchone()
        return int(r["n"] or 0)
    except Exception:
        return 0


def veredelung_verbrauch(con, schl, periode):
    r = con.execute("SELECT COALESCE(SUM(gwh),0) g FROM en_nutzung WHERE schl=? AND periode=? AND art='veredelung'", (schl, periode)).fetchone()
    return float(r["g"] or 0)


def _name(con, schl):
    import handel
    return handel.halter(con).get(schl, schl)


# ---------------------------------------------------------------- Kraftwerke

_GRUND = {"t": 0.0, "d": None}


def grundausstattung():
    """{schl: {Träger: GWh je Monat}} der realen Stromerzeugung (karte_daten/energie.json)."""
    import os
    pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "karte_daten", "energie.json")
    try:
        m = os.path.getmtime(pfad)
        if _GRUND["d"] is None or _GRUND["t"] != m:
            _GRUND["d"] = json.load(open(pfad, encoding="utf-8"))["erzeugung_gwh_monat"]
            _GRUND["t"] = m
    except (OSError, ValueError, KeyError):
        log.warning("energie.json fehlt – keine Grundausstattung")
        return {}
    return _GRUND["d"]


def sichern(con, schl, periode=None):
    """Grundausstattung: die reale Stromerzeugung des Gebiets (einmalig je Haushalt; Gebiete ohne Eintrag erzeugen nichts)."""
    if con.execute("SELECT 1 FROM en_kraftwerke WHERE schl=? LIMIT 1", (schl,)).fetchone():
        return
    eintrag = grundausstattung().get(schl, {})
    for typ, gwh in eintrag.items():
        if typ in TYP and gwh > 0:
            con.execute("INSERT INTO en_kraftwerke (schl, typ, gwh, ab, von, zeit) VALUES (?,?,?,?,?,?)", (schl, typ, round(gwh, 3), "", "Grundausstattung (real)", int(time.time())))
    if eintrag:
        con.commit()


def kraftwerke(con, schl):
    return con.execute("SELECT * FROM en_kraftwerke WHERE schl=? ORDER BY typ, id", (schl,)).fetchall()


def leistung(con):
    """Leistungsfaktor aller Kraftwerke (Einstellung „leistung_faktor“, Vorgabe 120 %) als Multiplikator."""
    return float(einstellungen(con)["leistung_faktor"]) / 100


def angebot(con, schl, periode, nominal=False):
    """Erzeugung im Monat: Kraftwerke, die in Betrieb sind (Bauende erreicht) – {typ: GWh}, mit dem Leistungsfaktor (nominal=True: Tabellenleistung, z. B. für die Instandhaltung)."""
    sichern(con, schl, periode)
    f = 1.0 if nominal else leistung(con)
    out = {}
    for r in kraftwerke(con, schl):
        if not r["ab"] or r["ab"] <= periode:
            out[r["typ"]] = out.get(r["typ"], 0.0) + float(r["gwh"]) * f
    return out


# ---------------------------------------------------------------- Bilanz

_CACHE = {}
_WECHSEL = {"p": ""}


def boni_berechnen(con, schl, basis_bedarf, s):
    """{Ware: {lager, richt, anteil}}: Bonus-Anteil 0–1 = Lagerbestand ÷ Richtmenge (feste Tonnenzahl für 100 %)."""
    import handel
    lag = handel.lager(con, schl)
    out = {}
    for w, _n in BONUSWAREN:
        richt = max(1.0, float(s["richt_" + w]))
        st = float(lag.get(w, 0))
        out[w] = {"lager": st, "richt": richt, "anteil": max(0.0, min(1.0, st / richt))}
    return out


def stahl_preisbonus(con, schl):
    """Preissenkung für Militärgerät in % durch Stahl im Lager (0 bis 10)."""
    try:
        return BONUS_MAX["stahl"] * bilanz(con, schl)["boni"]["stahl"]["anteil"]
    except Exception:
        return 0.0


def monatswechsel(con):
    """Einmal je Monat: Die Richtmenge der Boni-Erzeugnisse wird aus dem Lager verbraucht (der Bonus ist weg, Überschuss bleibt). Der allererste Lauf verbraucht nichts."""
    import etatplan
    p = etatplan.monat_heute()
    if _WECHSEL["p"] == p:
        return
    _WECHSEL["p"] = p
    if con.execute("SELECT 1 FROM en_lauf WHERE periode=?", (p,)).fetchone():
        return
    erster = con.execute("SELECT 1 FROM en_lauf LIMIT 1").fetchone() is None
    con.execute("INSERT INTO en_lauf (periode, zeit) VALUES (?,?)", (p, int(time.time())))
    if not erster:
        import handel
        s = einstellungen(con)
        for schl in handel.halter(con):
            lag = handel.lager(con, schl)
            for w, _n in BONUSWAREN:
                nehmen = int(min(float(lag.get(w, 0)), float(s["richt_" + w])))
                if nehmen > 0:
                    handel.lager_aendern(con, schl, w, -nehmen)
    con.commit()
    leeren()


def leeren():
    _CACHE.clear()


def speicher_anfang(con, schl, periode):
    """Füllstand der Batterie (GWh) zu Monatsbeginn: Endstand des letzten gebuchten Monats vor `periode` (0 ohne Vorgänger)."""
    r = con.execute("SELECT ende FROM en_speicher WHERE schl=? AND periode<? ORDER BY periode DESC LIMIT 1", (schl, periode)).fetchone()
    return float(r["ende"]) if r else 0.0


def bilanz(con, schl, periode=None, frisch=False):
    """Energiebilanz eines Haushalts im Monat. Verteilung bei Knappheit: Bevölkerung → Militär → Industrie und Veredelung."""
    import etatplan
    periode = periode or etatplan.monat_heute()
    z = _CACHE.get((schl, periode))
    if z and not frisch and time.time() - z[0] < 20:
        return z[1]
    s = einstellungen(con)
    ew, bip = bevoelkerung(con, schl, periode)
    mix = angebot(con, schl, periode)
    erz_roh = sum(mix.values())
    zukauf, verkauf = markt_fluesse(con, schl, periode)
    reserviert = reservierte_menge(con, schl, periode)
    hh = ew * float(s["haushalt_kwh"]) / 1e6
    ind_roh = bip / 12 * float(s["industrie_gwh_je_mio"])
    n_mil = _mil_einheiten(con, schl)
    mil = n_mil * float(s["mil_mwh_je_geraet"]) / 1000
    boni = boni_berechnen(con, schl, hh + ind_roh + mil, s)
    erz = erz_roh * (1 + BONUS_MAX["treibstoff"] / 100 * boni["treibstoff"]["anteil"])   # Treibstoff: Energiegewinnung effizienter
    ind = ind_roh / (1 + BONUS_MAX["aluminium"] / 100 * boni["aluminium"]["anteil"])     # Aluminium: Industrie effizienter
    S0 = erz + zukauf - verkauf
    ver = veredelung_verbrauch(con, schl, periode)
    bedarf = hh + ind + mil + ver
    # Überschuss = Batterieinhalt: Was in einem Monat nicht gebraucht oder verkauft wird, bleibt erhalten und wird zum Inhalt der Batterie gerechnet (keine Grenze, kein Verlust);
    # ein Defizit wird zuerst aus dem Inhalt gedeckt. Der Inhalt wandert von Monat zu Monat.
    anf = speicher_anfang(con, schl, periode)
    entl = min(anf, max(0.0, bedarf - S0))
    uebrig = anf - entl
    ladung = max(0.0, S0 - bedarf)
    S = S0 + entl
    rest = S
    g_hh = min(rest, hh); rest -= g_hh
    g_mil = min(rest, mil); rest -= g_mil
    g_ind = min(rest, ind + ver)
    v = lambda g, b: (g / b) if b > 1e-9 else 1.0
    fossil = sum(mix.get(t, 0) for t in FOSSIL)
    klima = sum(mix.get(t, 0) * TYP[t][4] for t in mix) / erz_roh if erz_roh else 0.0
    b = {"periode": periode, "schl": schl, "ew": ew, "bip": bip, "hh": hh, "ind": ind, "mil": mil, "ver": ver, "bedarf": bedarf, "angebot": S, "mix": mix,
         "v_hh": v(g_hh, hh), "v_mil": v(g_mil, mil), "v_ind": v(g_ind, ind + ver), "v_ges": min(1.0, v(S, bedarf)), "frei": S - bedarf, "inhalt": uebrig + ladung, "n_mil": n_mil,
         "erzeugung": erz, "erzeugung_roh": erz_roh, "boni": boni, "zukauf": zukauf, "verkauf": verkauf, "reserviert": reserviert, "frei_ver": anf + S0 - bedarf - reserviert,
         "markt_frei": max(0.0, anf + erz - verkauf - bedarf - reserviert),   # verkaufen lässt sich der Überschuss = Batterieinhalt (ohne Zugekauftes)
         "fossil": fossil / erz_roh * 100 if erz_roh else 0.0, "erneuerbar": sum(mix.get(t, 0) for t in ("wasser", "wind", "solar", "biomasse")) / erz_roh * 100 if erz_roh else 0.0,
         "klima": klima, "einstellung": s,
         "speicher": {"anfang": anf, "entladung": entl, "ladung": ladung, "ende": uebrig + ladung}}
    _CACHE[(schl, periode)] = (time.time(), b)
    return b


STUFEN = [("gut", "Gut versorgt", 85), ("moderat", "Moderate Versorgung", 60), ("mangel", "Energiemangel", 15), ("not", "Energienot", 0)]
# Stärke der Mali (Anteil der Höchstabzüge) je Versorgungswert in %: Stufen 100–85 gut, 84–60 moderat, 59–15 Mangel, 14–0 Energienot
_STAERKE = [(85, 0.0), (84, 0.10), (60, 0.35), (59, 0.45), (15, 0.85), (14, 1.0), (0, 1.0)]


def stufe(v):
    """(Schlüssel, Name) der Versorgungsstufe zu einem Versorgungswert 0–1."""
    p = round(v * 100)   # wie angezeigt: ganze Prozent
    for schl, name, ab in STUFEN:
        if p >= ab or ab == 0:
            return schl, name
    return STUFEN[-1][:2]


def staerke(v):
    """Stärke der Mali 0–1 zu einem Versorgungswert 0–1 (stückweise linear)."""
    p = max(0.0, min(100.0, float(round(v * 100))))
    if p >= _STAERKE[0][0]:
        return 0.0
    for (p1, s1), (p2, s2) in zip(_STAERKE, _STAERKE[1:]):
        if p2 <= p <= p1:
            return s2 + (s1 - s2) * (p - p2) / (p1 - p2) if p1 != p2 else s1
    return 1.0


def lage(b):
    """(Stufe, Text) der Versorgung (gut | moderat | mangel | not)."""
    st, name = stufe(b["v_ges"])
    return st, f'{name} ({_de(b["v_ges"] * 100, 0)} %)'


# ---------------------------------------------------------------- Folgen (entwicklung.entwickeln)

def wirkungen_fuer(con, schl, periode):
    """(Effekte, Verschiebungen) wie krisen.wirkungen_fuer: Mali nach Versorgungsstufe (Versorgung ≥ 85 % ohne Folgen)."""
    try:
        b = bilanz(con, schl, periode)
    except Exception:
        log.exception("Energiebilanz von %s nicht berechenbar", schl)
        return [], {}
    s = b["einstellung"]
    effekte, shift = [], {}
    st, name = stufe(b["v_ges"])
    sv = staerke(b["v_ges"])
    if sv > 0:
        zuf = -float(s["zuf_max"]) * max(sv, staerke(b["v_hh"]))   # fehlt die Bevölkerung selbst, wiegt das schwerer
        effekte.append({"hebel": "zuf_pt", "wert": zuf, "titel": name, "modul": "energie",
                        "text": f'Versorgung {_de(b["v_ges"] * 100, 0)} %: Stromausfälle und Kurzarbeit drücken die Stimmung'})
        shift["wasser"] = shift["muell"] = shift["strassen"] = -float(s["infra_max"]) * sv
        shift["industrie"] = -float(s["ind_max"]) * sv
        effekte.append({"hebel": "kopf_pct", "wert": -min(10.0, float(s["ind_max"]) / 7 * sv), "titel": name + ": Industrie", "modul": "energie",
                        "text": "Die Produktion läuft nur eingeschränkt, das Einkommen je Kopf sinkt"})
        if st == "not":
            effekte.append({"hebel": "bev_pp", "wert": -0.15, "titel": "Energienot: Abwanderung", "modul": "energie", "text": "Menschen verlassen das Land"})
    shift["co2"] = 30.0 * (b["klima"] - KLIMA_NEUTRAL)   # fossile Erzeugung belastet das Klima, saubere entlastet es
    return effekte, shift


# ---------------------------------------------------------------- Veredelung (handel.veredeln)

def veredelung_gwh(con, produkt, menge):
    s = einstellungen(con)
    return float(s.get(VEREDELUNG.get(produkt, ""), 0)) * float(menge) / 1000


def veredelung_pruefen(con, schl, produkt, menge):
    """Reicht die freie Energie des Monats? Gibt den Bedarf in GWh zurück oder wirft geld.Fehler."""
    gwh = veredelung_gwh(con, produkt, menge)
    if gwh <= 0:
        return 0.0
    b = bilanz(con, schl, frisch=True)
    if gwh > max(0.0, b["frei_ver"]) + 1e-9:
        raise geld.Fehler(f'Zu wenig Energie für die Veredelung: benötigt {gwh_text(gwh)}, frei sind in diesem Monat {gwh_text(max(0.0, b["frei_ver"]))}.')
    return gwh


def veredelung_buchen(con, schl, gwh, text, k):
    import etatplan
    if gwh > 0:
        con.execute("INSERT INTO en_nutzung (periode, schl, art, gwh, text, autor, zeit) VALUES (?,?,?,?,?,?,?)",
                    (etatplan.monat_heute(), schl, "veredelung", gwh, text[:200], k["name"] if k else "System", int(time.time())))
        leeren()


def hinweis_html(con):
    s = einstellungen(con)
    return (f'Das Lager gibt Boni bis Monatsende (<a href="{PFAD}">Energie</a>). Energie je Tonne: Stahl {_de(float(s["ver_stahl"]), 1)} MWh, '
            f'Aluminium {_de(float(s["ver_aluminium"]), 1)} MWh, Treibstoff {_de(float(s["ver_treibstoff"]), 1)} MWh.')


# ---------------------------------------------------------------- Militär (verteidigung.instandhaltung)

def mil_versorgung(con, schl):
    """Anteil der Energieversorgung des Militärs (0–1) im laufenden Monat."""
    try:
        return bilanz(con, schl)["v_mil"]
    except Exception:
        return 1.0


# ---------------------------------------------------------------- Monatswerte (aufkommen.ausfuehren)

def speichern(con, periode, liste):
    """Hält die Energiebilanz aller Haushalte des gebuchten Monats fest."""
    import json
    schl_liste = ["reich"] + ["ts-" + x["staat"] for x in liste if not x["reichsgebiet"]]
    for schl in schl_liste:
        try:
            b = bilanz(con, schl, periode, frisch=True)
        except Exception:
            log.exception("Energiemonat %s/%s nicht speicherbar", periode, schl)
            continue
        sp = b["speicher"]
        con.execute("INSERT OR REPLACE INTO en_speicher (periode, schl, anfang, entladung, ladung, ende) VALUES (?,?,?,?,?,?)", (periode, schl, sp["anfang"], sp["entladung"], sp["ladung"], sp["ende"]))
        con.execute("INSERT OR REPLACE INTO en_monat (periode, schl, angebot, bev, ind, mil, ver, v_hh, v_ind, v_ges, ew, mix) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (periode, schl, b["angebot"], b["hh"], b["ind"], b["mil"], b["ver"], b["v_hh"], b["v_ind"], b["v_ges"], int(b["ew"]), json.dumps(b["mix"])))
    leeren()


# ---------------------------------------------------------------- Ausbau und Stilllegung

def baukosten(con, typ, anzahl):
    s = einstellungen(con)
    return int(round(anzahl * TYP[typ][3] * 1e6 * 100 * float(s["bau_faktor"]) / 100))   # Heller


def bau_diesen_monat(con, schl, periode=None):
    """Heller, die in diesem Monat schon für neue Kraftwerke ausgegeben wurden (zählt gegen den Industrie-Etat des Monats)."""
    import etatplan
    from datetime import datetime
    periode = periode or etatplan.monat_heute()
    summe = 0
    for r in con.execute("SELECT bezahlt, aus_kasse, zeit FROM en_kraftwerke WHERE schl=? AND bezahlt>0", (schl,)):
        if datetime.fromtimestamp(r["zeit"]).strftime("%Y-%m") == periode:
            summe += max(0, int(r["bezahlt"]) - int(r["aus_kasse"]))   # der Teil direkt aus der Kasse belastet den Industrie-Etat nicht
    return summe


def lasten(con, schl, periode=None):
    """Monatliche Lasten der Kraftwerke auf den Industrie-Etat (Heller): Instandhaltung und die Bauausgaben des Monats."""
    import etatplan
    s = einstellungen(con)
    periode = periode or etatplan.monat_heute()
    mix = angebot(con, schl, periode, nominal=True)   # Instandhaltung nach Tabellenleistung: mehr Leistung macht den Betrieb nicht teurer
    instand = int(round(sum(g * INSTAND.get(t, 0) for t, g in mix.items()) * float(s["instand_faktor"]) / 100 * 100))
    bau = bau_diesen_monat(con, schl, periode)
    return {"instand": instand, "bau": bau, "raten": bau, "summe": instand + bau}


def industrie_frei(con, schl):
    """Frei verfügbarer Betrag des Industrie-Etats im Monat (Heller): Etat − Instandhaltung − Bau in diesem Monat."""
    return max(0, industrie_betrag(con, schl) - lasten(con, schl)["summe"])


_IND = {}


def industrie_betrag(con, schl):
    """Industrie-Etat des Haushalts im laufenden Monat (Heller): Politikfeld „Industrie“ der Etatverteilung (Reich: Summe über alle Teilstaaten)."""
    import aufkommen
    import etatplan
    z = _IND.get(schl)
    if z and time.time() - z[0] < 20:
        return z[1]
    liste = aufkommen.berechnen(con, periode=etatplan.monat_heute())
    if schl == "reich":
        b = sum(x["verteilung_reich"].get("industrie", 0) for x in liste)
    else:
        x = next((y for y in liste if "ts-" + y["staat"] == schl), None)
        b = (x["verteilung_land"] or {}).get("industrie", 0) if x else 0
    _IND[schl] = (time.time(), int(b))
    return int(b)


def industrie_faktor(con, schl, periode, betrag):
    """Immer 1 (Nutzervorgabe 15.11.2026): Instandhaltung und Bau der Kraftwerke mindern die Industrie-Investitionen und damit das BIP pro Kopf nicht mehr.
    Die Lasten bleiben als Geldfluss bestehen (lasten, frei_industrie: sie begrenzen, was für neue Kraftwerke frei ist). Energiemangel wirkt weiter über wirkungen_fuer."""
    return 1.0


_FOERD = {"t": 0.0, "d": {}}


def baubar(con, schl, typ):
    """(ja/nein, Grund): Wind, Solar, Wasser und Biomasse lassen sich überall bauen; die übrigen brauchen das passende Bodenerzvorkommen im Gebiet."""
    if typ not in ANFORDERUNG:
        return True, ""
    import handel
    if time.time() - _FOERD["t"] > 60:
        _FOERD["d"], _FOERD["t"] = handel.foerderung(con), time.time()
    res, name = ANFORDERUNG[typ]
    if _FOERD["d"].get(schl, {}).get(res, 0) > 0:
        return True, ""
    return False, f"kein {name}vorkommen"


def ausbauen(con, schl, typ, anzahl, k, aus_kasse=0, fehlbetrag=False):
    """Baut `anzahl` Kraftwerke sofort und bezahlt den ganzen Preis auf einmal aus der Staats- bzw. Reichskasse (an die Volkswirtschaft). Voraussetzung: Der Preis liegt
    im frei verfügbaren Betrag des Industrie-Etats und die Kasse ist gedeckt."""
    import handel
    if typ not in TYP:
        raise geld.Fehler("Bitte ein Kraftwerk wählen.")
    if not 1 <= anzahl <= 100:
        raise geld.Fehler("Bitte eine Anzahl zwischen 1 und 100 angeben.")
    ok, grund = baubar(con, schl, typ)
    if not ok:
        raise geld.Fehler(f'{TYP[typ][1]} lässt sich hier nicht bauen: {grund} im Gebiet.')
    preis = baukosten(con, typ, anzahl)
    gwh = anzahl * TYP[typ][2]
    sichern(con, schl)
    frei = industrie_frei(con, schl)
    kc = handel.kasse(con, schl)
    # Teil, den die Staats-/Reichskasse über den Industrie-Etat hinaus direkt trägt: gewählter Betrag und/oder der Fehlbetrag zum freien Etat
    aus_kasse = max(0, min(int(aus_kasse or 0), preis))
    if fehlbetrag:
        aus_kasse = max(aus_kasse, preis - frei)
    if preis - aus_kasse > frei:
        raise geld.Fehler(f'Der Industrie-Etat reicht nicht: {anzahl} × {TYP[typ][1]} kosten {geld.mark(preis)}, frei verfügbar sind {geld.mark(frei)}. '
                          f'Lass einen Teil von der {kc["name"]} tragen (mindestens {geld.mark(preis - frei)}).')
    if kc["saldo"] < preis:
        raise geld.Fehler(f'Die {kc["name"]} ist nicht gedeckt: {anzahl} × {TYP[typ][1]} kosten {geld.mark(preis)}.')
    geld.buchen(con, kc["id"], geld.sonder(con, "volkswirtschaft")["id"], preis, "energie", f"Bau {anzahl} × {TYP[typ][1]}", k, bezug=f"ENERGIE-{schl}")
    con.execute("INSERT INTO en_kraftwerke (schl, typ, gwh, ab, bezahlt, aus_kasse, von, zeit) VALUES (?,?,?,?,?,?,?,?)", (schl, typ, gwh, "", preis, aus_kasse, k["name"], int(time.time())))
    geld.protokoll(con, k, "Energie: Ausbau", f"{_name(con, schl)}: {anzahl} × {TYP[typ][1]} ({gwh_text(gwh * leistung(con))}/Monat) für {geld.mark(preis)} (zahlt {kc['name']}" + (f", davon {geld.mark(aus_kasse)} direkt aus der Kasse über den Industrie-Etat hinaus" if aus_kasse else "") + ")")
    _IND.clear()
    leeren()
    return preis, kc["name"], aus_kasse


# ---------------------------------------------------------------- Energiemarkt

def markt_fluesse(con, schl, periode):
    """(Zukauf, Verkauf) in GWh im Monat."""
    r = con.execute("SELECT COALESCE(SUM(CASE WHEN kaeufer=? THEN menge END),0) z, COALESCE(SUM(CASE WHEN verkaeufer=? THEN menge END),0) v "
                    "FROM en_geschaefte WHERE periode=?", (schl, schl, periode)).fetchone()
    return float(r["z"]), float(r["v"])


def reservierte_menge(con, schl, periode):
    r = con.execute("SELECT COALESCE(SUM(rest),0) m FROM en_angebote WHERE schl=? AND periode=? AND status='offen'", (schl, periode)).fetchone()
    return float(r["m"])


def kauf_erlaubt(b):
    return round(b["v_ges"] * 100) < float(b["einstellung"]["kauf_unter"])


def angebote(con, periode=None):
    import etatplan
    return con.execute("SELECT * FROM en_angebote WHERE periode=? AND status='offen' AND rest>0.0001 ORDER BY preis, id", (periode or etatplan.monat_heute(),)).fetchall()


def anbieten(con, schl, menge, preis, k):
    """Bietet Überschuss (GWh) zu `preis` Heller je GWh an; die Menge ist bis zum Verkauf oder Rückzug reserviert."""
    import etatplan
    if menge <= 0 or preis <= 0:
        raise geld.Fehler("Bitte Menge und Preis angeben.")
    if preis > 10 ** 14:
        raise geld.Fehler("Der Preis ist zu hoch.")
    b = bilanz(con, schl, frisch=True)
    if menge > b["markt_frei"] + 1e-9:
        raise geld.Fehler(f'Nur {gwh_text(b["markt_frei"])} Überschuss sind frei verkäuflich.')
    con.execute("INSERT INTO en_angebote (periode, schl, menge, rest, preis, autor, zeit) VALUES (?,?,?,?,?,?,?)", (etatplan.monat_heute(), schl, menge, menge, int(preis), k["name"], int(time.time())))
    geld.protokoll(con, k, "Energie: Angebot", f"{_name(con, schl)} bietet {gwh_text(menge)} zu {geld.mark(int(preis))} je GWh an")
    leeren()


def zurueckziehen(con, angebot, schl, k):
    a = con.execute("SELECT * FROM en_angebote WHERE id=?", (angebot,)).fetchone()
    if not a or a["schl"] != schl or a["status"] != "offen":
        raise geld.Fehler("Dieses Angebot gibt es nicht (mehr).")
    con.execute("UPDATE en_angebote SET status='zurueck' WHERE id=?", (angebot,))
    leeren()


def kaufen(con, angebot, schl, prozent, k):
    """Kauft `prozent` % der Menge eines Angebots für den laufenden Monat; das Angebot bleibt offen, bis nichts mehr übrig ist (auch mehrere Käufer).
    Gibt (Summe, Verkäufer-Name, GWh) zurück."""
    import etatplan
    import handel
    a = con.execute("SELECT * FROM en_angebote WHERE id=?", (angebot,)).fetchone()
    if not a or a["status"] != "offen" or a["periode"] != etatplan.monat_heute() or a["rest"] <= 1e-6:
        raise geld.Fehler("Dieses Angebot gibt es nicht mehr.")
    if a["schl"] == schl:
        raise geld.Fehler("Eigene Angebote lassen sich nicht kaufen.")
    rest_pz = a["rest"] / a["menge"] * 100
    if prozent <= 0 or prozent > rest_pz + 1e-6:
        raise geld.Fehler(f'Bitte einen Anteil bis {_de(rest_pz, 1)} % angeben (so viel vom Angebot ist noch frei).')
    b = bilanz(con, schl, frisch=True)
    if not kauf_erlaubt(b):
        raise geld.Fehler(f'Zukaufen dürfen nur Haushalte mit einer Versorgung unter {_de(float(b["einstellung"]["kauf_unter"]), 0)} %.')
    menge = a["rest"] if prozent >= rest_pz - 1e-6 else a["menge"] * prozent / 100
    fehl = max(0.0, b["bedarf"] - b["angebot"])
    if menge > fehl + 1e-9:
        raise geld.Fehler(f'Ihr Fehlbetrag ({gwh_text(fehl)}) entspricht höchstens {_de(fehl / a["menge"] * 100, 1)} % dieses Angebots.')
    summe = int(round(menge * a["preis"]))
    von, an = handel.kasse(con, schl), handel.kasse(con, a["schl"])
    if summe > 0:   # Die Staatskasse darf dafür überzogen werden
        geld.buchen(con, von["id"], an["id"], summe, "energiehandel", f"Energie: {gwh_text(menge)} zu {geld.mark(a['preis'])} je GWh", k, bezug=f"ENERGIE-MARKT-{angebot}", minus=True)
    rest = max(0.0, a["rest"] - menge)
    con.execute("UPDATE en_angebote SET rest=?, status=? WHERE id=?", (rest, "offen" if rest > 1e-6 else "verkauft", angebot))
    con.execute("INSERT INTO en_geschaefte (periode, angebot, verkaeufer, kaeufer, menge, preis, summe, autor, zeit) VALUES (?,?,?,?,?,?,?,?,?)",
                (a["periode"], angebot, a["schl"], schl, menge, a["preis"], summe, k["name"], int(time.time())))
    geld.protokoll(con, k, "Energie: Kauf", f"{_name(con, schl)} kauft von {_name(con, a['schl'])}: {_de(prozent, 1)} % ({gwh_text(menge)}) für {geld.mark(summe)}")
    leeren()
    return summe, _name(con, a["schl"]), menge


# ---------------------------------------------------------------- Seite

CSS = """<style>
.kennzahlen b small{font-size:13px;font-weight:500;color:var(--grau,#666)}
.ee-bar{display:flex;height:22px;border-radius:7px;overflow:hidden;background:var(--hell,#eee);margin:8px 0}
.ee-bar i{display:block;height:100%}
.ee-leg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;margin:4px 0 12px}.ee-leg span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--c);margin-right:6px}
.ee-lage{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--linie);border-radius:12px;padding:12px 16px;margin:12px 0;background:#fff}
.ee-lage .icon{width:20px;height:20px;flex:none;margin-top:2px}.ee-lage.moderat{border-color:#eda100}.ee-lage.mangel{border-color:#c0392b}.ee-lage.not{border-color:#c0392b;box-shadow:0 0 0 2px #c0392b;background:#fdf1f0}
.ee-diagramm{width:100%;height:auto;max-height:260px}.ee-diagramm text{font-size:11px;fill:var(--grau,#666)}
.ee-form{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end;margin:10px 0}.ee-form div{display:flex;flex-direction:column;gap:3px}
.ee-tab td:nth-child(n+2){text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.ee-rechnung{border-collapse:collapse;margin:10px 0;min-width:min(100%,460px)}.ee-rechnung td{padding:7px 4px;border-bottom:1px solid var(--linie,#ddd);vertical-align:top}
.ee-rechnung td:last-child{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;padding-left:24px}.ee-rechnung small{display:block;font-size:12px;color:var(--grau,#666)}
.ee-rechnung tr.summe td{font-weight:700;border-top:2px solid currentColor;border-bottom:0}
</style>"""


def _ziele(con):
    import handel
    h = handel.halter(con)
    return [("reich", "Reichsunmittelbare Territorien")] + sorted([(s, n) for s, n in h.items() if s != "reich"], key=lambda x: x[1])


def _balken(teile):
    """Gestapelter Balken: [(Name, Wert, Farbe)]."""
    summe = sum(w for _, w, _ in teile) or 1
    bar = "".join(f'<i style="width:{w / summe * 100:.2f}%;background:{c}" title="{esc(n)}: {_de(w / summe * 100, 1)} %"></i>' for n, w, c in teile if w > 0)
    leg = "".join(f'<span style="--c:{c}">{esc(n)} {_de(w / summe * 100, 1)} %</span>' for n, w, c in teile if w > 0)
    return f'<div class="ee-bar" role="img">{bar}</div><div class="ee-leg">{leg}</div>'


def _verlauf_svg(zeilen):
    """Liniendiagramm Angebot und Bedarf (GWh) der gebuchten Monate: zeilen = [(Monat, angebot, bedarf)] aufsteigend."""
    if len(zeilen) < 2:
        return ""
    w, h, l, r, t, u = 640, 220, 56, 14, 14, 30
    hoch = max(max(a, b) for _, a, b in zeilen) * 1.08 or 1
    x = lambda i: l + (w - l - r) * i / (len(zeilen) - 1)
    y = lambda v: t + (h - t - u) * (1 - v / hoch)
    pfad = lambda idx, farbe, dash="": (f'<polyline fill="none" stroke="{farbe}" stroke-width="2.4" {dash} points="' + " ".join(f"{x(i):.1f},{y(z[idx]):.1f}" for i, z in enumerate(zeilen)) + '"/>')
    achse = "".join(f'<line x1="{l}" x2="{w - r}" y1="{y(hoch * f):.1f}" y2="{y(hoch * f):.1f}" stroke="#ddd"/><text x="{l - 6}" y="{y(hoch * f) + 4:.1f}" text-anchor="end">{gwh_text(hoch * f)}</text>' for f in (0, .5, 1))
    ticks = "".join(f'<text x="{x(i):.1f}" y="{h - 8}" text-anchor="middle">{esc(z[0][2:])}</text>' for i, z in enumerate(zeilen) if i % max(1, len(zeilen) // 6) == 0)
    return (f'<svg class="ee-diagramm" viewBox="0 0 {w} {h}" role="img" aria-label="Energieangebot und Bedarf im Verlauf">{achse}{ticks}'
            f'{pfad(1, "#1baf7a")}{pfad(2, "#e34948", "stroke-dasharray=\"6 4\"")}</svg>'
            f'<div class="ee-leg"><span style="--c:#1baf7a">Angebot</span><span style="--c:#e34948">Bedarf</span></div>')


class Roh(str):
    """Bereits maskierter HTML-Text (kz setzt ihn unverändert ein)."""


def _auf(titel, inhalt, symbol="clock"):
    return f'<details class="sa-auf"><summary>{amt.ic(symbol)}{esc(titel)}</summary>{inhalt}</details>'


def vergleich_html(con, ziel="", ohne_reich=False, nur=None, links=True, offen=False):
    """Vergleich aller Haushalte: eingeklappt, mit offen=True nur die Tabelle (öffentliche Seite Statistiken)."""
    reihen = []
    for s, n in _ziele(con):
        if (ohne_reich and s == "reich") or (nur is not None and s not in nur):
            continue
        c = bilanz(con, s)
        reihen.append((c["v_ges"], s, n, c))
    reihen.sort(key=lambda r: (r[0], r[2]))
    vgl = [(__import__("wappen").klein(s, n) + (f'<a href="{PFAD}?ziel={esc(s)}">{esc(n)}</a>' if links else esc(n)), gwh_text(c["bedarf"]), gwh_text(c["angebot"]),
            f'{_de(v * 100, 0)} %{ueberschuss_pz(c)}', f'{_de(c["erneuerbar"], 0)} %') for v, s, n, c in reihen]
    tab = amt.tabelle(["Haushalt", "Bedarf", "Erzeugung", "Versorgung", "Erneuerbare"], vgl, klasse="ee-tab")
    return tab if offen else _auf("Vergleich aller Haushalte", tab, "landmark")


def verlauf_stat_html(con, schl, b_jetzt=None):
    """Verlauf der Energie: je gebuchtem Monat (und der laufende) Erzeugung, Zukauf, Verkauf, Bedarf und Versorgung – Säulen (Erzeugung + Zukauf), Linien (Bedarf, Verkauf) und Tabelle."""
    import etatplan
    heute = etatplan.monat_heute()
    zeilen, bekannt = [], set()
    for r in reversed(con.execute("SELECT * FROM en_monat WHERE schl=? ORDER BY periode DESC LIMIT 12", (schl,)).fetchall()):
        try:
            erz = sum(float(v) for v in json.loads(r["mix"] or "{}").values())
        except Exception:
            erz = 0.0
        zk, vk = markt_fluesse(con, schl, r["periode"])
        zeilen.append({"p": r["periode"], "erz": erz, "zk": zk, "vk": vk, "bed": float(r["bev"] + r["ind"] + r["mil"] + r["ver"]), "v": float(r["v_ges"]), "laufend": False})
        bekannt.add(r["periode"])
    if b_jetzt is not None and heute not in bekannt:
        zeilen.append({"p": heute, "erz": sum(float(v) for v in b_jetzt["mix"].values()), "zk": b_jetzt["zukauf"], "vk": b_jetzt["verkauf"],
                       "bed": float(b_jetzt["bedarf"]), "v": float(b_jetzt["v_ges"]), "laufend": True})
    if not zeilen:
        return '<p class="az">Noch kein Verlauf: Sobald Monate gebucht sind, erscheinen hier Erzeugung, Zukauf und Verkauf.</p>'
    w, h, l, r_, t, u = 640, 240, 84, 14, 14, 34
    hoch = max(max(z["erz"] + z["zk"], z["bed"], z["vk"]) for z in zeilen) * 1.1 or 1
    n = len(zeilen)
    bw = min(46.0, (w - l - r_) / n * 0.62)
    cx = lambda i: l + (w - l - r_) * (i + 0.5) / n
    y = lambda v: t + (h - t - u) * (1 - v / hoch)
    achse = "".join(f'<line x1="{l}" x2="{w - r_}" y1="{y(hoch * q):.1f}" y2="{y(hoch * q):.1f}" stroke="#ddd"/><text x="{l - 6}" y="{y(hoch * q) + 4:.1f}" text-anchor="end">{gwh_text(hoch * q)}</text>' for q in (0, .25, .5, .75, 1))
    saeulen = ""
    for i, z in enumerate(zeilen):
        tip = (f'{z["p"]}{" (laufend)" if z["laufend"] else ""}: Erzeugung {gwh_text(z["erz"])}, zugekauft {gwh_text(z["zk"])}, verkauft {gwh_text(z["vk"])}, Bedarf {gwh_text(z["bed"])}, '
               f'Versorgung {_de(z["v"] * 100, 0)} %')
        saeulen += (f'<g><title>{esc(tip)}</title><rect x="{cx(i) - bw / 2:.1f}" y="{y(z["erz"]):.1f}" width="{bw:.1f}" height="{y(0) - y(z["erz"]):.1f}" fill="#1baf7a"{" opacity=\".6\"" if z["laufend"] else ""}/>'
                    f'<rect x="{cx(i) - bw / 2:.1f}" y="{y(z["erz"] + z["zk"]):.1f}" width="{bw:.1f}" height="{y(z["erz"]) - y(z["erz"] + z["zk"]):.1f}" fill="#2a78d6"{" opacity=\".6\"" if z["laufend"] else ""}/></g>')
    linie = lambda key, farbe, dash="": (f'<polyline fill="none" stroke="{farbe}" stroke-width="2.4" {dash} points="' + " ".join(f"{cx(i):.1f},{y(z[key]):.1f}" for i, z in enumerate(zeilen)) + '"/>'
                                         + "".join(f'<circle cx="{cx(i):.1f}" cy="{y(z[key]):.1f}" r="3" fill="{farbe}"/>' for i, z in enumerate(zeilen)))
    ticks = "".join(f'<text x="{cx(i):.1f}" y="{h - 12}" text-anchor="middle">{esc(z["p"][2:])}{"*" if z["laufend"] else ""}</text>' for i, z in enumerate(zeilen))
    svg = (f'<svg class="ee-diagramm" viewBox="0 0 {w} {h}" role="img" aria-label="Energie im Verlauf: Erzeugung, Zukauf, Verkauf und Bedarf">{achse}{saeulen}'
           f'{linie("bed", "#e34948", "stroke-dasharray=\"6 4\"")}{linie("vk", "#eda100")}{ticks}</svg>'
           '<div class="ee-leg"><span style="--c:#1baf7a">Eigene Erzeugung</span><span style="--c:#2a78d6">Zugekauft</span><span style="--c:#eda100">Verkauft</span><span style="--c:#e34948">Bedarf</span></div>'
           '<p class="zf-meta">* laufender Monat (noch nicht gebucht). Der Zukauf gilt nur im Monat, in dem er gekauft wurde.</p>')
    tab = amt.tabelle(["Monat", "Erzeugung", "Zugekauft", "Verkauft", "Bedarf", "Versorgung"],
                      [(esc(sa._monatsname(z["p"])) + (" (laufend)" if z["laufend"] else ""), gwh_text(z["erz"]), gwh_text(z["zk"]) if z["zk"] else "–", gwh_text(z["vk"]) if z["vk"] else "–",
                        gwh_text(z["bed"]), f'{_de(z["v"] * 100, 0)} %') for z in reversed(zeilen)], klasse="ee-tab")
    return f'<h2>{amt.ic("clock")} Verlauf</h2><p class="az">Wie viel erzeugt, zugekauft und verkauft wurde und wie hoch der Bedarf war.</p>' + svg + tab


def produktion_html(mix, name="", verlauf=""):
    """Statistik „Energieproduktion“: 3D-Tortendiagramm (SVG) mit dem Anteil der Energieträger an der Erzeugung, dazu Legende mit GWh und Anteil. mix = {Typ: GWh}."""
    teile = [(TRAEGER.get(t, TYP[t][1]), float(mix.get(t, 0)), FARBEN[i], t) for i, (t, *_r) in enumerate(TYPEN) if float(mix.get(t, 0)) > 0]
    gesamt = sum(w for _, w, _, _ in teile)
    if gesamt <= 0:
        return '<p class="az">Noch keine Erzeugung: Es sind keine Kraftwerke in Betrieb.</p>' + verlauf
    cx, cy, rx, ry, tiefe = 150.0, 108.0, 128.0, 66.0, 26.0
    pt = lambda w, dy=0.0: (cx + rx * math.cos(w), cy + ry * math.sin(w) + dy)
    f = lambda p: f"{p[0]:.2f},{p[1]:.2f}"

    def dunkler(c, q=0.72):
        r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
        return "#%02x%02x%02x" % (int(r * q), int(g * q), int(b * q))
    seiten, oben, w0 = [], [], -math.pi / 2
    for n, w, c, t in teile:
        w1 = w0 + 2 * math.pi * w / gesamt
        titel = f"{n}: {_de(w, 0)} GWh ({_de(w / gesamt * 100, 1)} %)"
        # Seitenwand nur im vorderen Halbkreis (0…π, unten im Bild)
        s0, s1 = max(w0, 0.0), min(w1, math.pi)
        if s1 > s0 + 1e-6:
            gross = 1 if s1 - s0 > math.pi else 0
            seiten.append(f'<path d="M{f(pt(s0))} A{rx},{ry} 0 {gross} 1 {f(pt(s1))} L{f(pt(s1, tiefe))} A{rx},{ry} 0 {gross} 0 {f(pt(s0, tiefe))} Z" fill="{dunkler(c)}" stroke="#0002"><title>{esc(titel)}</title></path>')
        # Wand, wenn der Abschnitt über den Nullpunkt hinaus bis in den hinteren Halbkreis reicht (-π…0 → 2π…3π)
        if w1 > 2 * math.pi + 1e-6:
            e0, e1 = max(w0, 2 * math.pi), min(w1, 3 * math.pi)
            gross = 1 if e1 - e0 > math.pi else 0
            seiten.append(f'<path d="M{f(pt(e0))} A{rx},{ry} 0 {gross} 1 {f(pt(e1))} L{f(pt(e1, tiefe))} A{rx},{ry} 0 {gross} 0 {f(pt(e0, tiefe))} Z" fill="{dunkler(c)}" stroke="#0002"><title>{esc(titel)}</title></path>')
        gross = 1 if w1 - w0 > math.pi else 0
        if len(teile) == 1:
            oben.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{c}" stroke="#fff" stroke-width="1.5"><title>{esc(titel)}</title></ellipse>')
        else:
            oben.append(f'<path d="M{cx},{cy} L{f(pt(w0))} A{rx},{ry} 0 {gross} 1 {f(pt(w1))} Z" fill="{c}" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"><title>{esc(titel)}</title></path>')
        w0 = w1
    if len(teile) == 1:
        seiten.append(f'<path d="M{cx - rx},{cy} L{cx - rx},{cy + tiefe} A{rx},{ry} 0 0 0 {cx + rx},{cy + tiefe} L{cx + rx},{cy} A{rx},{ry} 0 0 1 {cx - rx},{cy} Z" fill="{dunkler(teile[0][2])}"/>')
    svg = (f'<svg class="ee-pie3d" viewBox="0 0 300 {cy + ry + tiefe + 22:.0f}" role="img" aria-label="Energieproduktion {esc(name)}: Anteil der Energieträger">'
           f'<ellipse cx="{cx}" cy="{cy + ry + tiefe + 6}" rx="{rx * 0.92}" ry="9" fill="#0001"/>'
           + "".join(seiten) + "".join(oben) + "</svg>")
    zeilen = "".join(
        f'<tr><td><span class="ep-farbe" style="background:{c}"></span>{esc(n)}</td><td class="num">{_de(w, 0)} GWh</td><td class="num">{_de(w / gesamt * 100, 1)} %</td></tr>'
        for n, w, c, t in sorted(teile, key=lambda x: -x[1]))
    saubere = sum(w for n, w, c, t in teile if t not in FOSSIL and t != "kern")
    return (CSS + '<style>.ee-pie3d{width:100%;max-width:420px;height:auto;display:block;margin:6px auto;filter:drop-shadow(0 4px 6px #0002)}.ee-stat{display:grid;grid-template-columns:minmax(260px,420px) 1fr;gap:24px;align-items:center}'
            '@media(max-width:800px){.ee-stat{grid-template-columns:1fr}}</style>'
            f'<h2>{amt.ic("zap")} Energieproduktion</h2><p class="az">Welcher Energieträger wie viel der monatlichen Erzeugung liefert (inklusive der Leistungserhöhung aller Kraftwerke).</p>'
            f'<div class="ee-stat">{svg}<div><table class="ep-tab"><thead><tr><th>Energieträger</th><th class="num">Erzeugung</th><th class="num">Anteil</th></tr></thead><tbody>{zeilen}'
            f'<tr class="ep-fest"><td><b>Gesamt</b></td><td class="num"><b>{_de(gesamt, 0)} GWh</b></td><td class="num"><b>100 %</b></td></tr></tbody></table>'
            f'<p class="zf-meta">Erneuerbar (Wasser, Wind, Sonne, Biomasse): {_de(saubere / gesamt * 100, 1)} % · Fossil und Kernkraft: {_de(100 - saubere / gesamt * 100, 1)} %</p></div></div>' + verlauf)



MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def _speicher_html(con, ziel, b):
    """Block „Überschuss (Batterie)“ als einfache Rechnung: übernommen + Überschuss − Entnahme = Stand am Monatsende."""
    sp, periode = b["speicher"], b["periode"]
    j, m = int(periode[:4]), int(periode[5:7])
    monat, vor, nach = MONATE[m - 1], MONATE[(m - 2) % 12], MONATE[m % 12]
    hat_vormonat = con.execute("SELECT 1 FROM en_speicher WHERE schl=? AND periode<? LIMIT 1", (ziel, periode)).fetchone() is not None
    z = [(f"Aus dem {vor} übernommen", _gwh(sp["anfang"]), "" if hat_vormonat else "noch kein Vormonat abgerechnet")]
    if sp["entladung"] > 0.0005:
        z.append((f"− Entnommen, um das Defizit im {monat} zu decken", "− " + _gwh(sp["entladung"]), ""))
    z.append((f"+ Nicht verbrauchter Strom im {monat}", "+ " + _gwh(sp["ladung"]), "nach Verbrauch und bisherigen Verkäufen"))
    zeilen = "".join(f'<tr><td>{esc(t)}{f"<small>{esc(h)}</small>" if h else ""}</td><td>{esc(w)}</td></tr>' for t, w, h in z)
    zeilen += f'<tr class="summe"><td>= Gespeichert am Monatsende<small>voraussichtlich</small></td><td>{esc(_gwh(sp["ende"]))}</td></tr>'
    hinweise = []
    if not hat_vormonat:
        hinweise.append(f"Der {monat} {j} ist der erste abgerechnete Monat mit Speicher. Deshalb wurde noch nichts übernommen.")
    if b["frei"] < -0.0005:
        hinweise.append(f"Der Speicher reicht nicht: {_gwh(-b['frei'])} bleiben in diesem Monat ungedeckt.")
    hinweise.append(f"Der gespeicherte Stand geht in den {nach} über. Wenn du im {monat} noch Strom verkaufst oder für Veredelung brauchst, sinkt er.")
    return ('<h2>Überschuss (Batterie)</h2>'
            '<p class="az">Strom, den du nicht verbrauchst und nicht verkaufst, wird gespeichert und in den nächsten Monat mitgenommen – ohne Obergrenze und ohne Verlust. '
            'Fehlt Strom, wird zuerst der Speicher genutzt.</p>'
            f'<table class="ee-rechnung">{zeilen}</table>'
            + "".join(f'<p class="az">{esc(h)}</p>' for h in hinweise))

def _seitenhtml(request, k, con, ziel, eingebettet=False):
    import etatplan
    import entwicklung
    b = bilanz(con, ziel, frisch=True)
    name = dict(_ziele(con))[ziel]
    stufe_, text = lage(b)
    darf = etatplan.darf_aendern(con, k, ziel, "energie")
    kz = lambda xs: f'<div class="kennzahlen">{"".join(f"<div><b>{v if isinstance(v, Roh) else esc(v)}</b>{esc(t)}</div>" for t, v in xs)}</div>'
    kennz = [("Versorgung", Roh(f'{_de(b["v_ges"] * 100, 0)} %{ueberschuss_pz(b)}')), ("Erzeugung", gwh_text(b["erzeugung"])), ("Bedarf", gwh_text(b["bedarf"])),
             ("Überschuss" if b["frei"] >= -1e-9 else "Fehlbetrag", Roh(esc(gwh_text(b["speicher"]["ende"] if b["frei"] >= -1e-9 else -b["frei"])) + verkauf_klein(b))), ("Erneuerbare", f'{_de(b["erneuerbar"], 0)} %')]
    if b["boni"]["treibstoff"]["anteil"] > 0:
        kennz.append(("Treibstoff-Bonus", f'+{_de(b["boni"]["treibstoff"]["anteil"] * BONUS_MAX["treibstoff"], 0)} %'))
    if b["zukauf"] > 0:
        kennz.append(("Zugekauft", gwh_text(b["zukauf"])))
    kopf = kz(kennz)
    symbol = "check" if stufe_ == "gut" else "triangle-alert"
    folgen = []
    ef, shift = wirkungen_fuer(con, ziel, b["periode"])
    for e in ef:
        folgen.append(f'<li><b>{esc(e["titel"])}</b> ({_de(e["wert"], 1)} {"Punkte" if e["hebel"] == "zuf_pt" else "%"})</li>')
    for i, t in (("wasser", "Infrastruktur"), ("industrie", "Industrie")):
        if shift.get(i, 0) < -0.05:
            folgen.append(f'<li><b>{t}</b> ({_de(shift[i], 0)} Punkte Zielwert)</li>')
    lage_html = f'<div class="ee-lage {stufe_}">{amt.ic(symbol)}<div><b>{esc(text)}</b>' + (f'<ul>{"".join(folgen)}</ul>' if folgen else "") + '</div></div>'
    # Bedarf
    verbr = [("Bevölkerung", b["hh"], b["v_hh"], "#2a78d6"), ("Militär", b["mil"], b["v_mil"], "#6250d6"), ("Industrie", b["ind"], b["v_ind"], "#eb6834"), ("Veredelung", b["ver"], b["v_ind"], "#eda100")]
    zeilen = [(esc(n), gwh_text(w), f'{_de(v * 100, 0)} %') for n, w, v, _ in verbr if w > 0]
    speicher_html = _speicher_html(con, ziel, b)
    bedarf_html = _balken([(n, w, c) for n, w, _, c in verbr]) + amt.tabelle(["Verbraucher", "Bedarf", "Versorgt"], zeilen, klasse="ee-tab")
    # Erzeugung
    mix_teile = [(TYP[t][1], b["mix"].get(t, 0), FARBEN[i]) for i, (t, *_r) in enumerate(TYPEN)]
    kw = [(esc(TYP[t][1]), gwh_text(g), f'{_de(g / b["angebot"] * 100, 0)} %') for t, g in sorted(b["mix"].items(), key=lambda x: -x[1]) if g > 0 and b["angebot"]]
    ausbau = ""
    if darf:
        opt = "".join(f'<option value="{t}"{"" if baubar(con, ziel, t)[0] else " disabled"}>{esc(n)} – {gwh_text(g)}/Monat, {_de(p * float(b["einstellung"]["bau_faktor"]) / 100 / 1000, 1)} Mrd. Kr'
                      f'{"" if baubar(con, ziel, t)[0] else " (nicht verfügbar: " + baubar(con, ziel, t)[1] + ")"}</option>' for t, n, g, p, _ in TYPEN)
        ausbau = (f'<h3>Kraftwerke bauen</h3><form class="ee-form" method="post" action="{PFAD}ausbau">{amt.csrf_feld(request)}<input type="hidden" name="ziel" value="{esc(ziel)}">'
                  f'<div><label for="ea-t">Kraftwerk</label><select id="ea-t" name="typ">{opt}</select></div>'
                  '<div><label for="ea-n">Anzahl</label><input id="ea-n" name="anzahl" type="number" min="1" max="100" value="1" required></div>'
                  f'<div><label for="ea-k">Direkt aus der Kasse (Kr, optional)</label><input id="ea-k" name="aus_kasse" type="text" inputmode="decimal" placeholder="0,00"></div>'
                  f'<div class="sa-haken"><input id="ea-f" name="fehlbetrag" type="checkbox" value="1"><label for="ea-f" style="margin:0">Fehlbetrag zum Industrie-Etat aus der Kasse decken</label></div>'
                  f'<button class="btn" type="submit">{amt.ic("zap")}Bauen</button></form>')
    etat, ls = industrie_betrag(con, ziel), lasten(con, ziel)
    frei_ind = max(0, etat - ls["summe"])
    etat_html = (f'<p class="sa-hinweis">Industrie-Etat {geld.mark_kurz(etat)} im Monat: Instandhaltung {geld.mark_kurz(ls["instand"])}, in diesem Monat gebaut {geld.mark_kurz(ls["bau"])}, '
                 f'<b>frei verfügbar {geld.mark(frei_ind)}</b>.</p>')
    n_ang = len(angebote(con))
    markt_link = f'<p><a href="{PFAD}markt/?ziel={esc(ziel)}">{amt.ic("arrow-right-left")}Energiemarkt ({n_ang} Angebot{"e" if n_ang != 1 else ""})</a></p>'
    mix_html = _balken(mix_teile) + amt.tabelle(["Kraftwerk", "Erzeugung", "Anteil"], kw, "Keine Kraftwerke.", klasse="ee-tab") + etat_html + ausbau + markt_link
    # Veredelungs-Boni des Monats
    wirkung = {"treibstoff": ("Energieerzeugung", "+"), "aluminium": ("Effizienz der Industrie", "+"), "stahl": ("Preise für Militärgerät", "−")}
    bz = [(esc(n), f'{_de(b["boni"][w]["lager"], 0)} t', f'{_de(b["boni"][w]["richt"], 0)} t', f'{wirkung[w][1]}{_de(b["boni"][w]["anteil"] * BONUS_MAX[w], 0)} % {wirkung[w][0]}')
          for w, n in BONUSWAREN]
    boni_html = ("<h2>Veredelung</h2>" + amt.tabelle(["Erzeugnis", "Im Lager", "Richtmenge", "Bonus diesen Monat"], bz, klasse="ee-tab")
                 + f'<p><a href="{sa.PFAD}handel/veredelung/?ziel={esc(ziel)}">{amt.ic("arrow-right-left")}Veredeln und handeln</a></p>')
    # Veredelung des Monats (nur wenn etwas veredelt wurde)
    nutz = con.execute("SELECT * FROM en_nutzung WHERE schl=? AND periode=? ORDER BY id DESC LIMIT 30", (ziel, b["periode"])).fetchall()
    nutz_html = ""
    if nutz:
        nutz_html = "<h2>Veredelung in diesem Monat</h2>" + amt.tabelle(["Vorgang", "Energie", "Von"], [(esc(r["text"] or r["art"]), gwh_text(r["gwh"]), esc(r["autor"])) for r in nutz], klasse="ee-tab")
    # Verlauf (eingeklappt)
    vl = con.execute("SELECT * FROM en_monat WHERE schl=? ORDER BY periode DESC LIMIT 24", (ziel,)).fetchall()
    diag = _verlauf_svg([(r["periode"], r["angebot"], r["bev"] + r["ind"] + r["mil"] + r["ver"]) for r in reversed(vl)])
    vz = [(esc(sa._monatsname(r["periode"])), gwh_text(r["angebot"]), gwh_text(r["bev"] + r["ind"] + r["mil"] + r["ver"]), f'{_de(r["v_ges"] * 100, 0)} %') for r in vl]
    verlauf_html = _auf(f"Verlauf ({len(vl)} Monate)", diag + amt.tabelle(["Monat", "Erzeugung", "Bedarf", "Versorgung"], vz, "Noch kein gebuchter Monat.", klasse="ee-tab"))
    s_ = b["einstellung"]
    info = _auf("So funktioniert es",
                '<p class="sa-hinweis">Die Bevölkerung verbraucht pauschal Energie, Industrie und Veredelung brauchen sie, das Militär nur wenig. Bei Knappheit wird zuerst die Bevölkerung versorgt, '
                'dann das Militär, zuletzt Industrie und Veredelung. Versorgung 100–85 %: gut, ohne Folgen. 84–60 %: moderat, leichte Mali. 59–15 %: Energiemangel, deutliche Mali. '
                '14–0 %: Energienot, stärkste Mali und Abwanderung. Mali treffen Zufriedenheit, Infrastruktur und Industrie. Fossile Kraftwerke belasten das Klima. '
                f'Veredelung: Stahl {_de(float(s_["ver_stahl"]), 1)}, Aluminium {_de(float(s_["ver_aluminium"]), 1)}, Treibstoff {_de(float(s_["ver_treibstoff"]), 1)} MWh je Tonne – '
                'sie läuft nur, solange noch Energie frei ist. Veredelte Erzeugnisse im Lager geben bis zum Monatsende Boni (Treibstoff: bis +100 % Energie, Aluminium: bis +100 % Effizienz der Industrie, Stahl: bis −10 % Rüstungspreise); '
                'die Richtmenge verbraucht der Monatswechsel, Überschuss lässt sich verkaufen, Zukauf zählt genauso. Der Bau wird sofort aus der Kasse bezahlt, soweit der frei verfügbare Industrie-Etat reicht; darüber hinaus lässt sich ein Betrag (oder der Fehlbetrag) direkt von der Staats- bzw. Reichskasse tragen, ohne den Industrie-Etat zu belasten; Instandhaltung und Bau verringern, was der Industrie selbst bleibt. Kohle-, Gas-, Öl- und Kernkraftwerke brauchen ein Vorkommen (Braunkohle, Erdgas, Erdöl, Uran) im Gebiet. Überschüsse lassen sich am Energiemarkt verkaufen; '
                'wer unter 60 % versorgt ist, darf dort zukaufen. Stilllegungen und Sätze legt die RP-Leitung fest.</p>', "info" if "info" in amt.ICONS else "clock")
    gewaehlt = "".join(f'<option value="{esc(s)}"{" selected" if s == ziel else ""}>{esc(n)}</option>' for s, n in sa.bereich_ziele(con, k, _ziele(con), ziel))
    if eingebettet:   # Abschnitt der Seite „Land“ (teilstaat.py): ohne Überschrift, Meldung und Haushaltsauswahl
        return entwicklung.CSS + CSS + sa.untertabs([("en-lage", "Übersicht", kopf + lage_html + speicher_html + "<h2>Bedarf</h2>" + bedarf_html + "<h2>Erzeugung</h2>" + mix_html + boni_html + nutz_html + verlauf_html + info),
                                                      ("en-stat", "Statistik", produktion_html(b["mix"], name, verlauf_stat_html(con, ziel, b)))])
    return (entwicklung.CSS + CSS + f'<h1>{amt.ic("zap")} Energie · {esc(name)}</h1>{amt.meldung(request)}'
            ''
            + sa.untertabs([("en-lage", "Übersicht", kopf + lage_html + speicher_html + "<h2>Bedarf</h2>" + bedarf_html + "<h2>Erzeugung</h2>" + mix_html + boni_html + nutz_html + verlauf_html + info),
                            ("en-stat", "Statistik", produktion_html(b["mix"], name, verlauf_stat_html(con, ziel, b)))]))


@sa.seite("ts")
async def markt(request, k):
    import etatplan
    con = request.app["db"]
    ziel = _ziel(request, k, con)
    nein = sa.ts_bereich(request, k, con, ziel, "energie")
    if nein is not None:
        return nein
    b = bilanz(con, ziel, frisch=True)
    darf = etatplan.darf_aendern(con, k, ziel, "energie")
    namen = dict(_ziele(con))
    erlaubt = kauf_erlaubt(b)
    fehl = max(0.0, b["bedarf"] - b["angebot"])
    kz = lambda xs: f'<div class="kennzahlen">{"".join(f"<div><b>{esc(v)}</b>{esc(t)}</div>" for t, v in xs)}</div>'
    kopf = kz([("Versorgung", f'{_de(b["v_ges"] * 100, 0)} %'), ("Zu verkaufen", gwh_text(b["markt_frei"])), ("Fehlbetrag", gwh_text(fehl))])
    zeilen = []
    for a in angebote(con):
        kauf = "–"
        if darf and erlaubt and a["schl"] != ziel and fehl > 0.0001:
            maxpz = min(a["rest"], fehl) / a["menge"] * 100
            kauf = (f'<form class="sa-inline" method="post" action="{PFAD}kaufen">{amt.csrf_feld(request)}<input type="hidden" name="ziel" value="{esc(ziel)}"><input type="hidden" name="angebot" value="{a["id"]}">'
                    f'<input name="prozent" inputmode="decimal" size="6" placeholder="% (max. {_de(maxpz, 1)})" aria-label="Anteil am Angebot in Prozent" required> <button class="btn zweit klein" type="submit">Kaufen</button></form>')
        elif a["schl"] == ziel and darf:
            kauf = (f'<form class="sa-inline" method="post" action="{PFAD}zurueck">{amt.csrf_feld(request)}<input type="hidden" name="ziel" value="{esc(ziel)}"><input type="hidden" name="angebot" value="{a["id"]}">'
                    '<button class="btn zweit klein" type="submit">Zurückziehen</button></form>')
        frei = a["rest"] / a["menge"] * 100
        zeilen.append((esc(namen.get(a["schl"], a["schl"])), gwh_text(a["menge"]), f'{_de(frei, 1)} % ({gwh_text(a["rest"])})', geld.mark(a["preis"]), kauf))
    tabelle = amt.tabelle(["Anbieter", "Angebot", "Noch frei", "Preis je GWh", "Anteil kaufen"], zeilen, "Zurzeit gibt es keine Angebote.")
    tabelle += '<p class="sa-hinweis">Erlöse gehen in die Rücklage der Staats- bzw. Reichskasse.</p>' if zeilen else ""
    anbieten_html = ""
    if darf and b["markt_frei"] > 0.0001:
        anbieten_html = (f'<h2>Überschuss anbieten</h2><form class="ee-form" method="post" action="{PFAD}anbieten">{amt.csrf_feld(request)}<input type="hidden" name="ziel" value="{esc(ziel)}">'
                         f'<div><label for="m-m">Menge (GWh, höchstens {_de(b["markt_frei"], 1)})</label><input id="m-m" name="menge" inputmode="decimal" required></div>'
                         '<div><label for="m-p">Preis je GWh (Kr)</label><input id="m-p" name="preis" inputmode="decimal" required></div>'
                         f'<button class="btn" type="submit">Anbieten</button></form>')
    hinweis = ""
    if darf and not erlaubt and fehl > 0:
        hinweis = f'<p class="sa-hinweis">Zukaufen dürfen nur Haushalte mit einer Versorgung unter {_de(float(b["einstellung"]["kauf_unter"]), 0)} %.</p>'
    ge = con.execute("SELECT * FROM en_geschaefte WHERE periode=? ORDER BY id DESC LIMIT 30", (b["periode"],)).fetchall()
    ge_html = _auf("Geschäfte in diesem Monat", amt.tabelle(["Zeit", "Verkäufer", "Käufer", "Menge", "Summe"], [(esc(amt._zeit(g["zeit"])), esc(namen.get(g["verkaeufer"], "")), esc(namen.get(g["kaeufer"], "")),
                                                                                                                    gwh_text(g["menge"]), geld.mark(g["summe"])) for g in ge], "Noch keine Geschäfte."))
    gewaehlt = "".join(f'<option value="{esc(s)}"{" selected" if s == ziel else ""}>{esc(n)}</option>' for s, n in sa.bereich_ziele(con, k, _ziele(con), ziel))
    inhalt = (CSS + f'<h1>{amt.ic("arrow-right-left")} Energiemarkt · {esc(namen[ziel])}</h1>{amt.meldung(request)}'
              ''
              + kopf + hinweis + "<h2>Angebote</h2>" + tabelle + anbieten_html + ge_html + f'<p><a href="{PFAD}?ziel={esc(ziel)}">Zurück zu Energie</a></p>')
    return sa.ant(request, k, "Energiemarkt", "sa-energie", inhalt)


def _ziel(request, k, con):
    z = request.query.get("ziel", "")
    gueltig = {s for s, _ in _ziele(con)}
    if z in gueltig:
        return z
    regiert = sa._regierte(con, k)
    return "ts-" + next(iter(regiert)) if regiert else "reich"


@sa.seite("ts")
async def seite(request, k):
    con = request.app["db"]
    ziel = _ziel(request, k, con)
    nein = sa.ts_bereich(request, k, con, ziel, "energie")
    if nein is not None:
        return nein
    sa.zur_land_seite(request, k, con, ziel, "energie")
    return sa.ant(request, k, "Energie", "sa-energie", _seitenhtml(request, k, con, ziel))


async def _post(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    return k, await sa.formular(request), request.app["db"]


def _zahl(s):
    try:
        return float(str(s).replace(".", "").replace(",", ".") if "," in str(s) else str(s))
    except ValueError:
        return 0.0


def _anzahl(s):
    try:
        return int(str(s).strip())
    except ValueError:
        return 0


def _recht(con, k, form):
    z = str(form.get("ziel", ""))
    import etatplan
    if z not in {s for s, _ in _ziele(con)} or not etatplan.darf_aendern(con, k, z, "energie"):
        raise web.HTTPForbidden(text="Für diesen Haushalt dürfen Sie keine Kraftwerke bauen.")
    return z


async def ausbau_post(request):
    k, form, con = await _post(request)
    z = _recht(con, k, form)
    back = f"{PFAD}?ziel={z}"
    try:
        preis, zahler, kasse = ausbauen(con, z, str(form.get("typ", "")), _anzahl(form.get("anzahl")), k,
                                        aus_kasse=geld.betrag_lesen(form.get("aus_kasse", "")) or 0, fehlbetrag=bool(form.get("fehlbetrag")))
        con.commit()
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, f"Gebaut. Die {zahler} zahlt {geld.mark(preis)} auf einmal" + (f", davon {geld.mark(kasse)} direkt aus der Kasse über den Industrie-Etat hinaus." if kasse else "."))


async def anbieten_post(request):
    k, form, con = await _post(request)
    z = _recht(con, k, form)
    back = f"{PFAD}markt/?ziel={z}"
    try:
        preis = geld.betrag_lesen(form.get("preis", "")) or 0
        anbieten(con, z, _zahl(form.get("menge")), preis, k)
        con.commit()
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, "Angebot eingestellt.")


async def kaufen_post(request):
    k, form, con = await _post(request)
    z = _recht(con, k, form)
    back = f"{PFAD}markt/?ziel={z}"
    try:
        pz = _zahl(form.get("prozent"))
        summe, wer, menge = kaufen(con, _anzahl(form.get("angebot")), z, pz, k)
        con.commit()
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, f"Gekauft von {wer}: {gwh_text(menge)} für {geld.mark(summe)}.")


async def zurueck_post(request):
    k, form, con = await _post(request)
    z = _recht(con, k, form)
    back = f"{PFAD}markt/?ziel={z}"
    try:
        zurueckziehen(con, _anzahl(form.get("angebot")), z, k)
        con.commit()
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, "Angebot zurückgezogen.")


async def stilllegen_post(request):
    k, form, con = await _post(request)
    if not sa.ist_rp(k):
        raise web.HTTPForbidden(text="Stilllegungen ordnet die RP-Leitung an.")
    z = str(form.get("ziel", ""))
    if z not in {s for s, _ in _ziele(con)}:
        raise web.HTTPForbidden()
    back = RPE
    try:
        stilllegen(con, z, str(form.get("typ", "")), _anzahl(form.get("anzahl")), k)
        con.commit()
    except geld.Fehler as e:
        con.rollback()
        sa.weiter(back, str(e), True)
    sa.weiter(back, "Vom Netz genommen.")


async def saetze_post(request):
    k, form, con = await _post(request)
    if not sa.ist_rp(k):
        raise web.HTTPForbidden()
    neu = {}
    for n, _t in SAETZE:
        v = _zahl(form.get(n))
        if not (0 < v <= 1e7) or (n in ("zuf_max", "infra_max", "ind_max", "kauf_unter") and v > 100) or (n == "bau_faktor" and v > 1000):
            sa.weiter(RPE, f"Bitte gültige Werte angeben ({dict(SAETZE)[n]}).", True)
        neu[n] = int(v) if v == int(v) else v
    geld.einstellung_setzen(con, "energie", neu, k)
    con.commit()
    leeren()
    sa.weiter(RPE, "Sätze gespeichert.")


@sa.seite("rp")
async def rp_energie(request, k):
    """Sätze und Stilllegungen – nur in der RP-Leitungssicht."""
    con = request.app["db"]
    s = einstellungen(con)
    c = amt.csrf_feld(request)
    felder = "".join(f'<div><label for="s-{n}">{esc(t)}</label><input id="s-{n}" name="{n}" value="{esc(str(s[n]).replace(".", ","))}" inputmode="decimal" required></div>' for n, t in SAETZE)
    opt_ziel = "".join(f'<option value="{esc(z)}">{esc(n)}</option>' for z, n in _ziele(con))
    opt_typ = "".join(f'<option value="{t}">{esc(n)} ({gwh_text(g)}/Monat)</option>' for t, n, g, _p, _k in TYPEN)
    zeilen = []
    for z, n in _ziele(con):
        b = bilanz(con, z)
        zeilen.append((f'<a href="{PFAD}?ziel={esc(z)}">{esc(n)}</a>', gwh_text(b["bedarf"]), gwh_text(b["angebot"]), f'{_de(b["v_ges"] * 100, 0)} %'))
    inhalt = (CSS + f'<h1>{amt.ic("zap")} Energie · Konfiguration</h1>{amt.meldung(request)}'
              f'<h2>Sätze</h2><form class="ee-form" method="post" action="{PFAD}saetze">{c}{felder}<button class="btn" type="submit">{amt.ic("check")}Speichern</button></form>'
              f'<h2>Kraftwerke stilllegen</h2><form class="ee-form" method="post" action="{PFAD}stilllegen">{c}'
              f'<div><label for="rs-z">Haushalt</label><select id="rs-z" name="ziel">{opt_ziel}</select></div>'
              f'<div><label for="rs-t">Kraftwerk</label><select id="rs-t" name="typ">{opt_typ}</select></div>'
              '<div><label for="rs-g">Anzahl</label><input id="rs-g" name="anzahl" type="number" min="1" value="1" required></div>'
              '<button class="btn zweit" type="submit">Stilllegen</button></form>'
              + _auf("Lage aller Haushalte", amt.tabelle(["Haushalt", "Bedarf", "Erzeugung", "Versorgung"], zeilen, klasse="ee-tab"), "landmark"))
    return sa.ant(request, k, "Energie: Konfiguration", "sa-rp-energie", inhalt)


async def _automatik(app):
    while True:
        try:
            monatswechsel(app["db"])
        except Exception:
            log.exception("Monatswechsel der Veredelungs-Boni fehlgeschlagen")
        await asyncio.sleep(60)


def registrieren(app):
    einrichten(app["db"])
    try:
        monatswechsel(app["db"])
    except Exception:
        log.exception("Monatswechsel beim Start fehlgeschlagen")

    async def start(app_):
        app_["energie_aufgabe"] = asyncio.get_event_loop().create_task(_automatik(app_))

    async def stopp(app_):
        app_["energie_aufgabe"].cancel()
    app.on_startup.append(start)
    app.on_cleanup.append(stopp)
    app.router.add_get(PFAD, seite)
    app.router.add_get(RPE, rp_energie)
    app.router.add_get(PFAD + "markt/", markt)
    app.router.add_post(PFAD + "anbieten", anbieten_post)
    app.router.add_post(PFAD + "kaufen", kaufen_post)
    app.router.add_post(PFAD + "zurueck", zurueck_post)
    app.router.add_post(PFAD + "ausbau", ausbau_post)
    app.router.add_post(PFAD + "stilllegen", stilllegen_post)
    app.router.add_post(PFAD + "saetze", saetze_post)
