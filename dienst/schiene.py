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
- Modernisierungspflicht JE TEILSTAAT (seit 16.12.2026, sv_turnus_ts): Jedes Kalenderquartal ab start_turnus muss jeder Teilstaat Anlagen seines
  eigenen Netzes im Wert von pflicht % modernisieren. Er löst das selbst aus (Mein Teilstaat → Land → Verkehr, Befugnis „verkehr“), bezahlt wird aus dem
  Fonds – höchstens bis zur offenen Pflicht (eine Auswahl darf sie um eine Anlage überschreiten). Nicht erfüllte Pflicht kommt auf das nächste Quartal oben
  drauf; solange ein Rückstand besteht, verfällt das Netz DIESES Teilstaats zusätzlich (+ verfall_rueckstand × Rückstand ÷ Quartalspflicht, höchstens einmal).
  Die Pflicht der Reichsunmittelbaren Territorien („reich“) erfüllt die Reichsbehörde (Generaldirektor).
- Ergänzungen: Der Generaldirektor kann darüber hinaus in jedem Teilstaat aus dem Fonds modernisieren (sv_modernisierungen.rolle = 'ergaenzung').
  Angezeigt wird, ob das verhältnismäßig ist: Rückfluss in den Teilstaat (Anspruch aus Unterhalt und Pflicht + Ergänzungen) je eingezahlter Krone im Vergleich zum Schnitt
  aller Teilstaaten (investitionen, verhaeltnis).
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
CREATE TABLE IF NOT EXISTS sv_turnus_ts (turnus TEXT NOT NULL, schl TEXT NOT NULL, pflicht INTEGER NOT NULL, uebertrag INTEGER NOT NULL,
    eroeffnet INTEGER NOT NULL, abgeschlossen INTEGER, bezahlt INTEGER, rueckstand INTEGER, PRIMARY KEY (turnus, schl));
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
    spalten = lambda t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
    if "rolle" not in spalten("sv_modernisierungen"):   # 16.12.2026: Pflicht (Teilstaat) oder Ergänzung (Generaldirektor)
        con.execute("ALTER TABLE sv_modernisierungen ADD COLUMN rolle TEXT NOT NULL DEFAULT 'pflicht'")
    if "unterhalt" not in spalten("sv_beitraege"):     # bezahlter Unterhalt je Teilstaat und Monat
        con.execute("ALTER TABLE sv_beitraege ADD COLUMN unterhalt INTEGER NOT NULL DEFAULT 0")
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


def bezahlt_im(con, turnus, schl=None):
    """Für die Pflicht bezahlte Modernisierungen eines Quartals (ohne Ergänzungen), alle oder eines Haushalts."""
    sql = "SELECT COALESCE(SUM(kosten), 0) FROM sv_modernisierungen WHERE turnus=? AND rolle='pflicht'"
    return int(con.execute(sql + (" AND schl=?" if schl else ""), (turnus, schl) if schl else (turnus,)).fetchone()[0])


