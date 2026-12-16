"""Schienen- und Eisenbahnwesen (Reichsamt für Eisenbahnverkehr): Netz, Zustandsstufen, Instandhaltung, Modernisierung, Fonds für das Transportwesen.

Netz
- karte_daten/schiene.json (werkzeuge/schiene_holen.py + schiene_bauen.py, aus OpenStreetMap): Strecken (Klasse hs/haupt/gueter/neben; Schnellfahrstrecken
  als ganze Linien je Teilstaat), Bahnhöfe (anker = Personenbahnhof: Hauptbahnhof/Verkehrsknoten, umschlag = Güterbahnhof: Rangier-/Güterbahnhof, Terminal).
- Teilstaat eines Objekts = Teilstaat seines Gebiets im aktuellen Kartenstand; die Reichsunmittelbaren Territorien sind „reich“.

Zustand (seit 17.12.2026 vier Stufen, sv_objekte.stufe): 3 modern · 2 gemäßigt · 1 marode · 0 unbenutzbar (reparierbar).
Startstufe einmalig je Objekt aus Klasse und Kennung (start_stufe).

Fonds und Guthaben
- Fonds für das Transportwesen (Sonderkonto „fonds_transport“): Beim Haushaltslauf (aufkommen.ausfuehren → monatslauf) fließt der Etat
  „Transportwesen“ jedes Teilstaats und des Reiches hinein (Volkswirtschaft → Fonds). Jeder Haushalt hat darin ein GUTHABEN (sv_konto):
  eigene Einzahlungen minus eigene Ausgaben. Das Guthaben des Reiches („reich“, Reichsetat) bezahlt das Netz der Reichsunmittelbaren Territorien
  und die Ergänzungen des Generaldirektors in Teilstaaten.
- Instandhaltung alle drei Monate (Haushaltslauf für März, Juni, September, Dezember; instandhaltung_lauf): Bedarf = instandhaltung % des Werts
  jeder benutzbaren Anlage. Reicht das Guthaben des Haushalts, wird der Betrag abgezogen (Fonds → Volkswirtschaft) und die Stufe bleibt. Reicht es
  nicht, wird in der Reihenfolge der Wichtigkeit (Schnellfahrstrecken, Personenbahnhöfe, Hauptstrecken, Güterbahnhöfe, Güter-, Nebenstrecken; je
  größerer Wert zuerst) instand gehalten, solange das Geld reicht – alles andere sinkt um EINE Stufe.
- Plan des Generaldirektors (sv_plan, je Turnus und Haushalt): Reicht das Geld eines Haushalts bis zur Prüfung nicht, kann er die Instandhaltung
  für diesen Turnus AUSSETZEN – dann sinkt bei der Prüfung alles um eine Stufe, ausgenommen die gewählten Gruppen (Strecken-Klassen, Personen-/
  Güterbahnhöfe) und einzelnen Anlagen, die trotzdem instand gehalten werden. Nicht ausgegebenes Geld bleibt im Guthaben.
- Modernisieren setzt eine Anlage auf „modern“: Kosten = Wert × mod_<stufe> %. Ein Teilstaat zahlt aus seinem Guthaben (Mein Teilstaat → Land →
  Verkehr), der Generaldirektor aus dem Guthaben des Reiches (in Teilstaaten = Ergänzung, sv_modernisierungen.rolle).

Wirkungen (wirkungen_fuer, entwicklung.entwickeln) je Haushalt, nach dem Anteil der Stufen am Wert (gemäßigt wirkt nicht):
- Strecken: Wirtschaft (BIP pro Kopf) und Zufriedenheit; unbenutzbare zusätzlich drastisch auf die Industrie; dazu das Transportniveau.
- Personenbahnhöfe (anker): nur Zufriedenheit.   - Güterbahnhöfe (umschlag): nur Wirtschaft (BIP pro Kopf und Industrie).
- Wirksamkeit: Decken die Beiträge des ganzen Reiches den Bedarf nicht, wirkt das Transportwesen in ALLEN Teilstaaten schwächer.
"""
import hashlib
import json
import logging
import os
import time
from datetime import date

import config
import geld

log = logging.getLogger("schiene")
DATEI = os.path.join(config.HIER, "karte_daten", "schiene.json")
FONDS = "fonds_transport"
FONDS_NAME = "Fonds für das Transportwesen"
geld.SONDER.setdefault(FONDS, FONDS_NAME)
geld.BUCHUNGSART.update({"transportetat": "Transportetat", "unterhalt_verkehr": "Instandhaltung Verkehrswege", "modernisierung": "Modernisierung Verkehrswege"})

KLASSEN = {
    "hs": {"name": "Schnellfahrstrecke", "mehrzahl": "Schnellfahrstrecken", "farbe": "#d1242f"},
    "haupt": {"name": "Hauptstrecke", "mehrzahl": "Hauptstrecken (wichtige Güterverbindungen)", "farbe": "#1f5fbf"},
    "gueter": {"name": "Güterstrecke", "mehrzahl": "Güterstrecken", "farbe": "#e07b00"},
    "neben": {"name": "Nebenstrecke", "mehrzahl": "Nebenstrecken", "farbe": "#a3a9b1"},
}
BAHNHOF = {"anker": {"name": "Personenbahnhof", "mehrzahl": "Personenbahnhöfe (Ankerbahnhöfe)"},
           "umschlag": {"name": "Güterbahnhof", "mehrzahl": "Güterbahnhöfe (Umschlagbahnhöfe)"}}
