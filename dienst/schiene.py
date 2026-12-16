"""Schienen- und Eisenbahnwesen (Reichsamt für Eisenbahnverkehr): Netz, Zustand, Unterhalt, Modernisierung, Fonds für das Transportwesen.

Netz
- karte_daten/schiene.json (werkzeuge/schiene_holen.py + schiene_bauen.py, aus OpenStreetMap): Streckenabschnitte (Klasse hs/haupt/gueter/neben,
  NUTS-3-Gebiet g der Abschnittsmitte, Länge km) und Bahnhöfe (anker = Hauptbahnhof/Verkehrsknoten, umschlag = Rangier-/Güterbahnhof, Terminal).
- Teilstaat eines Objekts = Teilstaat seines Gebiets im aktuellen Kartenstand; Gebiete der Reichsunmittelbaren Territorien gehören dem Reich („reich“).
- Zustand 0–100 je Objekt (sv_objekte): modern ≥ 70, gemäßigt ≥ 40, sonst marode. Startwert einmalig je Objekt aus Klasse und Kennung (siehe start_zustand).

Geld (Sätze in gk_einstellungen „verkehr“, Vorgabe VORGABE)
- Wiederbeschaffungswert je km bzw. je Bahnhof. Unterhalt je Monat = unterhalt % des Werts. Modernisierungspflicht je Quartal = pflicht % des Werts.
  Modernisieren eines Objekts setzt den Zustand auf 100 und kostet Wert × (100 − Zustand) / 100 × modernisierung %.
- Fonds für das Transportwesen (Sonderkonto „fonds_transport“): Beim Monatslauf (aufkommen.ausfuehren → monatslauf) fließt der Etat „Transportwesen“
  jedes Teilstaats und des Reiches hinein (Buchung Volkswirtschaft → Fonds: Der Betrag war schon als Pflichtausgabe aus der Kasse abgeflossen, er
  landet jetzt im Fonds statt in der Volkswirtschaft). Aus dem Fonds werden Unterhalt und Modernisierungen bezahlt; was übrig bleibt, spart der Fonds an.

Folgen (monatslauf, je Objekt Zustandspunkte im Monat)
- Alterung je Klasse (alterung_*).
- Fonds reicht nicht für den Unterhalt: + verfall_unterhalt × fehlender Anteil (überall).
- Fairness: Verhältnis Beitrag ÷ Bedarf (Unterhalt + Pflicht/3) eines Teilstaats im Vergleich zum Durchschnitt aller Teilstaaten. Liegt es unter
  fair_schwelle %, verfällt die Infrastruktur dieses Teilstaats zusätzlich (bis verfall_fair bei fair_voll % und darunter).
- Modernisierungsrückstand (nicht erfüllte Pflicht früherer Quartale): + verfall_rueckstand × Rückstand ÷ Quartalspflicht (höchstens einmal), überall.
- Modernisierungsturnus = Kalenderquartal ab start_turnus. Nicht erfüllte Pflicht kommt auf das nächste Quartal oben drauf (sv_turnus).
- Wirksamkeit: Decken die Beiträge des ganzen Reiches den Bedarf nicht (Deckung < 100 %), sinkt die Wirksamkeit des Transportwesens in ALLEN
  Teilstaaten (entwicklung: Transportniveau und BIP pro Kopf, wirkungen_fuer). Der Netzzustand jedes Teilstaats wirkt ebenso auf sein Transportniveau.
"""
import hashlib
import json
import logging
import os
import time
from datetime import date

import amt
import config
import geld

log = logging.getLogger("schiene")
DATEI = os.path.join(config.HIER, "karte_daten", "schiene.json")
FONDS = "fonds_transport"
FONDS_NAME = "Fonds für das Transportwesen"
geld.SONDER.setdefault(FONDS, FONDS_NAME)
geld.BUCHUNGSART.update({"transportetat": "Transportetat", "unterhalt_verkehr": "Unterhalt Verkehrswege", "modernisierung": "Modernisierung Verkehrswege"})