def turnus_sichern(con, s=None, objs=None, commit=True):
    """Legt das laufende Quartal je Haushalt an und schließt frühere ab (Rückstand = Pflicht + Übertrag − bezahlt → Übertrag ins nächste).
    Gibt False vor start_turnus zurück."""
    s = s or einstellungen(con)
    cur = quartal()
    if cur < s["start_turnus"]:
        return False
    if con.execute("SELECT 1 FROM sv_turnus_ts WHERE turnus=? LIMIT 1", (cur,)).fetchone():
        return True
    objs = objs if objs is not None else objekte(con, s)
    jetzt = int(time.time())
    for schl, liste in nach_staat(objs).items():
        pflicht = sum(o["pflicht"] for o in liste)
        letzte = con.execute("SELECT turnus FROM sv_turnus_ts WHERE schl=? AND turnus<? ORDER BY turnus DESC LIMIT 1", (schl, cur)).fetchone()
        uebertrag = 0
        q = letzte["turnus"] if letzte else cur
        while q < cur:
            r0 = con.execute("SELECT * FROM sv_turnus_ts WHERE turnus=? AND schl=?", (q, schl)).fetchone()
            if r0 is None:   # übersprungenes Quartal: mit voller Pflicht nachtragen
                con.execute("INSERT INTO sv_turnus_ts (turnus, schl, pflicht, uebertrag, eroeffnet) VALUES (?,?,?,?,?)", (q, schl, pflicht, uebertrag, jetzt))
                r0 = con.execute("SELECT * FROM sv_turnus_ts WHERE turnus=? AND schl=?", (q, schl)).fetchone()
            if r0["abgeschlossen"] is None:
                bez = bezahlt_im(con, q, schl)
                uebertrag = max(0, r0["pflicht"] + r0["uebertrag"] - bez)
                con.execute("UPDATE sv_turnus_ts SET abgeschlossen=?, bezahlt=?, rueckstand=? WHERE turnus=? AND schl=?", (jetzt, bez, uebertrag, q, schl))
            else:
                uebertrag = r0["rueckstand"] or 0
            q = quartal_folgend(q)
        con.execute("INSERT INTO sv_turnus_ts (turnus, schl, pflicht, uebertrag, eroeffnet) VALUES (?,?,?,?,?)", (cur, schl, pflicht, uebertrag, jetzt))
    if commit:
        con.commit()
    return True


def turnus_stand(con, s=None, objs=None, schl=None):
    """Laufendes Quartal: {turnus, text, pflicht, uebertrag, soll, bezahlt, offen, ende, aktiv, je: {schl: {…}}} – für einen Haushalt (schl) oder
    zusammen. Vor start_turnus: aktiv False, Pflicht 0."""
    s = s or einstellungen(con)
    aktiv = turnus_sichern(con, s, objs)
    q = quartal() if aktiv else s["start_turnus"]
    je = {}
    if aktiv:
        bez = {r[0]: int(r[1]) for r in con.execute("SELECT schl, SUM(kosten) FROM sv_modernisierungen WHERE turnus=? AND rolle='pflicht' GROUP BY schl", (q,))}
        for r in con.execute("SELECT * FROM sv_turnus_ts WHERE turnus=?", (q,)):
            soll = r["pflicht"] + r["uebertrag"]
            b = bez.get(r["schl"], 0)
            je[r["schl"]] = {"pflicht": r["pflicht"], "uebertrag": r["uebertrag"], "soll": soll, "bezahlt": b, "offen": max(0, soll - b)}
    if schl is not None:
        x = je.get(schl, {"pflicht": 0, "uebertrag": 0, "soll": 0, "bezahlt": 0, "offen": 0})
    else:
        x = {f: sum(v[f] for v in je.values()) for f in ("pflicht", "uebertrag", "soll", "bezahlt", "offen")}
    return dict(x, turnus=q, text=quartal_text(q), ende=quartal_ende(q), aktiv=bool(aktiv), je=je)


# ---------------------------------------------------------------- Modernisieren

def fonds(con):
    return geld.sonder(con, FONDS)