# (Stufe, Schlüssel, Name, Farbe) – absteigend
STUFEN = [(3, "modern", "Modern", "#2e8b57"), (2, "gemaessigt", "Gemäßigt", "#d99a00"), (1, "marode", "Marode", "#c62828"),
          (0, "unbenutzbar", "Unbenutzbar", "#3d1d5c")]
STUFE_SCHL = {n: schl for n, schl, _, _ in STUFEN}
PUNKTE = {3: 100, 2: 65, 1: 30, 0: 0}   # für den Netzzustand 0–100 (gewichtet nach Wert)
RANG = {"hs": 0, "anker": 1, "haupt": 2, "umschlag": 3, "gueter": 4, "neben": 5}   # Reihenfolge der Instandhaltung bei knappem Geld
GRUPPEN = {"strecke": "Strecken", "anker": "Personenbahnhöfe", "umschlag": "Güterbahnhöfe"}

VORGABE = {
    # Wiederbeschaffungswert in Kronen je km Strecke bzw. je Bahnhof (Grundlage aller Kosten)
    "wert_hs": 45000000, "wert_haupt": 18000000, "wert_gueter": 13500000, "wert_neben": 6750000, "wert_anker": 1350000000, "wert_umschlag": 560000000,
    "instandhaltung": 1.2,    # % des Werts je Quartal (benutzbare Anlagen)
    "mod_gemaessigt": 20, "mod_marode": 45, "mod_unbenutzbar": 80,   # Modernisieren auf „modern“: % des Werts
    # Wirkungen bei 100 % Anteil der Stufe (je Haushalt, nach Wert); gemäßigt wirkt nicht
    "s_kopf_modern": 3.0, "s_kopf_marode": -3.0, "s_kopf_unbenutzbar": -12.0,       # Strecken → BIP pro Kopf (%)
    "s_zuf_modern": 2.0, "s_zuf_marode": -2.5, "s_zuf_unbenutzbar": -10.0,          # Strecken → Zufriedenheit (Punkte)
    "s_ind_unbenutzbar": -40.0,                                                      # Strecken → Industrieniveau (Punkte)
    "s_trans_modern": 6.0, "s_trans_marode": -8.0, "s_trans_unbenutzbar": -25.0,    # Strecken → Transportniveau (Punkte)
    "p_zuf_modern": 2.0, "p_zuf_marode": -2.0, "p_zuf_unbenutzbar": -8.0,           # Personenbahnhöfe → Zufriedenheit
    "g_kopf_modern": 2.0, "g_kopf_marode": -2.0, "g_kopf_unbenutzbar": -8.0,        # Güterbahnhöfe → BIP pro Kopf
    "g_ind_modern": 4.0, "g_ind_marode": -6.0, "g_ind_unbenutzbar": -30.0,          # Güterbahnhöfe → Industrieniveau
    "wirk_max": 30,           # Transportniveau-Abzug bei Wirksamkeit 0 (Reich deckt seinen Bedarf nicht)
}
geld.VORGABEN.setdefault("verkehr", VORGABE)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sv_objekte (id TEXT PRIMARY KEY, zustand REAL NOT NULL, modernisiert INTEGER, geaendert INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sv_laeufe (periode TEXT PRIMARY KEY, zeit INTEGER NOT NULL, zufluss INTEGER NOT NULL, unterhalt_soll INTEGER NOT NULL,
    unterhalt_bezahlt INTEGER NOT NULL, bedarf INTEGER NOT NULL, deckung REAL NOT NULL, wirksamkeit REAL NOT NULL, fonds_nach INTEGER NOT NULL,
    turnus TEXT NOT NULL DEFAULT '', rueckstand INTEGER NOT NULL DEFAULT 0, netz_vor REAL, netz_nach REAL, autor_name TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS sv_beitraege (periode TEXT NOT NULL, schl TEXT NOT NULL, name TEXT NOT NULL, beitrag INTEGER NOT NULL, bedarf INTEGER NOT NULL,
    verhaeltnis REAL, verfall REAL NOT NULL DEFAULT 0, netz REAL, PRIMARY KEY (periode, schl));
CREATE TABLE IF NOT EXISTS sv_modernisierungen (id INTEGER PRIMARY KEY AUTOINCREMENT, zeit INTEGER NOT NULL, turnus TEXT NOT NULL, objekt TEXT NOT NULL,
    name TEXT NOT NULL, schl TEXT NOT NULL, zustand_vor REAL NOT NULL, kosten INTEGER NOT NULL, autor_id TEXT, autor_name TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS sv_modernisierungen_t ON sv_modernisierungen (turnus);
CREATE TABLE IF NOT EXISTS sv_konto (id INTEGER PRIMARY KEY AUTOINCREMENT, zeit INTEGER NOT NULL, periode TEXT NOT NULL DEFAULT '', schl TEXT NOT NULL,
    betrag INTEGER NOT NULL, art TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS sv_konto_s ON sv_konto (schl);
CREATE TABLE IF NOT EXISTS sv_plan (turnus TEXT NOT NULL, schl TEXT NOT NULL, ausgesetzt INTEGER NOT NULL DEFAULT 0, gruppen TEXT NOT NULL DEFAULT '[]',
    objekte TEXT NOT NULL DEFAULT '[]', von_id TEXT, von_name TEXT NOT NULL DEFAULT '', zeit INTEGER NOT NULL, PRIMARY KEY (turnus, schl));
CREATE TABLE IF NOT EXISTS sv_instandhaltung (turnus TEXT NOT NULL, schl TEXT NOT NULL, periode TEXT NOT NULL, bedarf INTEGER NOT NULL, bezahlt INTEGER NOT NULL,
    guthaben_vor INTEGER NOT NULL, anlagen INTEGER NOT NULL, gesunken INTEGER NOT NULL, zeit INTEGER NOT NULL, PRIMARY KEY (turnus, schl));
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


def _aus_punkten(z):
    """Alte Zustandspunkte (0–100, bis 16.12.2026) → Stufe."""
    return 3 if z >= 70 else 2 if z >= 40 else 1 if z >= 15 else 0


def einrichten(con):
    con.executescript(SCHEMA)
    spalten = lambda t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
    if "rolle" not in spalten("sv_modernisierungen"):   # 16.12.2026: eigene Modernisierung oder Ergänzung (Generaldirektor)
        con.execute("ALTER TABLE sv_modernisierungen ADD COLUMN rolle TEXT NOT NULL DEFAULT 'pflicht'")
    if "unterhalt" not in spalten("sv_beitraege"):     # bezahlte Instandhaltung je Haushalt und Lauf
        con.execute("ALTER TABLE sv_beitraege ADD COLUMN unterhalt INTEGER NOT NULL DEFAULT 0")
    if "stufe" not in spalten("sv_objekte"):           # 17.12.2026: vier Zustandsstufen statt Punkten
        con.execute("ALTER TABLE sv_objekte ADD COLUMN stufe INTEGER")
        for oid, z in con.execute("SELECT id, zustand FROM sv_objekte").fetchall():
            con.execute("UPDATE sv_objekte SET stufe=? WHERE id=?", (_aus_punkten(z), oid))
    geld._anlegen(con, "sonder", FONDS_NAME, stelle=FONDS)
    objekte_sichern(con)
    con.commit()


def einstellungen(con):
    s = dict(VORGABE)
    s.update(geld.einstellung(con, "verkehr"))
    return s


def start_stufe(oid, art):
    """Startstufe (einmalig): je Klasse eine Punktespanne, die Lage darin aus der Kennung (gleichmäßig verteilt, immer gleich) → Stufe."""
    lo, hi = {"hs": (68, 94), "haupt": (42, 82), "gueter": (35, 76), "neben": (22, 66), "anker": (48, 88), "umschlag": (38, 78)}.get(art, (40, 70))
    h = int(hashlib.sha1(oid.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return _aus_punkten(lo + (hi - lo) * h)


def _art(o):
    return o["k"] if o.get("art") == "strecke" else o["art"]


def gruppe(o):
    return "strecke" if o.get("art") == "strecke" else o["art"]


def objekte_sichern(con):
    d = netz()
    vorhanden = {r[0] for r in con.execute("SELECT id FROM sv_objekte")}
    jetzt = int(time.time())
    neu = []
    for o in d["strecken"] + d["bahnhoefe"]:
        if o["id"] not in vorhanden:
            st = start_stufe(o["id"], _art(o))
            neu.append((o["id"], PUNKTE[st], st, jetzt))
    if neu:
        con.executemany("INSERT OR IGNORE INTO sv_objekte (id, zustand, stufe, geaendert) VALUES (?,?,?,?)", neu)
        log.info("Schienennetz: %d Objekte mit Startstufe angelegt", len(neu))


def stufe(n):
    """(Schlüssel, Name, Farbe) der Stufe 0–3."""
    for wert_, schl, name, farbe in STUFEN:
        if int(n) >= wert_:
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


def instandhaltung(o, s):
    """Instandhaltung je Quartal in Heller (unbenutzbare Anlagen brauchen keine)."""
    return int(wert(o, s) * float(s["instandhaltung"]) / 100) if o["zustand"] > 0 else 0


def mod_kosten(o, s):
    if o["zustand"] >= 3:
        return 0
    return int(wert(o, s) * float(s["mod_" + STUFE_SCHL[o["zustand"]]]) / 100)


def objekte(con, s=None):
    """Alle Objekte des Netzes im Reich mit Stufe (zustand 0–3), Teilstaat und Kosten (Liste von dicts, Kopien)."""
    s = s or einstellungen(con)
    d = netz()
    zst = {r["id"]: r for r in con.execute("SELECT id, stufe, modernisiert FROM sv_objekte")}
    staaten = staat_von_gebiet(con)
    out = []
    for o in d["strecken"] + d["bahnhoefe"]:
        st = staaten.get(o["g"])
        if not st:
            continue
        z = zst.get(o["id"])
        stf = int(z["stufe"]) if z and z["stufe"] is not None else start_stufe(o["id"], _art(o))
        x = dict(o, schl=st[0], staat=st[1], zustand=stf, modernisiert=z["modernisiert"] if z else None)
        x["wert"] = wert(x, s)
        x["unterhalt"] = x["instandhaltung"] = instandhaltung(x, s)   # je Quartal („unterhalt“: Name für die Seiten)
        x["mod_kosten"] = mod_kosten(x, s)
        x["stufe"] = STUFE_SCHL[stf]
        out.append(x)
    return out


def netzindex(liste):
    """Netzzustand 0–100 (Stufen modern 100 · gemäßigt 65 · marode 30 · unbenutzbar 0, gewichtet nach Wert) oder None ohne Objekte."""
    w = sum(o["wert"] for o in liste)
    return sum(PUNKTE[o["zustand"]] * o["wert"] for o in liste) / w if w else None


def anteile(liste):
    """{Gruppe: {Stufe-Schlüssel: Anteil am Wert, '_wert': Wert}} für strecke/anker/umschlag."""
    out = {}
    for g in GRUPPEN:
        os_ = [o for o in liste if gruppe(o) == g]
        w = sum(o["wert"] for o in os_)
        out[g] = {schl: (sum(o["wert"] for o in os_ if o["stufe"] == schl) / w if w else 0.0) for _, schl, _, _ in STUFEN}
        out[g]["_wert"] = w
    return out


def nach_staat(objs):
    out = {}
    for o in objs:
        out.setdefault(o["schl"], []).append(o)
    return out


def objekt_name(o):
    if o.get("art") == "strecke":
        return f'{KLASSEN[o["k"]]["name"]} {o["n"]}'
    return o["n"]


# ---------------------------------------------------------------- Quartale (Haushaltsmonate)

def quartal(d=None):
    d = d or date.today()
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


def quartal_von(periode):
    j, m = int(periode[:4]), int(periode[5:7])
    return f"{j}-Q{(m - 1) // 3 + 1}"


def quartal_text(q):
    j, n = q[:4], int(q[-1])
    monate = {1: "Januar – März", 2: "April – Juni", 3: "Juli – September", 4: "Oktober – Dezember"}[n]
    return f"{n}. Quartal {j} ({monate})"


def ist_instandhaltung(periode):
    return int(periode[5:7]) % 3 == 0


def naechste_instandhaltung(con):
    """Haushaltsmonat der nächsten Instandhaltung (März, Juni, September, Dezember ab dem nächsten Lauf)."""
    import etatplan
    p = etatplan.naechster_lauf(con)
    j, m = int(p[:4]), int(p[5:7])
    while m % 3:
        m += 1
    return f"{j}-{m:02d}"


# ---------------------------------------------------------------- Fonds und Guthaben

def fonds(con):
    return geld.sonder(con, FONDS)


def _konto(con, periode, schl, betrag, art, text):
    con.execute("INSERT INTO sv_konto (zeit, periode, schl, betrag, art, text) VALUES (?,?,?,?,?,?)", (int(time.time()), periode, schl, int(betrag), art, text))


def guthaben(con, schl=None):
    """Guthaben eines Haushalts im Fonds (Heller) – oder {schl: Guthaben} für alle."""
    if schl is not None:
        return int(con.execute("SELECT COALESCE(SUM(betrag), 0) FROM sv_konto WHERE schl=?", (schl,)).fetchone()[0])
    return {r[0]: int(r[1]) for r in con.execute("SELECT schl, SUM(betrag) FROM sv_konto GROUP BY schl")}


# ---------------------------------------------------------------- Modernisieren

def modernisieren(con, k, ids, schl=None):
    """Setzt die Anlagen auf „modern“ und bezahlt das aus dem Fonds (eine Buchung). Gibt (Anzahl, Kosten in Heller) zurück.
    schl gesetzt = ein Teilstaat modernisiert sein eigenes Netz aus seinem Guthaben.
    schl None = Reichsbehörde: aus dem Guthaben des Reiches; in Teilstaaten ist es eine Ergänzung."""
    s = einstellungen(con)
    ids = list(dict.fromkeys(i for i in ids if i))
    alle = {o["id"]: o for o in objekte(con, s)}
    wahl = [alle[i] for i in ids if i in alle and alle[i]["mod_kosten"] > 0]
    if schl is not None and any(o["schl"] != schl for o in wahl):
        raise geld.Fehler("Ein Teilstaat modernisiert nur sein eigenes Netz.")
    if not wahl:
        raise geld.Fehler("Nichts zu modernisieren: Die gewählten Anlagen sind schon modern oder nicht (mehr) im Reich.")
    summe = sum(o["mod_kosten"] for o in wahl)
    zahler = schl or "reich"
    gh = guthaben(con, zahler)
    if gh < summe:
        wer = "Ihr Guthaben" if schl else "Das Guthaben des Reiches"
        raise geld.Fehler(f"{wer} im Fonds reicht nicht: Die Modernisierung kostet {geld.mark(summe)}, verfügbar sind {geld.mark(max(0, gh))}.")
    f = fonds(con)
    if f["saldo"] < summe:
        raise geld.Fehler(f"Der Fonds reicht nicht: Die Modernisierung kostet {geld.mark(summe)}, im Fonds sind {geld.mark(f['saldo'])}.")
    turnus = quartal()
    text = (f"Modernisierung {objekt_name(wahl[0])}" if len(wahl) == 1 else f"Modernisierung von {len(wahl)} Anlagen des Schienennetzes")
    if schl is not None:
        text += f" ({wahl[0]['staat']})"
    geld.buchen(con, f["id"], geld.sonder(con, "volkswirtschaft")["id"], summe, "modernisierung", text, k, bezug=f"SV-{turnus}")
    jetzt = int(time.time())
    je = {}
    for o in wahl:
        rolle = "modernisierung" if (schl is not None or o["schl"] == "reich") else "ergaenzung"
        je[rolle] = je.get(rolle, 0) + o["mod_kosten"]
        con.execute("UPDATE sv_objekte SET stufe=3, zustand=100, modernisiert=?, geaendert=? WHERE id=?", (jetzt, jetzt, o["id"]))
        con.execute("INSERT INTO sv_modernisierungen (zeit, turnus, objekt, name, schl, zustand_vor, kosten, autor_id, autor_name, rolle) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)", (jetzt, turnus, o["id"], objekt_name(o), o["schl"], o["zustand"], o["mod_kosten"], k["id"], k["name"], rolle))
    for rolle, b in je.items():
        _konto(con, "", zahler, -b, rolle, text)
    geld.protokoll(con, k, "Modernisierung", f"{text}: {geld.mark(summe)} aus dem {FONDS_NAME}")
    con.commit()
    _CACHE.clear()
    return len(wahl), summe


def vorschlag(objs, betrag):
    """Anlagen zum Modernisieren bis zum Betrag: zuerst unbenutzbare, dann marode, wichtige Klassen vorn."""
    kand = sorted((o for o in objs if o["mod_kosten"] > 0), key=lambda o: (o["zustand"], RANG.get(_art(o), 9), -o["wert"]))
    out, summe = [], 0
    for o in kand:
        if summe + o["mod_kosten"] > betrag:
            continue
        out.append(o)
        summe += o["mod_kosten"]
    return out, summe


# ---------------------------------------------------------------- Beiträge, Bewertung, Prognose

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
    """Beiträge und Bedarf für einen Haushalt `liste` (ohne zu buchen): {zeilen: [{schl, name, beitrag, bedarf (je Monat = Instandhaltung/3),
    deckung, verhaeltnis (zum Schnitt der Teilstaaten), guthaben, netz, verfall=0}], beitrag, bedarf, deckung, wirksamkeit, referenz}."""
    s = s or einstellungen(con)
    objs = objs if objs is not None else objekte(con, s)
    je = nach_staat(objs)
    bt = beitraege(liste)
    gh = guthaben(con)
    zeilen = []
    for schl, (name, b) in bt.items():
        os_ = je.get(schl, [])
        bedarf = sum(o["instandhaltung"] for o in os_) // 3
        zeilen.append({"schl": schl, "name": "Reichsunmittelbare Territorien (Reichsetat)" if schl == "reich" else name, "beitrag": b, "bedarf": bedarf,
                       "deckung": (b / bedarf) if bedarf else None, "guthaben": gh.get(schl, 0), "netz": netzindex(os_),
                       "km": sum(o.get("km", 0) for o in os_), "verfall": 0.0})
    ts = [z for z in zeilen if z["schl"] != "reich" and z["bedarf"] > 0]
    ref = (sum(z["beitrag"] for z in ts) / sum(z["bedarf"] for z in ts)) if ts and sum(z["bedarf"] for z in ts) else None
    for z in zeilen:
        z["verhaeltnis"] = (z["beitrag"] / z["bedarf"] / ref) if (ref and z["bedarf"] > 0) else None
    gb, gd = sum(z["beitrag"] for z in zeilen), sum(z["bedarf"] for z in zeilen)
    deckung = gb / gd if gd else 1.0
    return {"zeilen": sorted(zeilen, key=lambda z: (z["schl"] != "reich", z["name"])), "beitrag": gb, "bedarf": gd, "deckung": deckung,
            "wirksamkeit": min(1.0, max(0.4, deckung)), "referenz": ref}


def _verteilen(eigene, geld_da):
    """Instandhaltung nach Wichtigkeit, solange das Geld reicht: (bezahlt, [Anlagen, die sinken])."""
    bez, sinken = 0, []
    for o in sorted((o for o in eigene if o["zustand"] > 0), key=lambda o: (RANG.get(_art(o), 9), -o["wert"])):
        if bez + o["instandhaltung"] <= geld_da:
            bez += o["instandhaltung"]
        else:
            sinken.append(o)
    return bez, sinken


GRUPPEN_PLAN = [("hs", "Schnellfahrstrecken"), ("haupt", "Hauptstrecken"), ("gueter", "Güterstrecken"), ("neben", "Nebenstrecken"),
                ("anker", "Personenbahnhöfe"), ("umschlag", "Güterbahnhöfe")]


def plan_lesen(con, turnus, schl):
    r = con.execute("SELECT * FROM sv_plan WHERE turnus=? AND schl=?", (turnus, schl)).fetchone()
    if not r:
        return None
    return {"ausgesetzt": bool(r["ausgesetzt"]), "gruppen": set(json.loads(r["gruppen"])), "objekte": set(json.loads(r["objekte"])),
            "von": r["von_name"], "zeit": r["zeit"]}


def plaene(con, turnus):
    return {r["schl"]: plan_lesen(con, turnus, r["schl"]) for r in con.execute("SELECT schl FROM sv_plan WHERE turnus=?", (turnus,))}


def plan_setzen(con, k, turnus, schl, ausgesetzt, gruppen=(), objekte=()):
    gruppen = sorted(g for g in set(gruppen) if g in dict(GRUPPEN_PLAN))
    con.execute("INSERT OR REPLACE INTO sv_plan (turnus, schl, ausgesetzt, gruppen, objekte, von_id, von_name, zeit) VALUES (?,?,?,?,?,?,?,?)",
                (turnus, schl, 1 if ausgesetzt else 0, json.dumps(gruppen), json.dumps(sorted(set(objekte))), k["id"], k["name"], int(time.time())))
    geld.protokoll(con, k, "Instandhaltung", f"{quartal_text(turnus)}, {schl}: " + (f"ausgesetzt, Ausnahmen {', '.join(gruppen) or '–'} + {len(set(objekte))} Anlagen"
                                                                                  if ausgesetzt else "automatisch"))
    con.commit()


def plan_loeschen(con, k, turnus, schl):
    con.execute("DELETE FROM sv_plan WHERE turnus=? AND schl=?", (turnus, schl))
    geld.protokoll(con, k, "Instandhaltung", f"{quartal_text(turnus)}, {schl}: Plan aufgehoben (automatisch)")
    con.commit()


def ausnahme(o, plan):
    return _art(o) in plan["gruppen"] or o["id"] in plan["objekte"]


def anwenden(eigene, geld_da, plan):
    """(bezahlt, [Anlagen, die sinken]) mit Plan: ausgesetzt = nur Ausnahmen werden (nach Wichtigkeit, solange das Geld reicht) instand gehalten."""
    if not plan or not plan["ausgesetzt"]:
        return _verteilen(eigene, geld_da)
    kand = [o for o in eigene if ausnahme(o, plan)]
    bez, sinken = _verteilen(kand, geld_da)
    return bez, sinken + [o for o in eigene if o["zustand"] > 0 and not ausnahme(o, plan)]


def prognose(con, objs, liste, schl):
    """Nächste Prüfung im Haushalt schl nach dem geltenden Haushalt: {periode, turnus, monate, bedarf, guthaben, zufluss, verfuegbar, gedeckt, plan,
    bezahlt, sinken (mit Plan), sinken_ohne (ohne Plan), sinken_wert}. Bis dahin fließt der Transportetat noch `monate` Mal in sein Guthaben."""
    import etatplan
    p = naechste_instandhaltung(con)
    q = quartal_von(p)
    n = int(p[5:7]) - int(etatplan.naechster_lauf(con)[5:7]) + 1
    n = n if n > 0 else n + 12
    b = beitraege(liste).get(schl, ("", 0))[1]
    gh = guthaben(con, schl)
    eigene = [o for o in objs if o["schl"] == schl]
    verf = gh + n * b
    bedarf = sum(o["instandhaltung"] for o in eigene)
    pl = plan_lesen(con, q, schl)
    bez, sinken = anwenden(eigene, verf, pl)
    _, ohne = _verteilen(eigene, verf)
    return {"periode": p, "turnus": q, "monate": n, "bedarf": bedarf, "guthaben": gh, "zufluss": n * b, "beitrag": b, "verfuegbar": verf,
            "gedeckt": verf >= bedarf, "plan": pl, "bezahlt": bez, "sinken": sinken, "sinken_ohne": ohne, "sinken_wert": sum(o["wert"] for o in sinken)}


def pruefung(con, objs, liste):
    """Die drei Prüfungen vor dem nächsten Turnus: Fonds gesamt, Haushalte einzeln. {periode, turnus, einzahlung_q, bedarf_q, deckung, je: {schl: prognose}}."""
    je = {schl: prognose(con, objs, liste, schl) for schl in nach_staat(objs)}
    bt = beitraege(liste)
    ein = 3 * sum(b for _, b in bt.values())
    bed = sum(p["bedarf"] for p in je.values())
    p0 = next(iter(je.values()), None)
    return {"periode": p0["periode"] if p0 else naechste_instandhaltung(con), "turnus": p0["turnus"] if p0 else "", "einzahlung_q": ein, "bedarf_q": bed,
            "deckung": ein / bed if bed else None, "je": je}


# ---------------------------------------------------------------- Monatslauf (aus aufkommen.ausfuehren)

def instandhaltung_lauf(con, periode, objs, s, k):
    """Instandhaltung des Quartals: je Haushalt aus seinem Guthaben, sonst sinken Anlagen um eine Stufe. Gibt (Bedarf, bezahlt, gesunken) zurück."""
    q = quartal_von(periode)
    f = fonds(con)
    vw = geld.sonder(con, "volkswirtschaft")
    jetzt = int(time.time())
    summe_b = summe_p = summe_s = 0
    for schl, eigene in nach_staat(objs).items():
        if con.execute("SELECT 1 FROM sv_instandhaltung WHERE turnus=? AND schl=?", (q, schl)).fetchone():
            continue
        gh = max(0, guthaben(con, schl))
        bedarf = sum(o["instandhaltung"] for o in eigene)
        n_anl = sum(1 for o in eigene if o["zustand"] > 0)
        bez, sinken = anwenden(eigene, gh, plan_lesen(con, q, schl))
        name = "Reichsunmittelbare Territorien" if schl == "reich" else eigene[0]["staat"]
        if bez > 0:
            geld.buchen(con, f["id"], vw["id"], bez, "unterhalt_verkehr", f"Instandhaltung {quartal_text(q)}: {name}", k, bezug=f"SV-{q}")
            _konto(con, periode, schl, -bez, "instandhaltung", f"Instandhaltung {quartal_text(q)}")
        for o in sinken:
            o["zustand"] -= 1
            o["stufe"] = STUFE_SCHL[o["zustand"]]
            con.execute("UPDATE sv_objekte SET stufe=?, zustand=?, geaendert=? WHERE id=?", (o["zustand"], PUNKTE[o["zustand"]], jetzt, o["id"]))
        con.execute("INSERT INTO sv_instandhaltung (turnus, schl, periode, bedarf, bezahlt, guthaben_vor, anlagen, gesunken, zeit) VALUES (?,?,?,?,?,?,?,?,?)",
                    (q, schl, periode, bedarf, bez, gh, n_anl, len(sinken), jetzt))
        summe_b += bedarf
        summe_p += bez
        summe_s += len(sinken)
    return summe_b, summe_p, summe_s


def monatslauf(con, periode, liste, k):
    """Einmal je Haushaltsmonat: Zufluss in den Fonds (Guthaben je Haushalt); in März, Juni, September, Dezember die Instandhaltung."""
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
            _konto(con, periode, z["schl"], z["beitrag"], "beitrag", f"Transportetat {monat}")
            zufluss += z["beitrag"]
    vor = netzindex(objs)
    ih_b = ih_p = ih_s = 0
    if ist_instandhaltung(periode):
        ih_b, ih_p, ih_s = instandhaltung_lauf(con, periode, objs, s, k)
    je = nach_staat(objs)
    bez_je = {r[0]: int(r[1]) for r in con.execute("SELECT schl, bezahlt FROM sv_instandhaltung WHERE periode=?", (periode,))}
    for z in bew["zeilen"]:
        con.execute("INSERT OR REPLACE INTO sv_beitraege (periode, schl, name, beitrag, bedarf, verhaeltnis, verfall, netz, unterhalt) VALUES (?,?,?,?,?,?,?,?,?)",
                    (periode, z["schl"], z["name"], z["beitrag"], z["bedarf"], z["verhaeltnis"], 0, netzindex(je.get(z["schl"], [])), bez_je.get(z["schl"], 0)))
    con.execute("INSERT INTO sv_laeufe (periode, zeit, zufluss, unterhalt_soll, unterhalt_bezahlt, bedarf, deckung, wirksamkeit, fonds_nach, turnus, rueckstand, "
                "netz_vor, netz_nach, autor_name) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (periode, int(time.time()), zufluss, ih_b, ih_p, bew["bedarf"], bew["deckung"], bew["wirksamkeit"], fonds(con)["saldo"],
                 quartal_von(periode) if ist_instandhaltung(periode) else "", ih_s, vor, netzindex(objs), k["name"] if k else "System"))
    geld.protokoll(con, k, "Transportwesen", f"{monat}: Zufluss {geld.mark(zufluss)}"
                   + (f", Instandhaltung {geld.mark(ih_p)} von {geld.mark(ih_b)}, {ih_s} Anlagen eine Stufe gesunken" if ist_instandhaltung(periode) else ""))
    _CACHE.clear()
    return True


# ---------------------------------------------------------------- Investitionen je Teilstaat (Verhältnismäßigkeit von Ergänzungen)

GRENZE_SCHNITT = 1.15    # bis 115 % des Schnitts: verhältnismäßig
GRENZE_HOCH = 1.5        # über 150 %: unverhältnismäßig


def investitionen(con, s=None, objs=None, liste=None):
    """{schl: {name, eingezahlt, unterhalt (bezahlte Instandhaltung), anspruch, eigene (Modernisierungen aus eigenem Guthaben), ergaenzung,
    rueckfluss, quote, netz, guthaben, prognose}, '_schnitt': Quote aller Teilstaaten, '_prognose': bool}.
    Anspruch = Bedarf seines Netzes (Instandhaltung/3 je Monat), Rückfluss = Anspruch + Ergänzungen der Reichsbehörde.
    Seit Beginn der Monatsläufe; vor dem ersten Lauf: ein Monat nach dem geltenden Haushalt (Prognose)."""
    s = s or einstellungen(con)
    objs = objs if objs is not None else objekte(con, s)
    je = nach_staat(objs)
    mod = {}
    for r in con.execute("SELECT schl, rolle, SUM(kosten) FROM sv_modernisierungen GROUP BY schl, rolle"):
        mod.setdefault(r[0], {})[r[1]] = int(r[2])
    gh = guthaben(con)
    out = {}
    prog = not con.execute("SELECT 1 FROM sv_laeufe LIMIT 1").fetchone()
    if prog:
        import aufkommen
        bew = bewertung(con, liste if liste is not None else aufkommen.berechnen(con), s, objs)
        for z in bew["zeilen"]:
            out[z["schl"]] = {"name": z["name"], "eingezahlt": z["beitrag"], "unterhalt": 0, "anspruch": z["bedarf"], "monate": 1}
    else:
        for r in con.execute("SELECT schl, MAX(name), SUM(beitrag), SUM(unterhalt), COUNT(*), SUM(bedarf) FROM sv_beitraege GROUP BY schl"):
            out[r[0]] = {"name": r[1], "eingezahlt": int(r[2]), "unterhalt": int(r[3]), "monate": r[4], "anspruch": int(r[5])}
    for schl, x in out.items():
        x["eigene"] = x["pflicht"] = mod.get(schl, {}).get("modernisierung", 0) + mod.get(schl, {}).get("pflicht", 0)
        x["ergaenzung"] = mod.get(schl, {}).get("ergaenzung", 0)
        x["rueckfluss"] = x["anspruch"] + x["ergaenzung"]
        x["quote"] = x["rueckfluss"] / x["eingezahlt"] if x["eingezahlt"] > 0 else None
        x["netz"] = netzindex(je.get(schl, []))
        x["guthaben"] = gh.get(schl, 0)
        x["verfall"] = 0.0
        x["prognose"] = prog
    ts = [x for schl, x in out.items() if schl != "reich" and x["eingezahlt"] > 0]
    schnitt = sum(x["rueckfluss"] for x in ts) / sum(x["eingezahlt"] for x in ts) if ts else None
    out["_schnitt"] = schnitt
    out["_prognose"] = prog
    return out


def verhaeltnis(inv, schl, betrag):
    """Bewertung einer Ergänzung von `betrag` Heller im Haushalt schl: {quote_vor, quote_nach, schnitt, rel, stufe (ok/hoch/zu_hoch/reich/unbekannt), text}."""
    x = inv.get(schl)
    schnitt = inv.get("_schnitt")
    if schl == "reich":
        return {"stufe": "reich", "text": "Reichsunmittelbare Territorien: Das Reich trägt sein Netz selbst."}
    if not x or not x["eingezahlt"] or not schnitt:
        return {"stufe": "unbekannt", "text": "Noch keine Einzahlungen dieses Teilstaats bekannt – die Verhältnismäßigkeit lässt sich nicht beurteilen."}
    vor = x["rueckfluss"] / x["eingezahlt"]
    nach = (x["rueckfluss"] + betrag) / x["eingezahlt"]
    rel = nach / schnitt
    st = "ok" if rel <= GRENZE_SCHNITT else "hoch" if rel <= GRENZE_HOCH else "zu_hoch"
    z2 = lambda v: f"{v:.2f}".replace(".", ",")
    text = (f"Je eingezahlter Krone flössen {z2(nach)} Kr zurück in den Teilstaat (bisher {z2(vor)} Kr, Schnitt der Teilstaaten {z2(schnitt)} Kr) – "
            f"{round(rel * 100)} % des Schnitts. " + {"ok": "Verhältnismäßig.", "hoch": "Über dem Schnitt: Die anderen Teilstaaten zahlen spürbar mit.",
                                                      "zu_hoch": "Unverhältnismäßig: Der Teilstaat bekäme deutlich mehr, als er einzahlt."}[st])
    if x.get("netz") is not None and x["netz"] < 35:
        text += " Sein Netz ist in schlechtem Zustand; eine Ergänzung kann trotzdem geboten sein."
    return {"quote_vor": vor, "quote_nach": nach, "schnitt": schnitt, "rel": rel, "stufe": st, "text": text}


# ---------------------------------------------------------------- Wirkung auf die Entwicklung (entwicklung.entwickeln)

_CACHE = {}

WIRK = [   # (Gruppe, Hebel bzw. Indikator, Präfix der Sätze, Titel)
    ("strecke", "kopf_pct", "s_kopf", "Schienennetz: Wirtschaft"),
    ("strecke", "zuf_pt", "s_zuf", "Schienennetz: Zufriedenheit"),
    ("strecke", "industrie", "s_ind", "Schienennetz: Industrie"),
    ("strecke", "transport", "s_trans", "Schienennetz: Transportniveau"),
    ("anker", "zuf_pt", "p_zuf", "Personenbahnhöfe: Zufriedenheit"),
    ("umschlag", "kopf_pct", "g_kopf", "Güterbahnhöfe: Wirtschaft"),
    ("umschlag", "industrie", "g_ind", "Güterbahnhöfe: Industrie"),
]
EINHEIT = {"kopf_pct": "% BIP pro Kopf", "zuf_pt": "Punkte Zufriedenheit", "industrie": "Punkte Industrieniveau", "transport": "Punkte Transportniveau"}


def wirkungen_liste(a, s):
    """[(Gruppe, Hebel, Wert, Titel, Anteile-Text)] aus den Anteilen eines Haushalts (anteile())."""
    out = []
    for g, hebel, pre, titel in WIRK:
        x = a.get(g)
        if not x or not x["_wert"]:
            continue
        w = sum(float(s.get(f"{pre}_{st}", 0)) * x[st] for st in ("modern", "marode", "unbenutzbar"))
        if abs(w) < 0.005:
            continue
        teile = ", ".join(f"{round(x[st] * 100)} % {n.lower()}" for _, st, n, _ in STUFEN if st != "gemaessigt" and x[st] >= 0.005)
        out.append((g, hebel, round(w, 2), titel, teile))
    return out


def bedarf_je(con):
    """{schl: Instandhaltung je Monat (Heller)} – Richtwert des Transportwesens in der Etatplanung (aufkommen._berechnen), 60 s zwischengespeichert."""
    c = _CACHE.get("bedarf")
    if c and time.time() - c[0] < 60:
        return c[1]
    out = {}
    try:
        for o in objekte(con):
            out[o["schl"]] = out.get(o["schl"], 0) + o["instandhaltung"]
    except Exception:
        log.exception("Schienennetz: Bedarf nicht berechenbar")
    out = {k: v // 3 for k, v in out.items()}
    _CACHE["bedarf"] = (time.time(), out)
    return out


def _lage(con):
    """{schl: anteile(...)} und letzte Wirksamkeit, 60 s zwischengespeichert (entwicklung rechnet bei jedem Seitenaufruf)."""
    c = _CACHE.get("lage")
    if c and time.time() - c[0] < 60:
        return c[1]
    s = einstellungen(con)
    objs = objekte(con, s)
    je = {schl: anteile(l) for schl, l in nach_staat(objs).items()}
    r = con.execute("SELECT wirksamkeit, deckung FROM sv_laeufe ORDER BY periode DESC LIMIT 1").fetchone()
    lage = {"anteile": je, "wirksamkeit": float(r["wirksamkeit"]) if r else 1.0, "deckung": float(r["deckung"]) if r else None, "s": s}
    _CACHE["lage"] = (time.time(), lage)
    return lage


def wirkungen_fuer(con, schl, periode=None):
    """(Effekte, Verschiebungen) wie energie.wirkungen_fuer: Stufen der Strecken und Bahnhöfe des Haushalts, Wirksamkeit im ganzen Reich.
    BIP pro Kopf und Zufriedenheit als Effekte, Industrie- und Transportniveau als Verschiebung ihres Zielwerts."""
    try:
        lage = _lage(con)
    except Exception:
        log.exception("Schienennetz: Lage nicht berechenbar")
        return [], {}
    s = lage["s"]
    effekte, shift = [], {}
    a = lage["anteile"].get(schl)
    if a:
        for g, hebel, w, titel, teile in wirkungen_liste(a, s):
            if hebel in ("industrie", "transport"):
                shift[hebel] = shift.get(hebel, 0.0) + w
            else:
                effekte.append({"hebel": hebel, "wert": w, "titel": titel, "modul": "transport", "text": f"{GRUPPEN[g]}: {teile}"})
    w = lage["wirksamkeit"]
    if w < 0.999:
        shift["transport"] = shift.get("transport", 0.0) - float(s["wirk_max"]) * (1 - w)
        effekte.append({"hebel": "kopf_pct", "wert": -round(3.0 * (1 - w), 2), "titel": "Zu wenig Geld für die Verkehrswege", "modul": "transport",
                        "text": f"Das Reich deckt nur {round((lage['deckung'] if lage['deckung'] is not None else w) * 100)} % des Bedarfs seiner Verkehrswege: "
                                f"Das Transportwesen wirkt überall schwächer"})
    return effekte, shift


def registrieren(app):
    einrichten(app["db"])