KLASSEN = {
    "hs": {"name": "Schnellfahrstrecke", "mehrzahl": "Schnellfahrstrecken", "farbe": "#d1242f"},
    "haupt": {"name": "Hauptstrecke", "mehrzahl": "Hauptstrecken (wichtige Güterverbindungen)", "farbe": "#1f5fbf"},
    "gueter": {"name": "Güterstrecke", "mehrzahl": "Güterstrecken", "farbe": "#e07b00"},
    "neben": {"name": "Nebenstrecke", "mehrzahl": "Nebenstrecken", "farbe": "#a3a9b1"},
}
BAHNHOF = {"anker": {"name": "Ankerbahnhof", "mehrzahl": "Ankerbahnhöfe"}, "umschlag": {"name": "Umschlagbahnhof", "mehrzahl": "Umschlagbahnhöfe"}}
STUFEN = [(70, "modern", "Modern", "#2e8b57"), (40, "gemaessigt", "Gemäßigt", "#d99a00"), (0, "marode", "Marode", "#c62828")]
VORGABE = {
    # Wiederbeschaffungswert in Kronen je km Strecke bzw. je Bahnhof (Grundlage aller Kosten)
    "wert_hs": 45000000, "wert_haupt": 18000000, "wert_gueter": 13500000, "wert_neben": 6750000, "wert_anker": 1350000000, "wert_umschlag": 560000000,
    "unterhalt": 0.12,        # % des Werts je Monat
    "pflicht": 1.2,           # % des Werts je Quartal (Modernisierungspflicht)
    "modernisierung": 100,    # % : Modernisieren kostet Wert × (100 − Zustand)/100 × Satz
    "alterung_hs": 0.35, "alterung_haupt": 0.40, "alterung_gueter": 0.45, "alterung_neben": 0.50, "alterung_anker": 0.30, "alterung_umschlag": 0.35,
    "verfall_unterhalt": 3.0, "verfall_fair": 2.5, "verfall_rueckstand": 1.0,
    "fair_schwelle": 70, "fair_voll": 30,
    "start_turnus": "2027-Q1",
    "netz_neutral": 60, "netz_staerke": 0.30, "wirk_max": 30,
}
geld.VORGABEN.setdefault("verkehr", VORGABE)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sv_objekte (id TEXT PRIMARY KEY, zustand REAL NOT NULL, modernisiert INTEGER, geaendert INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sv_laeufe (periode TEXT PRIMARY KEY, zeit INTEGER NOT NULL, zufluss INTEGER NOT NULL, unterhalt_soll INTEGER NOT NULL,
    unterhalt_bezahlt INTEGER NOT NULL, bedarf INTEGER NOT NULL, deckung REAL NOT NULL, wirksamkeit REAL NOT NULL, fonds_nach INTEGER NOT NULL,
    turnus TEXT NOT NULL DEFAULT '', rueckstand INTEGER NOT NULL DEFAULT 0, netz_vor REAL, netz_nach REAL, autor_name TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS sv_beitraege (periode TEXT NOT NULL, schl TEXT NOT NULL, name TEXT NOT NULL, beitrag INTEGER NOT NULL, bedarf INTEGER NOT NULL,
    verhaeltnis REAL, verfall REAL NOT NULL DEFAULT 0, netz REAL, PRIMARY KEY (periode, schl));
CREATE TABLE IF NOT EXISTS sv_turnus (turnus TEXT PRIMARY KEY, pflicht INTEGER NOT NULL, uebertrag INTEGER NOT NULL, eroeffnet INTEGER NOT NULL,
    abgeschlossen INTEGER, bezahlt INTEGER, rueckstand INTEGER);
CREATE TABLE IF NOT EXISTS sv_modernisierungen (id INTEGER PRIMARY KEY AUTOINCREMENT, zeit INTEGER NOT NULL, turnus TEXT NOT NULL, objekt TEXT NOT NULL,
    name TEXT NOT NULL, schl TEXT NOT NULL, zustand_vor REAL NOT NULL, kosten INTEGER NOT NULL, autor_id TEXT, autor_name TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS sv_modernisierungen_t ON sv_modernisierungen (turnus);
"""

_NETZ = {"zeit": None, "daten": None}


def netz():
    """schiene.json (bei Änderung der Datei neu geladen). Leer, solange das Netz nicht gebaut ist."""
    try:
        m = os.path.getmtime(DATEI)
    except OSError:
        return {"strecken": [], "bahnhoefe": [], "quelle": "", "gebaut": ""}
    if m != _NETZ["zeit"]:
        with open(DATEI, encoding="utf-8") as fh:
            d = json.load(fh)
        for s in d["strecken"]:
            s["art"] = "strecke"
        _NETZ.update(zeit=m, daten=d)
    return _NETZ["daten"]


def einrichten(con):
    con.executescript(SCHEMA)
    geld._anlegen(con, "sonder", FONDS_NAME, stelle=FONDS)
    objekte_sichern(con)
    con.commit()


def einstellungen(con):
    s = dict(VORGABE)
    s.update(geld.einstellung(con, "verkehr"))
    return s


def start_zustand(oid, art):
    """Startzustand (einmalig): je Klasse eine Spanne, die Lage darin aus der Kennung (gleichmäßig verteilt, immer gleich)."""
    lo, hi = {"hs": (68, 94), "haupt": (42, 82), "gueter": (35, 76), "neben": (22, 66), "anker": (48, 88), "umschlag": (38, 78)}.get(art, (40, 70))
    h = int(hashlib.sha1(oid.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return round(lo + (hi - lo) * h, 1)


def _art(o):
    return o["k"] if o.get("art") == "strecke" else o["art"]


def objekte_sichern(con):
    d = netz()
    vorhanden = {r[0] for r in con.execute("SELECT id FROM sv_objekte")}
    jetzt = int(time.time())
    neu = [(o["id"], start_zustand(o["id"], _art(o)), jetzt) for o in d["strecken"] + d["bahnhoefe"] if o["id"] not in vorhanden]
    if neu:
        con.executemany("INSERT OR IGNORE INTO sv_objekte (id, zustand, geaendert) VALUES (?,?,?)", neu)
        log.info("Schienennetz: %d Objekte mit Startzustand angelegt", len(neu))


def stufe(z):
    for grenze, schl, name, farbe in STUFEN:
        if z >= grenze:
            return schl, name, farbe
    return STUFEN[-1][1:]


def staat_von_gebiet(con):
    """{NUTS-3: (schl, name)} nach aktuellem Kartenstand; schl = 'reich' (Reichsunmittelbare Territorien) oder 'ts-<sid>'."""
    import karte
    st = karte.aktuell(con)["stand"]
    namen = {s["id"]: s for s in st["staaten"]}
    out = {}
    for g, sid in st["gebiete"].items():
        s = namen.get(sid)
        if not s:
            continue
        out[g] = ("reich", s["name"]) if geld.ist_reichsgebiet(s) else ("ts-" + sid, s["name"])
    return out


def wert(o, s):
    """Wiederbeschaffungswert in Heller."""
    if o.get("art") == "strecke":
        return int(o["km"] * float(s["wert_" + o["k"]]) * 100)
    return int(float(s["wert_" + o["art"]]) * 100)


def unterhalt(o, s):
    return int(wert(o, s) * float(s["unterhalt"]) / 100)


def pflicht_q(o, s):
    return int(wert(o, s) * float(s["pflicht"]) / 100)


def mod_kosten(o, s):
    return int(wert(o, s) * max(0.0, 100 - o["zustand"]) / 100 * float(s["modernisierung"]) / 100)


def objekte(con, s=None):
    """Alle Objekte des Netzes im Reich mit Zustand, Teilstaat und Kosten (Liste von dicts, Kopien)."""
    s = s or einstellungen(con)
    d = netz()
    zst = {r["id"]: r for r in con.execute("SELECT * FROM sv_objekte")}
    staaten = staat_von_gebiet(con)
    out = []
    for o in d["strecken"] + d["bahnhoefe"]:
        st = staaten.get(o["g"])
        if not st:
            continue
        z = zst.get(o["id"])
        x = dict(o, schl=st[0], staat=st[1], zustand=float(z["zustand"]) if z else start_zustand(o["id"], _art(o)),
                 modernisiert=z["modernisiert"] if z else None)
        x["wert"] = wert(x, s)
        x["unterhalt"] = unterhalt(x, s)
        x["pflicht"] = pflicht_q(x, s)
        x["mod_kosten"] = mod_kosten(x, s)
        x["stufe"] = stufe(x["zustand"])[0]
        out.append(x)
    return out


def netzindex(liste):
    """Mittlerer Zustand, gewichtet nach Wert (0–100), oder None ohne Objekte."""
    w = sum(o["wert"] for o in liste)
    return sum(o["zustand"] * o["wert"] for o in liste) / w if w else None


def nach_staat(objs):
    out = {}
    for o in objs:
        out.setdefault(o["schl"], []).append(o)
    return out


def objekt_name(o):
    if o.get("art") == "strecke":
        return f'{KLASSEN[o["k"]]["name"]} {o["n"]}'
    return o["n"]


# ---------------------------------------------------------------- Modernisierungsturnus (Kalenderquartal)

def quartal(d=None):
    d = d or date.today()
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def quartal_folgend(q):
    j, n = int(q[:4]), int(q[-1])
    return f"{j + 1}-Q1" if n == 4 else f"{j}-Q{n + 1}"


def quartal_text(q):
    j, n = q[:4], int(q[-1])
    monate = {1: "Januar – März", 2: "April – Juni", 3: "Juli – September", 4: "Oktober – Dezember"}[n]
    return f"{n}. Quartal {j} ({monate})"


def quartal_ende(q):
    j, n = int(q[:4]), int(q[-1])
    import calendar
    m = n * 3
    return date(j, m, calendar.monthrange(j, m)[1])


def bezahlt_im(con, turnus):
    return int(con.execute("SELECT COALESCE(SUM(kosten), 0) FROM sv_modernisierungen WHERE turnus=?", (turnus,)).fetchone()[0])


def turnus_sichern(con, s=None, objs=None, commit=True):
    """Legt das laufende Quartal an (und schließt alle früheren ab: Rückstand = Soll − bezahlt → Übertrag ins nächste). None vor start_turnus."""
    s = s or einstellungen(con)
    cur = quartal()
    if cur < s["start_turnus"]:
        return None
    r = con.execute("SELECT * FROM sv_turnus WHERE turnus=?", (cur,)).fetchone()
    if r:
        return r
    letzte = con.execute("SELECT * FROM sv_turnus WHERE turnus<? ORDER BY turnus DESC LIMIT 1", (cur,)).fetchone()
    objs = objs if objs is not None else objekte(con, s)
    pflicht = sum(o["pflicht"] for o in objs)
    q = letzte["turnus"] if letzte else None
    uebertrag = 0
    jetzt = int(time.time())
    if letzte:
        while q < cur:
            r0 = con.execute("SELECT * FROM sv_turnus WHERE turnus=?", (q,)).fetchone()
            if r0 is None:   # übersprungenes Quartal (kein Aufruf darin): mit voller Pflicht nachtragen
                con.execute("INSERT INTO sv_turnus (turnus, pflicht, uebertrag, eroeffnet) VALUES (?,?,?,?)", (q, pflicht, uebertrag, jetzt))
                r0 = con.execute("SELECT * FROM sv_turnus WHERE turnus=?", (q,)).fetchone()
            if r0["abgeschlossen"] is None:
                bez = bezahlt_im(con, q)
                rueck = max(0, r0["pflicht"] + r0["uebertrag"] - bez)
                con.execute("UPDATE sv_turnus SET abgeschlossen=?, bezahlt=?, rueckstand=? WHERE turnus=?", (jetzt, bez, rueck, q))
                uebertrag = rueck
            else:
                uebertrag = r0["rueckstand"] or 0
            q = quartal_folgend(q)
    con.execute("INSERT INTO sv_turnus (turnus, pflicht, uebertrag, eroeffnet) VALUES (?,?,?,?)", (cur, pflicht, uebertrag, jetzt))
    if commit:
        con.commit()
    return con.execute("SELECT * FROM sv_turnus WHERE turnus=?", (cur,)).fetchone()


def turnus_stand(con, s=None, objs=None):
    """Laufendes Quartal: {turnus, text, pflicht, uebertrag, soll, bezahlt, offen, ende, aktiv} (aktiv False vor start_turnus)."""
    s = s or einstellungen(con)
    r = turnus_sichern(con, s, objs)
    if r is None:
        q = s["start_turnus"]
        return {"turnus": q, "text": quartal_text(q), "pflicht": 0, "uebertrag": 0, "soll": 0, "bezahlt": bezahlt_im(con, quartal()), "offen": 0,
                "ende": quartal_ende(q), "aktiv": False}
    bez = bezahlt_im(con, r["turnus"])
    soll = r["pflicht"] + r["uebertrag"]
    return {"turnus": r["turnus"], "text": quartal_text(r["turnus"]), "pflicht": r["pflicht"], "uebertrag": r["uebertrag"], "soll": soll, "bezahlt": bez,
            "offen": max(0, soll - bez), "ende": quartal_ende(r["turnus"]), "aktiv": True}


# ---------------------------------------------------------------- Modernisieren

def fonds(con):
    return geld.sonder(con, FONDS)


def modernisieren(con, k, ids):
    """Setzt die Objekte auf Zustand 100 und bezahlt das aus dem Fonds (eine Buchung). Gibt (Anzahl, Kosten in Heller) zurück."""
    s = einstellungen(con)
    ids = list(dict.fromkeys(i for i in ids if i))
    alle = {o["id"]: o for o in objekte(con, s)}
    wahl = [alle[i] for i in ids if i in alle and alle[i]["mod_kosten"] > 0]
    if not wahl:
        raise geld.Fehler("Nichts zu modernisieren: Die gewählten Objekte sind schon in bestem Zustand oder nicht (mehr) im Reich.")
    summe = sum(o["mod_kosten"] for o in wahl)
    f = fonds(con)
    if f["saldo"] < summe:
        raise geld.Fehler(f"Der Fonds reicht nicht: Die Modernisierung kostet {geld.mark(summe)}, im Fonds sind {geld.mark(f['saldo'])}.")
    turnus = quartal()
    text = (f"Modernisierung {objekt_name(wahl[0])}" if len(wahl) == 1 else f"Modernisierung von {len(wahl)} Objekten des Schienennetzes")
    geld.buchen(con, f["id"], geld.sonder(con, "volkswirtschaft")["id"], summe, "modernisierung", text, k, bezug=f"SV-{turnus}")
    jetzt = int(time.time())
    for o in wahl:
        con.execute("UPDATE sv_objekte SET zustand=100, modernisiert=?, geaendert=? WHERE id=?", (jetzt, jetzt, o["id"]))
        con.execute("INSERT INTO sv_modernisierungen (zeit, turnus, objekt, name, schl, zustand_vor, kosten, autor_id, autor_name) VALUES (?,?,?,?,?,?,?,?,?)",
                    (jetzt, turnus, o["id"], objekt_name(o), o["schl"], o["zustand"], o["mod_kosten"], k["id"], k["name"]))
    geld.protokoll(con, k, "Modernisierung", f"{text}: {geld.mark(summe)} aus dem {FONDS_NAME}")
    con.commit()
    return len(wahl), summe


def vorschlag(objs, betrag):
    """Objekte für die offene Pflicht: zuerst die maroden, wichtige Klassen vorn, bis der Betrag erreicht ist."""
    rang = {"hs": 0, "anker": 1, "haupt": 2, "umschlag": 3, "gueter": 4, "neben": 5}
    kand = sorted((o for o in objs if o["mod_kosten"] > 0), key=lambda o: (o["zustand"] >= 40, rang.get(_art(o), 9), o["zustand"]))
    out, summe = [], 0
    for o in kand:
        if summe >= betrag:
            break
        out.append(o)
        summe += o["mod_kosten"]
    return out, summe


# ---------------------------------------------------------------- Monatslauf (aus aufkommen.ausfuehren)

def beitraege(liste):
    """{schl: (name, Heller)}: Etat „Transportwesen“ je Teilstaat und des Reiches (Reich = Summe seiner Ausgaben über alle Posten) im Haushalt `liste`."""
    out = {}
    reich = 0
    for x in liste:
        reich += int((x.get("verteilung_reich") or {}).get("transport", 0))
        if not x["reichsgebiet"] and x.get("verteilung_land"):
            out["ts-" + x["staat"]] = (x["name"], int(x["verteilung_land"].get("transport", 0)))
    out["reich"] = ("Reich", reich)
    return out


def bewertung(con, liste, s=None, objs=None):
    """Fairness und Deckung für einen Haushalt `liste` (ohne zu buchen): {zeilen: [{schl, name, beitrag, bedarf, verhaeltnis, verfall, netz}],
    beitrag, bedarf, deckung, wirksamkeit, referenz}."""
    s = s or einstellungen(con)
    objs = objs if objs is not None else objekte(con, s)
    je = nach_staat(objs)
    bt = beitraege(liste)
    zeilen = []
    for schl, (name, b) in bt.items():
        os_ = je.get(schl, [])
        bedarf = sum(o["unterhalt"] for o in os_) + sum(o["pflicht"] for o in os_) // 3
        zeilen.append({"schl": schl, "name": "Reichsunmittelbare Territorien (Reichsetat)" if schl == "reich" else name, "beitrag": b, "bedarf": bedarf,
                       "netz": netzindex(os_), "km": sum(o.get("km", 0) for o in os_)})
    ts = [z for z in zeilen if z["schl"] != "reich" and z["bedarf"] > 0]
    ref = (sum(z["beitrag"] for z in ts) / sum(z["bedarf"] for z in ts)) if ts and sum(z["bedarf"] for z in ts) else None
    schwelle, voll = float(s["fair_schwelle"]) / 100, float(s["fair_voll"]) / 100
    for z in zeilen:
        z["verhaeltnis"] = (z["beitrag"] / z["bedarf"] / ref) if (ref and z["bedarf"] > 0) else None
        v = z["verhaeltnis"]
        z["verfall"] = (float(s["verfall_fair"]) * min(1.0, max(0.0, (schwelle - v) / max(0.01, schwelle - voll)))
                        if (v is not None and z["schl"] != "reich" and v < schwelle) else 0.0)
    gb, gd = sum(z["beitrag"] for z in zeilen), sum(z["bedarf"] for z in zeilen)
    deckung = gb / gd if gd else 1.0
    return {"zeilen": sorted(zeilen, key=lambda z: (z["schl"] != "reich", z["name"])), "beitrag": gb, "bedarf": gd, "deckung": deckung,
            "wirksamkeit": min(1.0, max(0.4, deckung)), "referenz": ref}


def monatslauf(con, periode, liste, k):
    """Einmal je Haushaltsmonat: Zufluss in den Fonds, Unterhalt, Zustand des Netzes. Gibt True zurück, wenn gebucht wurde."""
    if con.execute("SELECT 1 FROM sv_laeufe WHERE periode=?", (periode,)).fetchone():
        return False
    s = einstellungen(con)
    objekte_sichern(con)
    objs = objekte(con, s)
    if not objs:
        return False
    import schatzamt as sa
    monat = sa._monatsname(periode)
    f = fonds(con)
    vw = geld.sonder(con, "volkswirtschaft")
    bew = bewertung(con, liste, s, objs)
    zufluss = 0
    for z in bew["zeilen"]:
        if z["beitrag"] > 0:
            geld.buchen(con, vw["id"], f["id"], z["beitrag"], "transportetat", f"Transportetat {monat}: {z['name']}", k, bezug=f"AK-{periode}", minus=True)
            zufluss += z["beitrag"]
    t = turnus_sichern(con, s, objs, commit=False)
    rueck = (t["uebertrag"] if t else 0)
    soll = sum(o["unterhalt"] for o in objs)
    f = fonds(con)
    bezahlt = min(soll, max(0, f["saldo"]))
    if bezahlt > 0:
        geld.buchen(con, f["id"], vw["id"], bezahlt, "unterhalt_verkehr", f"Unterhalt des Schienennetzes {monat}", k, bezug=f"SV-{periode}")
    deckung_u = bezahlt / soll if soll else 1.0
    fair = {z["schl"]: z["verfall"] for z in bew["zeilen"]}
    pfl_q = t["pflicht"] if t else 0
    extra_r = float(s["verfall_rueckstand"]) * min(1.0, rueck / pfl_q) if pfl_q and rueck else 0.0
    extra_u = float(s["verfall_unterhalt"]) * (1 - deckung_u)
    vor = netzindex(objs)
    jetzt = int(time.time())
    for o in objs:
        minus = float(s["alterung_" + _art(o)]) + extra_u + extra_r + fair.get(o["schl"], 0.0)
        o["zustand"] = max(0.0, round(o["zustand"] - minus, 2))
        con.execute("UPDATE sv_objekte SET zustand=?, geaendert=? WHERE id=?", (o["zustand"], jetzt, o["id"]))
    je = nach_staat(objs)
    for z in bew["zeilen"]:
        con.execute("INSERT OR REPLACE INTO sv_beitraege (periode, schl, name, beitrag, bedarf, verhaeltnis, verfall, netz) VALUES (?,?,?,?,?,?,?,?)",
                    (periode, z["schl"], z["name"], z["beitrag"], z["bedarf"], z["verhaeltnis"], z["verfall"], netzindex(je.get(z["schl"], []))))
    con.execute("INSERT INTO sv_laeufe (periode, zeit, zufluss, unterhalt_soll, unterhalt_bezahlt, bedarf, deckung, wirksamkeit, fonds_nach, turnus, rueckstand, "
                "netz_vor, netz_nach, autor_name) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (periode, jetzt, zufluss, soll, bezahlt, bew["bedarf"], bew["deckung"], bew["wirksamkeit"], fonds(con)["saldo"], t["turnus"] if t else "",
                 rueck, vor, netzindex(objs), k["name"] if k else "System"))
    geld.protokoll(con, k, "Transportwesen", f"{monat}: Zufluss {geld.mark(zufluss)}, Unterhalt {geld.mark(bezahlt)} von {geld.mark(soll)}, "
                                             f"Deckung {round(bew['deckung'] * 100)} %")
    _CACHE.clear()
    return True


# ---------------------------------------------------------------- Wirkung auf die Entwicklung (entwicklung.entwickeln)

_CACHE = {}


def _staat_lage(con):
    """{schl: netzindex} und letzte Wirksamkeit, 60 s zwischengespeichert (entwicklung rechnet bei jedem Seitenaufruf)."""
    c = _CACHE.get("lage")
    if c and time.time() - c[0] < 60:
        return c[1]
    s = einstellungen(con)
    objs = objekte(con, s)
    je = {schl: netzindex(l) for schl, l in nach_staat(objs).items()}
    r = con.execute("SELECT wirksamkeit, deckung, periode FROM sv_laeufe ORDER BY periode DESC LIMIT 1").fetchone()
    lage = {"netz": je, "wirksamkeit": float(r["wirksamkeit"]) if r else 1.0, "deckung": float(r["deckung"]) if r else None, "s": s}
    _CACHE["lage"] = (time.time(), lage)
    return lage


def wirkungen_fuer(con, schl, periode=None):
    """(Effekte, Verschiebungen) wie energie.wirkungen_fuer: Netzzustand des Haushalts und Wirksamkeit des Transportwesens im ganzen Reich."""
    try:
        lage = _staat_lage(con)
    except Exception:
        log.exception("Schienennetz: Lage nicht berechenbar")
        return [], {}
    s = lage["s"]
    effekte, shift = [], {}
    n = lage["netz"].get(schl)
    if n is not None:
        shift["transport"] = max(-12.0, min(6.0, float(s["netz_staerke"]) * (n - float(s["netz_neutral"]))))
        if n < 45:
            effekte.append({"hebel": "zuf_pt", "wert": -min(2.0, 0.08 * (45 - n)), "titel": "Marode Bahnen", "modul": "transport",
                            "text": f"Das Schienennetz ist in schlechtem Zustand (Zustand {round(n)} von 100): Verspätungen und Ausfälle"})
    w = lage["wirksamkeit"]
    if w < 0.999:
        shift["transport"] = shift.get("transport", 0.0) - float(s["wirk_max"]) * (1 - w)
        effekte.append({"hebel": "kopf_pct", "wert": -round(3.0 * (1 - w), 2), "titel": "Zu wenig Geld für die Verkehrswege", "modul": "transport",
                        "text": f"Das Reich deckt nur {round((lage['deckung'] if lage['deckung'] is not None else w) * 100)} % des Bedarfs seiner Verkehrswege: "
                                f"Das Transportwesen wirkt überall schwächer"})
    return effekte, shift


def registrieren(app):
    einrichten(app["db"])