def modernisieren(con, k, ids, schl=None):
    """Setzt die Objekte auf Zustand 100 und bezahlt das aus dem Fonds (eine Buchung). Gibt (Anzahl, Kosten in Heller) zurück.
    schl gesetzt = Pflichtmodernisierung eines Teilstaats: nur eigene Objekte, höchstens bis zur offenen Pflicht des Quartals (um eine Anlage darüber).
    schl None = Reichsbehörde: in den Reichsunmittelbaren Territorien zählt es für deren Pflicht, in Teilstaaten ist es eine Ergänzung."""
    s = einstellungen(con)
    ids = list(dict.fromkeys(i for i in ids if i))
    alle = {o["id"]: o for o in objekte(con, s)}
    wahl = [alle[i] for i in ids if i in alle and alle[i]["mod_kosten"] > 0]
    if schl is not None:
        if any(o["schl"] != schl for o in wahl):
            raise geld.Fehler("Ein Teilstaat modernisiert nur sein eigenes Netz.")
    if not wahl:
        raise geld.Fehler("Nichts zu modernisieren: Die gewählten Objekte sind schon in bestem Zustand oder nicht (mehr) im Reich.")
    summe = sum(o["mod_kosten"] for o in wahl)
    if schl is not None:
        t = turnus_stand(con, s, list(alle.values()), schl)
        if not t["aktiv"]:
            raise geld.Fehler(f"Die Modernisierungspflicht beginnt mit dem {t['text']}.")
        if t["offen"] <= 0:
            raise geld.Fehler("Die Modernisierungspflicht dieses Quartals ist erfüllt. Weitere Modernisierungen kann nur die Reichsbehörde für das "
                              "Verkehrswesen als Ergänzung veranlassen.")
        if summe - max(o["mod_kosten"] for o in wahl) >= t["offen"]:
            raise geld.Fehler(f"Die Auswahl kostet {geld.mark(summe)}, offen sind nur noch {geld.mark(t['offen'])}. Aus dem Fonds wird höchstens die "
                              f"offene Pflicht bezahlt (eine Anlage darf darüber hinausgehen).")
    f = fonds(con)
    if f["saldo"] < summe:
        raise geld.Fehler(f"Der Fonds reicht nicht: Die Modernisierung kostet {geld.mark(summe)}, im Fonds sind {geld.mark(f['saldo'])}.")
    turnus = quartal()
    text = (f"Modernisierung {objekt_name(wahl[0])}" if len(wahl) == 1 else f"Modernisierung von {len(wahl)} Objekten des Schienennetzes")
    if schl is not None:
        text += f" (Pflicht {wahl[0]['staat']})"
    geld.buchen(con, f["id"], geld.sonder(con, "volkswirtschaft")["id"], summe, "modernisierung", text, k, bezug=f"SV-{turnus}")
    jetzt = int(time.time())
    for o in wahl:
        rolle = "pflicht" if (schl is not None or o["schl"] == "reich") else "ergaenzung"
        con.execute("UPDATE sv_objekte SET zustand=100, modernisiert=?, geaendert=? WHERE id=?", (jetzt, jetzt, o["id"]))
        con.execute("INSERT INTO sv_modernisierungen (zeit, turnus, objekt, name, schl, zustand_vor, kosten, autor_id, autor_name, rolle) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)", (jetzt, turnus, o["id"], objekt_name(o), o["schl"], o["zustand"], o["mod_kosten"], k["id"], k["name"], rolle))
    geld.protokoll(con, k, "Modernisierung", f"{text}: {geld.mark(summe)} aus dem {FONDS_NAME}")
    con.commit()
    _CACHE.clear()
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
    turnus_sichern(con, s, objs, commit=False)
    q = quartal()
    tr = {r["schl"]: r for r in con.execute("SELECT * FROM sv_turnus_ts WHERE turnus=?", (q,))}
    rueck = sum(r["uebertrag"] for r in tr.values())
    extra_r = {schl: float(s["verfall_rueckstand"]) * min(1.0, r["uebertrag"] / r["pflicht"]) for schl, r in tr.items() if r["pflicht"] and r["uebertrag"]}
    soll = sum(o["unterhalt"] for o in objs)
    f = fonds(con)
    bezahlt = min(soll, max(0, f["saldo"]))
    if bezahlt > 0:
        geld.buchen(con, f["id"], vw["id"], bezahlt, "unterhalt_verkehr", f"Unterhalt des Schienennetzes {monat}", k, bezug=f"SV-{periode}")
    deckung_u = bezahlt / soll if soll else 1.0
    fair = {z["schl"]: z["verfall"] for z in bew["zeilen"]}
    extra_u = float(s["verfall_unterhalt"]) * (1 - deckung_u)
    vor = netzindex(objs)
    jetzt = int(time.time())
    for o in objs:
        minus = float(s["alterung_" + _art(o)]) + extra_u + extra_r.get(o["schl"], 0.0) + fair.get(o["schl"], 0.0)
        o["zustand"] = max(0.0, round(o["zustand"] - minus, 2))
        con.execute("UPDATE sv_objekte SET zustand=?, geaendert=? WHERE id=?", (o["zustand"], jetzt, o["id"]))
    je = nach_staat(objs)
    for z in bew["zeilen"]:
        u = int(sum(o["unterhalt"] for o in je.get(z["schl"], [])) * deckung_u)   # Unterhalt, der in diesen Haushalt geflossen ist
        con.execute("INSERT OR REPLACE INTO sv_beitraege (periode, schl, name, beitrag, bedarf, verhaeltnis, verfall, netz, unterhalt) VALUES (?,?,?,?,?,?,?,?,?)",
                    (periode, z["schl"], z["name"], z["beitrag"], z["bedarf"], z["verhaeltnis"], z["verfall"], netzindex(je.get(z["schl"], [])), u))
    con.execute("INSERT INTO sv_laeufe (periode, zeit, zufluss, unterhalt_soll, unterhalt_bezahlt, bedarf, deckung, wirksamkeit, fonds_nach, turnus, rueckstand, "
                "netz_vor, netz_nach, autor_name) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (periode, jetzt, zufluss, soll, bezahlt, bew["bedarf"], bew["deckung"], bew["wirksamkeit"], fonds(con)["saldo"], q if tr else "",
                 rueck, vor, netzindex(objs), k["name"] if k else "System"))
    geld.protokoll(con, k, "Transportwesen", f"{monat}: Zufluss {geld.mark(zufluss)}, Unterhalt {geld.mark(bezahlt)} von {geld.mark(soll)}, "
                                             f"Deckung {round(bew['deckung'] * 100)} %")
    _CACHE.clear()
    return True


