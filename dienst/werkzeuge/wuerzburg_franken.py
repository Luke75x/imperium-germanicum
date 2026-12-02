"""Fürstbistum Würzburg (s4) geht im Fürstentum Franken (s5) auf (einmalig, 02.12.2026).

Gebiete auf der Reichskarte, Staats- und Verteidigungskasse (je eine Buchung), Gold, Warenlager, Kraftwerke und die Werte des
laufenden Monats gehen an Franken. Buchungen und frühere Monate bleiben als Geschichte stehen. Die geleerten Konten werden als
aufgelöste Altkonten gesperrt. Sperre gegen Wiederholung: Protokoll „Würzburg an Franken übertragen“.
Aufruf: .venv/bin/python werkzeuge/wuerzburg_franken.py [DB-Pfad] [--ausfuehren]   (ohne --ausfuehren Probelauf)
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import config  # noqa: E402

ECHT = len(sys.argv) < 2 or sys.argv[1].startswith("--")
if not ECHT:
    config.DB = sys.argv[1]
import db  # noqa: E402
import geld  # noqa: E402
import gold  # noqa: E402
import karte  # noqa: E402
import karte_bild  # noqa: E402

AMT = {"id": "", "name": "Kaiserliches Schatz- und Währungsamt"}
SPERRE = "Würzburg an Franken übertragen"
ALT, NEU, PERIODE = "ts-s4", "ts-s5", "2026-12"
ZWECK = "Fürstbistum Würzburg geht im Fürstentum Franken auf"


def zeilen(con, tab, **wo):
    return con.execute(f"SELECT * FROM {tab} WHERE " + " AND ".join(f"{k}=?" for k in wo), tuple(wo.values())).fetchall()


def geld_und_gold(con):
    for praefix in ("ts-", "vt-"):
        a, n = geld.stellenkonto(con, praefix + "s4"), geld.stellenkonto(con, praefix + "s5")
        if a["saldo"]:
            v, e = (a, n) if a["saldo"] > 0 else (n, a)
            geld.buchen(con, v["id"], e["id"], abs(a["saldo"]), "umbuchung", ZWECK, AMT, bezug="WUERZBURG-FRANKEN", minus=True)
        print(f'{a["name"]} → {n["name"]}: {geld.mark(a["saldo"])}')
        # Altkonto: Art „sonder“, damit es weder als Staatskasse noch als Goldhalter erscheint
        con.execute("UPDATE gk_konten SET art='sonder', stelle=?, name=?, gesperrt=1, sperrgrund=? WHERE id=?",
                    ("aufgeloest-" + praefix + "s4", a["name"] + " (aufgelöst, jetzt Franken)", ZWECK, a["id"]))
    kg = gold.bestand(con, ALT)
    if kg:
        gold._bewegen(con, ALT, "Staatskasse Würzburg", -kg, "umbuchung", 0, AMT, ZWECK)
        gold._bewegen(con, NEU, geld.stellenkonto(con, NEU)["name"], kg, "umbuchung", 0, AMT, ZWECK)
        con.execute("DELETE FROM gr_bestand WHERE stelle=? AND ABS(kg)<0.0005", (ALT,))
    print(f"Gold: {kg:,.1f} kg")


def bestaende(con):
    for r in zeilen(con, "hd_lager", schl=ALT):
        con.execute("INSERT INTO hd_lager (schl, ware, menge) VALUES (?,?,?) ON CONFLICT(schl, ware) DO UPDATE SET menge=menge+excluded.menge",
                    (NEU, r["ware"], r["menge"]))
    for r in zeilen(con, "hd_produktion", schl=ALT, periode=PERIODE):
        con.execute("INSERT INTO hd_produktion (periode, schl, ware, menge) VALUES (?,?,?,?) "
                    "ON CONFLICT(periode, schl, ware) DO UPDATE SET menge=menge+excluded.menge", (PERIODE, NEU, r["ware"], r["menge"]))
    con.execute("DELETE FROM hd_lager WHERE schl=?", (ALT,))
    con.execute("DELETE FROM hd_produktion WHERE schl=? AND periode=?", (ALT, PERIODE))
    print("Kraftwerke:", con.execute("UPDATE en_kraftwerke SET schl=? WHERE schl=?", (NEU, ALT)).rowcount)


def monatswerte(con):
    """Werte des laufenden Monats zusammenführen, damit Franken ab sofort das gemeinsame Gebiet zeigt."""
    a, n = zeilen(con, "en_monat", schl=ALT, periode=PERIODE), zeilen(con, "en_monat", schl=NEU, periode=PERIODE)
    ga, gn = 1.0, 1.0
    if a and n:
        a, n = a[0], n[0]
        ga, gn = a["ew"], n["ew"]
        summe = {f: a[f] + n[f] for f in ("angebot", "bev", "ind", "mil", "ver", "ew")}
        quote = {f: (a[f] * a[g] + n[f] * n[g]) / ((a[g] + n[g]) or 1) for f, g in (("v_hh", "bev"), ("v_ind", "ind"), ("v_ges", "ver"))}
        mix = json.loads(n["mix"] or "{}")
        for k, v in json.loads(a["mix"] or "{}").items():
            mix[k] = mix.get(k, 0) + v
        werte = dict(summe, **quote, mix=json.dumps(mix))
        con.execute("UPDATE en_monat SET " + ", ".join(f"{k}=?" for k in werte) + " WHERE schl=? AND periode=?", (*werte.values(), NEU, PERIODE))
    anteil = ga / (ga + gn)
    for r in zeilen(con, "en_speicher", schl=ALT, periode=PERIODE):
        con.execute("UPDATE en_speicher SET anfang=anfang+?, entladung=entladung+?, ladung=ladung+?, ende=ende+? WHERE schl=? AND periode=?",
                    (r["anfang"], r["entladung"], r["ladung"], r["ende"], NEU, PERIODE))
    for r in zeilen(con, "ep_zustand", schl=ALT, periode=PERIODE):
        con.execute("UPDATE ep_zustand SET wert=ROUND(wert*?+?, 6) WHERE schl=? AND periode=? AND schluessel=?",
                    (1 - anteil, r["wert"] * anteil, NEU, PERIODE, r["schluessel"]))
    lauf = con.execute("SELECT id FROM ak_laeufe WHERE periode=?", (PERIODE,)).fetchone()["id"]
    for r in zeilen(con, "ep_zufriedenheit", schl=ALT, lauf=lauf):
        con.execute("UPDATE ep_zufriedenheit SET wert=wert*?+?, ziel=ziel*?+? WHERE schl=? AND lauf=?",
                    (1 - anteil, r["wert"] * anteil, 1 - anteil, r["ziel"] * anteil, NEU, lauf))
    for r in zeilen(con, "ep_verteilung", schl=ALT, lauf=lauf):
        con.execute("INSERT INTO ep_verteilung (lauf, schl, kategorie, betrag) VALUES (?,?,?,?) "
                    "ON CONFLICT(lauf, schl, kategorie) DO UPDATE SET betrag=betrag+excluded.betrag", (lauf, NEU, r["kategorie"], r["betrag"]))
    for r in zeilen(con, "ak_posten", staat="s4", lauf=lauf):
        felder = ("bip", "summe", "reich", "land", "ausgaben_reich", "ausgaben_land", "vert_reich", "vert_land")
        con.execute("UPDATE ak_posten SET " + ", ".join(f"{f}={f}+?" for f in felder) + " WHERE staat='s5' AND lauf=?",
                    (*[r[f] for f in felder], lauf))
    con.execute("DELETE FROM ak_posten WHERE staat='s4' AND lauf=?", (lauf,))
    for tab in ("en_monat", "en_speicher", "ep_zustand"):
        con.execute(f"DELETE FROM {tab} WHERE schl=? AND periode=?", (ALT, PERIODE))
    for tab in ("ep_zufriedenheit", "ep_verteilung"):
        con.execute(f"DELETE FROM {tab} WHERE schl=? AND lauf=?", (ALT, lauf))


def neuer_stand(con):
    stand = karte.aktuell(con)["stand"]
    gebiete = [g for g, s in stand["gebiete"].items() if s == "s4"]
    for g in gebiete:
        stand["gebiete"][g] = "s5"
    stand["staaten"] = [s for s in stand["staaten"] if s["id"] != "s4"]
    print("Gebiete an Franken:", ", ".join(gebiete))
    return karte.pruefen(stand)


async def main():
    los = "--ausfuehren" in sys.argv
    con = db.verbinden()
    con.execute("PRAGMA busy_timeout=10000")
    if con.execute("SELECT 1 FROM gk_protokoll WHERE aktion=?", (SPERRE,)).fetchone():
        sys.exit("Bereits ausgeführt.")
    vorher = geld.geldmenge(con)
    con.execute("BEGIN IMMEDIATE")
    stand = neuer_stand(con)
    geld_und_gold(con)
    bestaende(con)
    monatswerte(con)
    assert geld.geldmenge(con) == vorher, "Geldmenge verändert"
    print("Franken:", geld.mark(geld.stellenkonto(con, "ts-s5")["saldo"]), "· Verteidigung:", geld.mark(geld.stellenkonto(con, "vt-s5")["saldo"]),
          "· Gold:", f"{gold.bestand(con, NEU):,.1f} kg")
    if not los:
        con.rollback()
        print("Probelauf – nichts gespeichert.")
        return
    geld.protokoll(con, AMT, SPERRE, ZWECK + ": Gebiete, Kassen, Gold, Lager, Kraftwerke")
    if not ECHT:   # Testkopie: kein Kartenbild überschreiben
        karte_bild.neu_erzeugen = lambda *a, **kw: None
    karte.neue_version(con, stand, ZWECK, {"id": "", "name": "Reichsverwaltung"})   # schreibt fest (commit)
    if ECHT:
        await karte_bild._lauf
    print("Gespeichert.")


if __name__ == "__main__":
    asyncio.run(main())
