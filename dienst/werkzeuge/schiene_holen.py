"""Lädt das Schienennetz für das Gebiet des Reiches aus OpenStreetMap (Länderauszüge von Geofabrik, gefiltert mit osmium-tool).

    python werkzeuge/schiene_holen.py <cache-ordner>          (braucht /usr/bin/osmium, apt install osmium-tool)

Je Auszug: herunterladen, nur Schienen/Bahnhöfe/Gleisfelder behalten (osmium tags-filter), die große Datei wieder löschen. Danach
alles zusammenführen und als GeoJSON-Zeilen ausgeben; daraus entstehen im Overpass-Format, das schiene_bauen.py liest:
  - rail_0_0.json   Strecken: railway=rail ohne service-Tag (keine Gleisanschlüsse, Abstellgleise), mit Geometrie
  - bhf_0_0.json    Bahnhöfe: railway=station, Mittelpunkt
  - yard_0_0.json   Rangier- und Güterbahnhöfe: railway=yard und landuse=railway mit Namen, Mittelpunkt und Umriss
  - orte_0_0.json   Städte und Orte (place=city/town) für die Namen der Streckenabschnitte
Vorhandene gefilterte Auszüge werden nicht neu geladen. Danach werkzeuge/schiene_bauen.py ausführen.
Auszüge: Länder bzw. Regionen, die Gebiete des Reiches enthalten (Stand Dezember 2026, bei neuen Gebieten AUSZUEGE ergänzen).
Daten: © OpenStreetMap-Mitwirkende (ODbL).
"""
import json
import os
import subprocess
import sys

BASIS = "https://download.geofabrik.de/"
AUSZUEGE = ["europe/germany", "europe/austria", "europe/switzerland", "europe/czech-republic", "europe/netherlands", "europe/belgium",
            "europe/luxembourg", "europe/liechtenstein", "europe/slovenia", "europe/croatia", "europe/poland", "europe/italy",
            "europe/france/alsace", "europe/france/lorraine", "europe/france/champagne-ardenne", "europe/france/franche-comte",
            "europe/france/rhone-alpes", "europe/france/provence-alpes-cote-d-azur", "europe/france/corse", "russia/kaliningrad"]
# Geofabrik drosselt zeitweise stark; dieselben Auszüge gibt es (schneller) beim Spiegel von openstreetmap.fr – dort mit anderen Namen.
SPIEGEL = "https://download.openstreetmap.fr/extracts/europe/"
SPIEGEL_NAMEN = {"austria": "austria", "switzerland": "switzerland", "czech-republic": "czech_republic", "netherlands": "netherlands",
                 "belgium": "belgium", "luxembourg": "luxembourg", "poland": "poland", "italy": "italy", "france/alsace": "france/alsace",
                 "france/lorraine": "france/lorraine", "france/champagne-ardenne": "france/champagne_ardenne", "france/franche-comte": "france/franche_comte",
                 "france/rhone-alpes": "france/rhone_alpes", "france/provence-alpes-cote-d-azur": "france/provence_alpes_cote_d_azur", "france/corse": "france/corse"}
FILTER = ["w/railway=rail", "nwr/railway=station", "nwr/railway=yard", "w/landuse=railway", "n/place=city,town"]


def lauf(*cmd):
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def holen(ordner):
    os.makedirs(ordner, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor

    def eins(a):
        name = a.replace("/", "_")
        ziel = os.path.join(ordner, name + ".schiene.pbf")
        if not os.path.exists(ziel):
            roh = os.path.join(ordner, name + ".osm.pbf")
            url = f"{SPIEGEL}{SPIEGEL_NAMEN[a[7:]]}-latest.osm.pbf" if a[7:] in SPIEGEL_NAMEN else f"{BASIS}{a}-latest.osm.pbf"
            lauf("curl", "-sSfL", "-A", "imperium-karte/1.0", "--retry", "3", "-o", roh, url)
            lauf("osmium", "tags-filter", "--overwrite", "-o", ziel + ".tmp.pbf", roh, *FILTER)
            os.replace(ziel + ".tmp.pbf", ziel)
            os.remove(roh)
        return ziel
    with ThreadPoolExecutor(4) as ex:   # vier Auszüge gleichzeitig
        teile = list(ex.map(eins, AUSZUEGE))
    # Jeden Auszug für sich ausgeben (osmium merge scheitert an Grenzobjekten, die in zwei Auszügen mit verschiedenem Stand stehen);
    # Doppelte entfernt umsetzen() über Typ und ID.
    seqs = []
    for t in teile:
        seq = t[:-4] + ".geojsonseq"
        lauf("osmium", "export", "--overwrite", "-f", "geojsonseq", "-a", "type,id", "-o", seq, t)
        seqs.append(seq)
    umsetzen(seqs, ordner)


def _mitte(geom):
    xs, ys = [], []

    def sammeln(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0])
            ys.append(c[1])
        else:
            for t in c:
                sammeln(t)
    sammeln(geom["coordinates"])
    return {"lat": (min(ys) + max(ys)) / 2, "lon": (min(xs) + max(xs)) / 2}, {"minlat": min(ys), "maxlat": max(ys), "minlon": min(xs), "maxlon": max(xs)}


def _zeilen(seqs):
    for seq in ([seqs] if isinstance(seqs, str) else seqs):
        with open(seq, encoding="utf-8") as fh:
            yield from fh


def umsetzen(seqs, ordner):
    rail, bhf, yard, orte = [], [], [], []
    gesehen = set()
    if True:
        for z in _zeilen(seqs):
            z = z.strip().lstrip("\x1e")
            if not z:
                continue
            f = json.loads(z)
            p, g = f["properties"], f["geometry"]
            typ, oid = p.pop("@type", "way"), p.pop("@id", 0)
            if (typ, oid, g["type"]) in gesehen:   # Objekt an der Grenze steht in zwei Auszügen
                continue
            gesehen.add((typ, oid, g["type"]))
            if typ == "relation":
                typ = "rel"
            if p.get("railway") == "rail" and g["type"] == "LineString" and "service" not in p:
                rail.append({"type": "way", "id": oid, "tags": p, "geometry": [{"lon": x, "lat": y} for x, y in g["coordinates"]]})
            if p.get("place") in ("city", "town") and g["type"] == "Point" and p.get("name"):
                orte.append({"n": p.get("name:de") or p["name"], "lon": g["coordinates"][0], "lat": g["coordinates"][1], "stadt": p["place"] == "city",
                             "ew": p.get("population", "")})
            if p.get("railway") == "station":
                c, _ = _mitte(g)
                bhf.append({"type": typ, "id": oid, "tags": p, "center": c})
            if p.get("railway") == "yard" or (p.get("landuse") == "railway" and p.get("name")):
                c, b = _mitte(g)
                yard.append({"type": typ, "id": oid, "tags": p, "center": c, "bounds": b})
    for art, liste in (("rail", rail), ("bhf", bhf), ("yard", yard), ("orte", orte)):
        json.dump({"elements": liste}, open(os.path.join(ordner, f"{art}_0_0.json"), "w"))
        print(art, len(liste), flush=True)


if __name__ == "__main__":
    holen(sys.argv[1])