# ---------------------------------------------------------------- Investitionen je Teilstaat (Verhältnismäßigkeit von Ergänzungen)

GRENZE_SCHNITT = 1.15    # bis 115 % des Schnitts: verhältnismäßig
GRENZE_HOCH = 1.5        # über 150 %: unverhältnismäßig


def investitionen(con, s=None, objs=None, liste=None):
    """{schl: {name, eingezahlt, unterhalt, anspruch, pflicht, ergaenzung, rueckfluss, quote, netz, verfall, prognose}, '_schnitt': Quote aller Teilstaaten,
    Anspruch = Bedarf seines Netzes (Unterhalt + Pflicht/3 je Monat), Rückfluss = Anspruch + Ergänzungen der Reichsbehörde (Pflicht-Modernisierungen
    zählen über den Anspruch, damit früh erledigte Pflicht nicht als Bevorzugung erscheint),
    '_prognose': bool}. Seit Beginn der Monatsläufe; vor dem ersten Lauf: ein Monat nach dem geltenden Haushalt (Prognose)."""
    s = s or einstellungen(con)
    objs = objs if objs is not None else objekte(con, s)
    je = nach_staat(objs)
    mod = {}
    for r in con.execute("SELECT schl, rolle, SUM(kosten) FROM sv_modernisierungen GROUP BY schl, rolle"):
        mod.setdefault(r[0], {})[r[1]] = int(r[2])
    out = {}
    prognose = not con.execute("SELECT 1 FROM sv_laeufe LIMIT 1").fetchone()
    if prognose:
        import aufkommen
        bew = bewertung(con, liste if liste is not None else aufkommen.berechnen(con), s, objs)
        for z in bew["zeilen"]:
            out[z["schl"]] = {"name": z["name"], "eingezahlt": z["beitrag"], "unterhalt": sum(o["unterhalt"] for o in je.get(z["schl"], [])),
                              "anspruch": z["bedarf"], "verfall": z["verfall"], "monate": 1}
    else:
        for r in con.execute("SELECT schl, MAX(name), SUM(beitrag), SUM(unterhalt), COUNT(*), SUM(bedarf) FROM sv_beitraege GROUP BY schl"):
            out[r[0]] = {"name": r[1], "eingezahlt": int(r[2]), "unterhalt": int(r[3]), "verfall": 0.0, "monate": r[4], "anspruch": int(r[5])}
        for r in con.execute("SELECT schl, verfall FROM sv_beitraege WHERE periode=(SELECT MAX(periode) FROM sv_laeufe)"):
            if r[0] in out:
                out[r[0]]["verfall"] = float(r[1] or 0)
    for schl, x in out.items():
        x["pflicht"] = mod.get(schl, {}).get("pflicht", 0)
        x["ergaenzung"] = mod.get(schl, {}).get("ergaenzung", 0)
        # Rückfluss für die Verhältnismäßigkeit: Anspruch (Unterhalt + anteilige Pflicht, unabhängig davon, wann modernisiert wird) + Ergänzungen
        x["rueckfluss"] = x["anspruch"] + x["ergaenzung"]
        x["quote"] = x["rueckfluss"] / x["eingezahlt"] if x["eingezahlt"] > 0 else None
        x["netz"] = netzindex(je.get(schl, []))
        x["prognose"] = prognose
    ts = [x for schl, x in out.items() if schl != "reich" and x["eingezahlt"] > 0]
    schnitt = sum(x["rueckfluss"] for x in ts) / sum(x["eingezahlt"] for x in ts) if ts else None
    out["_schnitt"] = schnitt
    out["_prognose"] = prognose
    return out


def verhaeltnis(inv, schl, betrag):
    """Bewertung einer Ergänzung von `betrag` Heller im Haushalt schl: {quote_vor, quote_nach, schnitt, rel, stufe (ok/hoch/zu_hoch/reich/unbekannt), text}."""
    x = inv.get(schl)
    schnitt = inv.get("_schnitt")
    if schl == "reich":
        return {"stufe": "reich", "text": "Reichsunmittelbare Territorien: Das Reich trägt sein Netz selbst; das zählt für die Pflicht des Reiches."}
    if not x or not x["eingezahlt"] or not schnitt:
        return {"stufe": "unbekannt", "text": "Noch keine Einzahlungen dieses Teilstaats bekannt – die Verhältnismäßigkeit lässt sich nicht beurteilen."}
    vor = x["rueckfluss"] / x["eingezahlt"]
    nach = (x["rueckfluss"] + betrag) / x["eingezahlt"]
    rel = nach / schnitt
    stufe = "ok" if rel <= GRENZE_SCHNITT else "hoch" if rel <= GRENZE_HOCH else "zu_hoch"
    pz = lambda v: f"{round(v * 100)} %"
    z2 = lambda v: f"{v:.2f}".replace(".", ",")
    text = (f"Je eingezahlter Krone flössen {z2(nach)} Kr zurück in den Teilstaat (bisher {z2(vor)} Kr, Schnitt der Teilstaaten {z2(schnitt)} Kr) – "
            f"{pz(rel)} des Schnitts. " + {"ok": "Verhältnismäßig.", "hoch": "Über dem Schnitt: Die anderen Teilstaaten zahlen spürbar mit.",
                                             "zu_hoch": "Unverhältnismäßig: Der Teilstaat bekäme deutlich mehr, als er einzahlt."}[stufe])
    if x.get("verfall"):
        text += " Achtung: Der Teilstaat zahlt im Vergleich zu wenig ein (Fairness) – eine Ergänzung entlastet ihn auf Kosten der anderen."
    if x.get("netz") is not None and x["netz"] < 40:
        text += " Sein Netz ist marode; eine Ergänzung kann trotzdem geboten sein."
    return {"quote_vor": vor, "quote_nach": nach, "schnitt": schnitt, "rel": rel, "stufe": stufe, "text": text}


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
