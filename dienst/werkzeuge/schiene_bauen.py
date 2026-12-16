"""Baut karte_daten/schiene.json (Schienennetz des Reiches) aus den Overpass-Dateien von schiene_holen.py.

    python werkzeuge/schiene_bauen.py <cache-ordner>        (braucht shapely, numpy)

Ablauf
1. Strecken: railway=rail ohne service-Tag, ohne Museums-, Industrie-, Militär- und Testbahnen. Klasse:
     hs      Schnellfahrstrecke  (highspeed=yes oder Höchstgeschwindigkeit ≥ 200 km/h)
     haupt   Hauptstrecke        (usage=main, wichtige Güterverbindungen im Mischverkehr)
     gueter  Güterstrecke        (railway:traffic_mode=freight)
     neben   Nebenstrecke        (alles Übrige, auf der Karte grau)
   Mehrgleisige Strecken sind in OSM je Gleis eine Linie: Was näher als ~40 m an einer schon übernommenen Linie gleicher oder höherer
   Klasse liegt, fällt weg. Danach werden die Linien je Klasse verbunden, vereinfacht (≈ 80 m), an den Grenzen der Teilstaaten
   (Kartenstand beim Bauen) geschnitten und in Abschnitte von höchstens ABSCHNITT_KM geteilt. Jeder Abschnitt merkt sich das
   NUTS-3-Gebiet seiner Mitte (g): Ändert sich die Reichskarte, wandert er mit seinem Gebiet in den neuen Teilstaat.
2. Ankerbahnhöfe: railway=station an einer Schnellfahr- oder Hauptstrecke, die ein Hauptbahnhof ist (Name: Hauptbahnhof/Hbf/HB,
   Centrale, Centraal, hlavní nádraží, Główny …, DB-Bahnhofskategorie 1–2) oder ein Knoten, an dem sich mindestens drei
   Schnellfahr-/Hauptstrecken treffen.
3. Umschlagbahnhöfe: railway=yard bzw. landuse=railway, deren Name auf Rangier-/Güterbahnhof oder Umschlagterminal deutet, oder
   große Gleisfelder (Umriss ≥ GROSS_KM2).
Koordinaten wie die Reichskarte (Web-Mercator, Weltbreite 40000). Daten: © OpenStreetMap-Mitwirkende (ODbL).
"""
import glob
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import linemerge, substring, unary_union

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
W = 40000
ABSCHNITT_KM = 45
GROSS_KM2 = 0.35
KLASSEN = ["hs", "haupt", "gueter", "neben"]
RANG = {k: i for i, k in enumerate(KLASSEN)}
NICHT = {"industrial", "military", "tourism", "test", "scientific"}


def merc(lon, lat):
    lat = max(-85.0, min(85.0, lat))
    return ((lon + 180) / 360 * W, (0.5 - math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / (2 * math.pi)) * W)


def km_je_einheit(y):
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / W))))
    return 40075.0 / W * math.cos(math.radians(lat))


def laenge_km(g):
    if g.is_empty:
        return 0.0
    return g.length * km_je_einheit(g.centroid.y)


def ringe(d):
    out = []
    for teil in re.split(r"(?=M)", d):
        z = [float(v) for v in re.findall(r"-?\d+\.?\d*", teil)]
        if len(z) >= 6:
            out.append(list(zip(z[0::2], z[1::2])))
    return out


def polygon(d):
    poly = None
    for r in ringe(d):
        p = Polygon(r).buffer(0)
        if p.is_empty:
            continue
        if poly is None:
            poly = p
        elif poly.contains(p.representative_point()) and poly.area > p.area:
            poly = poly.difference(p)
        else:
            poly = poly.union(p)
    return poly


def klasse(t):
    usage = t.get("usage", "")
    try:
        vmax = max(int(x) for x in re.findall(r"\d+", t.get("maxspeed", "") or "0"))
    except ValueError:
        vmax = 0
    if t.get("highspeed") == "yes" or vmax >= 200:
        return "hs"
    if t.get("railway:traffic_mode") == "freight":
        return "gueter"
    if "main" in usage:
        return "haupt"
    return "neben"


def lesen(ordner, art):
    for f in sorted(glob.glob(os.path.join(ordner, f"{art}_*.json"))):
        for e in json.load(open(f)).get("elements", []):
            yield e


def strecken_lesen(ordner):
    gesehen, out = set(), []
    for e in lesen(ordner, "rail"):
        if e["type"] != "way" or e["id"] in gesehen or not e.get("geometry"):
            continue
        gesehen.add(e["id"])
        t = e.get("tags", {})
        if t.get("usage") in NICHT or t.get("railway:preserved") == "yes" or t.get("gauge", "1435") in ("600", "750", "760", "900", "1000"):
            continue
        pts = [merc(p["lon"], p["lat"]) for p in e["geometry"] if p]
        if len(pts) < 2:
            continue
        out.append((klasse(t), LineString(pts), t.get("name", ""), t.get("ref", "")))
    return out


def entdoppeln(linien):
    """Parallele Gleise derselben Strecke: Teile, die in einem schmalen Streifen um schon übernommene Linien gleicher/höherer Klasse liegen, fallen weg."""
    linien.sort(key=lambda x: (RANG[x[0]], -x[1].length))
    ok, puffer = [], []
    baum, n_baum = None, 0
    for kl, g, name, ref in linien:
        if len(puffer) - n_baum > 400 or baum is None:
            baum, n_baum = (STRtree(puffer) if puffer else None), len(puffer)
        rest = g
        if baum is not None:
            nahe = [puffer[i] for i in baum.query(g)]
            nahe += puffer[n_baum:]
            nahe = [p for p in nahe if p.intersects(g)]
            if nahe:
                rest = g.difference(unary_union(nahe))
        else:
            nahe = [p for p in puffer if p.intersects(g)]
            if nahe:
                rest = g.difference(unary_union(nahe))
        teile = [x for x in getattr(rest, "geoms", [rest]) if x.geom_type == "LineString" and laenge_km(x) > 0.3]
        for x in teile:
            ok.append((kl, x, name, ref))
        if teile:
            tol = 0.04 / km_je_einheit(g.centroid.y)   # ≈ 40 m
            puffer.append(g.buffer(tol, cap_style="flat"))
    return ok


def teilstaaten(geo, stand):
    polys = {}
    for g, sid in stand["gebiete"].items():
        p = polygon(geo["gebiete"][g]["d"])
        if p is not None:
            polys.setdefault(sid, []).append((g, p))
    return polys


def orte_baum(ordner, geo_fein, geo):
    """Orte für die Namen: Städte und Orte aus OpenStreetMap (orte_0_0.json von schiene_holen.py), sonst die Orte der Reichskarte."""
    orte = []
    pfad = os.path.join(ordner, "orte_0_0.json")
    if os.path.exists(pfad):
        for o in json.load(open(pfad, encoding="utf-8"))["elements"]:
            x, y = merc(o["lon"], o["lat"])
            orte.append((o["n"], x, y, 0.6 if o.get("stadt") else 1.0))
    if not orte:
        orte = [(o[0], o[1], o[2], 0.6 if (len(o) > 4 and o[4] <= 2) else 1.0) for o in geo_fein.get("orte", []) + geo.get("orte", [])]
    pts = [Point(x, y) for _, x, y, _ in orte]
    return orte, STRtree(pts), pts


def ort_bei(baum_o, x, y, ausser=None):
    """Nächster Ort (Städte bevorzugt: ihr Abstand zählt × 0,6) im Umkreis von 15 km, sonst der nächste überhaupt bis 60 km."""
    orte, baum, pts = baum_o
    p = Point(x, y)
    k = km_je_einheit(y)
    kand = [j for j in baum.query(p.buffer(15 / k)) if orte[j][0] != ausser]
    if kand:
        return orte[min(kand, key=lambda j: pts[j].distance(p) * orte[j][3])][0]
    kand = [j for j in baum.query(p.buffer(60 / k)) if orte[j][0] != ausser]
    return orte[min(kand, key=lambda j: pts[j].distance(p))][0] if kand else ""


def sid_kurz(*teile):
    return hashlib.sha1("|".join(map(str, teile)).encode()).hexdigest()[:10]


def _pfad(geoms):
    teile = []
    for g in geoms:
        c = np.round(np.asarray(g.coords), 1)
        teile.append("M" + "L".join(f"{x:g} {y:g}" for x, y in c))
    return "".join(teile)


LANG_KM = 6.0      # zusammenhängende Stücke ab dieser Länge bilden eigene Abschnitte; kürzere hängen am nächsten Abschnitt (bis ANHANG_KM entfernt)
ANHANG_KM = 2.5


EXONYME = {"Roma": "Rom", "Napoli": "Neapel", "Milano": "Mailand", "Firenze": "Florenz", "Torino": "Turin", "Venezia": "Venedig", "Genova": "Genua",
           "Strasbourg": "Straßburg", "Strasbourg-Ville": "Straßburg", "Saint-Louis": "Saint-Louis", "Praha": "Prag", "Warszawa": "Warschau",
           "Kraków": "Krakau", "Wrocław": "Breslau", "Gdańsk": "Danzig", "Poznań": "Posen", "Bruxelles": "Brüssel", "Brussel": "Brüssel",
           "Liège": "Lüttich", "Luik": "Lüttich", "Antwerpen": "Antwerpen", "Wien": "Wien", "Ljubljana": "Laibach", "Bozen": "Bozen", "Bolzano": "Bozen"}


SCHWACH = re.compile(r"(tunnel|tunel|galleria|brücke|brug|viadu|viaduc|kurve|raccord|interconnessione|binario|verbindung|einführung|bypass|"
                     r"\bponte\b|^\d+$|^TAV$|alta velocità|alta capacità|^LGV \d+$|^HSL \d+$|^\d+ \w+$|abzweig|überwerfung|spange|anbindung)", re.I)


def _exonym(teil):
    w = teil.split()
    return " ".join(EXONYME.get(x, x) for x in w)


def hs_name(roh):
    """Streckenname aus OSM aufbereiten: „Schnellfahrstrecke Köln-Rhein/Main“ → „Köln – Rhein/Main“, „Ligne de Paris à Strasbourg (LGV)“ → „Paris – Straßburg“.
    Bindestriche in Ortsnamen (Combs-la-Ville, Wanne-Eickel) bleiben; ein einzelner Bindestrich zwischen zwei Namen wird zum Gedankenstrich."""
    n = re.sub(r"\s*\([^)]*\)\s*", " ", roh).strip()
    voll = n
    for _ in range(3):   # „Ferrovia Direttissima …“: mehrere Vorsätze
        n = re.sub(r"^(Schnellfahrstrecke|Neubaustrecke|Ausbau- und Neubaustrecke|Ausbaustrecke|SFS|NBS|ABS|Ferrovia|Linea|Lignes?|LGV|HSL|"
                   r"Hogesnelheidslijn|Vysokorychlostní trať|Linia kolejowa nr \d+|Direttissima|DB)\s+", "", n, flags=re.I).strip()
    n = re.sub(r"\s+(AV/AC|AV|LGV|Direttissima)$", "", n).strip()
    if n[:1].islower() and not n.startswith("de "):   # „Linea a Monte del Vesuvio“: Vorsatz gehört zum Namen
        n = voll
    m = re.match(r"^de (.+?) à (.+)$", n)
    if m:
        teile = [m.group(1), m.group(2)]
    elif re.search(r"\s[–—-]\s|[–—]", n):
        teile = [t.strip() for t in re.split(r"\s*[–—]\s*|\s+-\s+", n) if t.strip()]
    elif n.count("-") == 1 and not re.search(r"-\w+er Bahn$", n) and re.fullmatch(r"[A-ZÄÖÜ][^\s-]*(\s\S+)?-[A-ZÄÖÜ][^-]*", n) and not n.split("-")[0].isupper():
        teile = n.split("-")
    elif len(n.split()) == 2 and all(w in EXONYME for w in n.split()):   # „Firenze Roma“
        teile = n.split()
    else:
        teile = [n]
    return " – ".join(_exonym(t) for t in teile) if teile and teile[0] else roh


def _schluessel(name):
    """Gleiche Strecke trotz anderer Reihenfolge: „Hamburg – Hannover“ = „Hannover – Hamburg“."""
    return "|".join(sorted(t.lower() for t in name.split(" – ")))


def schnellfahrstrecken(linien, staat_poly, sb, sb_keys, gebiet_von, baum_o):
    """Schnellfahrstrecken als ganze Linien: je Linie und Teilstaat EIN Objekt (die Pflicht trägt der Teilstaat).
    Linie = Streckennummer (ref), sonst der aufbereitete Streckenname; Tunnel, Brücken, Kurven und Verbindungen mit eigenem Namen zählen als unbenannt.
    Anzeigename: der längste Name der Linie (auch von Nicht-Schnellfahr-Abschnitten derselben Nummer), sonst „Stadt – Stadt“ nach den Enden.
    Unbenannte Stücke hängen an der nächsten Linie im selben Teilstaat (bis ANHANG_KM)."""
    from collections import Counter, defaultdict
    gut = lambda n: bool(n) and not SCHWACH.search(hs_name(n))
    namen_ref = defaultdict(Counter)   # ref -> {Name: km}
    for k, g, name, ref in linien:
        if ref and gut(name):
            namen_ref[ref][hs_name(name)] += laenge_km(g) * (3 if k == "hs" else 1)
    roh = defaultdict(list)    # vorläufiger Schlüssel -> Linien
    namen = defaultdict(Counter)
    for k, g, name, ref in linien:
        if k != "hs":
            continue
        nm = hs_name(name) if gut(name) else ""
        schl = ("r:" + ref) if ref else (("n:" + _schluessel(nm)) if nm else "")
        roh[schl].append(LineString(np.round(np.asarray(g.coords), 2)))
        if nm:
            namen[schl][nm] += laenge_km(g)
    gruppen, anzeige = defaultdict(list), {}
    for schl, ls in roh.items():
        if not schl:
            gruppen[""].extend(ls)
            continue
        nm = (namen[schl] or namen_ref.get(schl[2:], Counter())).most_common(1)
        if nm:
            ziel = "N:" + _schluessel(nm[0][0])
            gruppen[ziel].extend(ls)
            if ziel not in anzeige or len(nm[0][0]) > len(anzeige[ziel]):
                anzeige[ziel] = nm[0][0]
        else:
            gruppen[schl].extend(ls)

    def zerlegen(ls):
        m = linemerge(MultiLineString([g for g in ls if g.length > 0]))
        out = {}
        for z in getattr(m, "geoms", [m]):
            z = z.simplify(0.08 / km_je_einheit(z.centroid.y))
            for i in sb.query(z):
                sid = sb_keys[i]
                if not staat_poly[sid].intersects(z):
                    continue
                schnitt = z.intersection(staat_poly[sid])
                for t in getattr(schnitt, "geoms", [schnitt]):
                    if t.geom_type == "LineString" and laenge_km(t) >= 0.15:
                        out.setdefault(sid, []).append(t)
        return out

    linien_ts = {}   # (schl, sid) -> [LineString]
    for schl, ls in gruppen.items():
        if not schl:
            continue
        for sid, teile in zerlegen(ls).items():
            linien_ts.setdefault((schl, sid), []).extend(teile)
    # unbenannte Stücke
    ohne = zerlegen(gruppen[""]) if gruppen.get("") else {}
    eigene = []
    for sid, teile in ohne.items():
        kand = [(schl, g) for (schl, s_), gs in linien_ts.items() if s_ == sid for g in gs]
        baum = STRtree([g for _, g in kand]) if kand else None
        for t in teile:
            if baum is not None:
                q = baum.query_nearest(t, max_distance=ANHANG_KM / km_je_einheit(t.centroid.y))
                if len(q):
                    linien_ts[(kand[int(q[0])][0], sid)].append(t)
                    continue
            eigene.append((sid, t))
    for sid, t in eigene:   # zusammenhängende unbenannte Linien: nach den Städten an den Enden
        a, b = t.coords[0], t.coords[-1]
        na = ort_bei(baum_o, *a)
        nb = ort_bei(baum_o, *b, ausser=na)
        linien_ts.setdefault(("u:" + (f"{na} – {nb}" if na and nb else (na or nb or "Strecke")), sid), []).append(t)
    out = []
    for (schl, sid), teile in linien_ts.items():
        km = sum(laenge_km(t) for t in teile)
        if km < 1.0:
            continue
        haupt = max(teile, key=lambda t: t.length)
        mitte = haupt.interpolate(0.5, normalized=True)
        if schl.startswith("N:"):
            name = anzeige[schl]
        elif schl.startswith("r:"):   # nur Streckennummer: nach Endstädten der Linie benennen
            alle = linemerge(MultiLineString(teile))
            lang = max(getattr(alle, "geoms", [alle]), key=lambda t: t.length)
            na = ort_bei(baum_o, *lang.coords[0])
            nb = ort_bei(baum_o, *lang.coords[-1], ausser=na)
            name = f"{na} – {nb}" if na and nb else (na or nb or "Strecke " + schl[2:])
        else:   # „u:Stadt – Stadt“
            name = schl[2:]
        out.append({"id": "h" + hashlib.sha1(f"{schl}|{sid}".encode()).hexdigest()[:10], "k": "hs", "g": gebiet_von(mitte), "km": round(km, 1),
                    "n": name, "linie": schl, "d": _pfad(teile)})
    return out


def abschnitte(linien, polys, baum_o):
    """Streckenabschnitte je Klasse und Teilstaat: lange Linienzüge in Stücke ≤ ABSCHNITT_KM, kurze Bruchstücke (Weichenbereiche, Lücken nach dem
    Entdoppeln) an den nächsten Abschnitt derselben Klasse im selben Teilstaat gehängt, sonst je Raster-Zelle gesammelt."""
    gebiet_baum_g = [(g, p, sid) for sid, l in polys.items() for g, p in l]
    gb = STRtree([p for _, p, _ in gebiet_baum_g])
    staat_poly = {sid: unary_union([p for _, p in l]) for sid, l in polys.items()}
    sb_keys = list(staat_poly)
    sb = STRtree([staat_poly[s] for s in sb_keys])
    stuecke = {}   # (kl, sid) -> [LineString]
    for kl in KLASSEN:
        if kl == "hs":   # Schnellfahrstrecken: ganze Linien je Teilstaat (schnellfahrstrecken())
            continue
        ls = [LineString(np.round(np.asarray(g.coords), 2)) for k, g, _, _ in linien if k == kl]   # Endpunkte auf ~6 m runden, damit linemerge sie verbindet
        ls = [g for g in ls if g.length > 0]
        if not ls:
            continue
        m = linemerge(MultiLineString(ls))
        for z in getattr(m, "geoms", [m]):
            z = z.simplify(0.08 / km_je_einheit(z.centroid.y))
            for i in sb.query(z):
                sid = sb_keys[i]
                st = staat_poly[sid]
                if not st.intersects(z):
                    continue
                schnitt = z.intersection(st)
                for teil in getattr(schnitt, "geoms", [schnitt]):
                    if teil.geom_type == "LineString" and laenge_km(teil) >= 0.15:
                        stuecke.setdefault((kl, sid), []).append(teil)

    def gebiet_von(pt):
        g = next((gebiet_baum_g[q][0] for q in gb.query(pt) if gebiet_baum_g[q][1].covers(pt)), None)
        if g is None:
            g = gebiet_baum_g[int(gb.query_nearest(pt)[0])][0]
        return g

    out = []
    for (kl, sid), teile in stuecke.items():
        gruppen = []   # [[LineString, …]] – erstes Element = Hauptstück (Name, Gebiet)
        kurz = []
        for t in teile:
            km = laenge_km(t)
            if km < LANG_KM:
                kurz.append(t)
                continue
            n = max(1, math.ceil(km / ABSCHNITT_KM))
            for j in range(n):
                sg = substring(t, j / n, (j + 1) / n, normalized=True)
                if not sg.is_empty and sg.geom_type == "LineString":
                    gruppen.append([sg])
        if gruppen:
            baum = STRtree([g[0] for g in gruppen])
            rest = []
            for t in kurz:
                q = baum.query_nearest(t, max_distance=ANHANG_KM / km_je_einheit(t.centroid.y))
                if len(q):
                    gruppen[int(q[0])].append(t)
                else:
                    rest.append(t)
            kurz = rest
        zellen = {}
        for t in kurz:   # verstreute Bruchstücke ohne Abschnitt in der Nähe: je Zelle (~ABSCHNITT_KM) ein Sammelabschnitt
            c = t.centroid
            groesse = ABSCHNITT_KM / km_je_einheit(c.y)
            zellen.setdefault((int(c.x // groesse), int(c.y // groesse)), []).append(t)
        for z in zellen.values():
            z.sort(key=lambda g: -g.length)
            gruppen.append(z)
        for g in gruppen:
            haupt = g[0]
            mitte = haupt.interpolate(0.5, normalized=True)
            a, b = haupt.coords[0], haupt.coords[-1]
            if len(g) > 1 and laenge_km(haupt) < LANG_KM:   # Sammelabschnitt
                name = "bei " + (ort_bei(baum_o, mitte.x, mitte.y) or "?")
            else:
                na = ort_bei(baum_o, *a)
                nb = ort_bei(baum_o, *b, ausser=na)
                name = f"{na} – {nb}" if na and nb and na != nb else ("bei " + (na or nb) if (na or nb) else "Strecke")
            out.append({"id": "s" + sid_kurz(kl, round(a[0], 1), round(a[1], 1), round(b[0], 1), round(b[1], 1)),
                        "k": kl, "g": gebiet_von(mitte), "km": round(sum(laenge_km(x) for x in g), 1), "n": name, "d": _pfad(g)})
    out += schnellfahrstrecken(linien, staat_poly, sb, sb_keys, gebiet_von, baum_o)
    ids = {}
    for s in out:   # eindeutige IDs
        if s["id"] in ids:
            ids[s["id"]] += 1
            s["id"] += f"-{ids[s['id']]}"
        else:
            ids[s["id"]] = 0
    return out


ANKER_NAME = re.compile(r"(Hauptbahnhof|\bHbf\b|\bHB\b|Centrale|Centraal|Central\b|Centrum|hlavní nádraží|hl\. n\.|Główn|Glavni kolodvor|Hauptbf)", re.I)
UMSCHLAG_NAME = re.compile(r"(Rangierbahnhof|\bRbf\b|Güterbahnhof|\bGbf\b|Zugbildung|Umschlag|Terminal|\bKV\b|Container|Smistamento|Scalo|Interporto|"
                           r"Rangeer|vorming|Vormingsstation|seřaďovací|nákladov|towarow|rozrządow|triage|Rangierbhf|Güterverkehrszentrum|GVZ|Hafenbahn)", re.I)


KEIN_UMSCHLAG = re.compile(r"(brücke|bridge|\bponte\b|\bbrug\b|\bmost\b|U-Bahn|Straßenbahn|Stadtbahn|Tram|Verkehrsbetriebe|Betriebswerkstatt|Betriebshof|"
                           r"Museum|Bahnbetriebswerk|\bBw\b|Depot|Remise|Metro|S-Bahn-Betriebswerk|Abstellanlage|Wagenhalle)", re.I)


def bahnhoefe(ordner, strecken, polys):
    gebiete = [(g, p, sid) for sid, l in polys.items() for g, p in l]
    gb = STRtree([p for _, p, _ in gebiete])

    def gebiet(x, y):
        pt = Point(x, y)
        return next((gebiete[q][0] for q in gb.query(pt) if gebiete[q][1].covers(pt)), None)

    wichtig = [MultiLineString([[tuple(map(float, p.split())) for p in teil.split("L")] for teil in s["d"].split("M") if teil])
               for s in strecken if s["k"] in ("hs", "haupt")]
    wb = STRtree(wichtig)
    out, namen = [], set()
    for e in lesen(ordner, "bhf"):
        t = e.get("tags", {})
        name = t.get("name", "")
        c = e.get("center") or {"lat": e.get("lat"), "lon": e.get("lon")}
        lat, lon = c.get("lat"), c.get("lon")
        if not name or lat is None or name in namen:
            continue
        if t.get("train") == "no" or t.get("station") in ("subway", "light_rail"):
            continue
        x, y = merc(lon, lat)
        g = gebiet(x, y)
        if not g:
            continue
        pt = Point(x, y)
        tol = 0.35 / km_je_einheit(y)
        an = [wichtig[i] for i in wb.query(pt.buffer(tol))]
        an = [l for l in an if l.distance(pt) < tol]
        kat = t.get("railway:station_category", "")
        haupt = bool(ANKER_NAME.search(name)) or kat in ("1", "2")
        knoten = len(an) >= 3
        if an and (haupt or knoten):
            namen.add(name)
            out.append({"id": "a" + sid_kurz("anker", e["type"], e["id"]), "art": "anker", "n": name, "x": round(x, 1), "y": round(y, 1), "g": g,
                        "typ": "Hauptbahnhof" if haupt else "Verkehrsknoten", "linien": len(an)})
    for e in sorted(lesen(ordner, "yard"), key=lambda e: e["type"] == "node"):   # Flächen zuerst (mit Größe), Punkte gleichen Namens danach
        t = e.get("tags", {})
        name = t.get("name", "")
        if KEIN_UMSCHLAG.search(name) or KEIN_UMSCHLAG.search(t.get("operator", "")):
            continue
        c = e.get("center") or ({"lat": e.get("lat"), "lon": e.get("lon")} if e["type"] == "node" else None)
        if not c or c.get("lat") is None:
            continue
        x, y = merc(c["lon"], c["lat"])
        g = gebiet(x, y)
        if not g:
            continue
        km2 = 0.0
        if e.get("bounds"):
            b = e["bounds"]
            x0, y0 = merc(b["minlon"], b["minlat"])
            x1, y1 = merc(b["maxlon"], b["maxlat"])
            k = km_je_einheit(y)
            km2 = abs(x1 - x0) * k * abs(y1 - y0) * k * 0.55   # Gleisfelder sind lang und schmal: Rahmen × 0,55
        if not ((name and UMSCHLAG_NAME.search(name)) or km2 >= GROSS_KM2):
            continue
        if not name:
            continue
        schl = name.lower()
        if schl in namen:
            continue
        namen.add(schl)
        typ = ("Umschlagterminal" if re.search(r"Terminal|Umschlag|\bKV\b|Container|Interporto|GVZ|Güterverkehrszentrum|Hafen", name, re.I)
               else "Rangierbahnhof" if re.search(r"Rangier|\bRbf\b|Zugbildung|Smistamento|Rangeer|vorming|seřaďovací|rozrządow|triage", name, re.I)
               else "Güterbahnhof")
        out.append({"id": "u" + sid_kurz("yard", e["type"], e["id"]), "art": "umschlag", "n": name, "x": round(x, 1), "y": round(y, 1), "g": g,
                    "typ": typ, "km2": round(km2, 2)})
    return out


def main(ordner):
    con = sqlite3.connect(os.path.join(WURZEL, "daten", "dienst.db"))
    stand = json.loads(con.execute("SELECT stand FROM karte_versionen ORDER BY id DESC LIMIT 1").fetchone()[0])
    geo = json.load(open(os.path.join(WURZEL, "karte_daten", "geo.json"), encoding="utf-8"))
    geo_fein = json.load(open(os.path.join(WURZEL, "karte_daten", "geo_fein.json"), encoding="utf-8"))
    t0 = time.time()
    polys = teilstaaten(geo, stand)
    print("Teilstaaten", len(polys), round(time.time() - t0), "s", flush=True)
    roh = strecken_lesen(ordner)
    print("Linien roh", len(roh), round(time.time() - t0), "s", flush=True)
    linien = entdoppeln(roh)
    print("ohne Doppelgleise", len(linien), round(time.time() - t0), "s", flush=True)
    strecken = abschnitte(linien, polys, orte_baum(ordner, geo_fein, geo))
    print("Abschnitte", len(strecken), "km", round(sum(s["km"] for s in strecken)), round(time.time() - t0), "s", flush=True)
    bh = bahnhoefe(ordner, strecken, polys)
    print("Bahnhöfe", sum(b["art"] == "anker" for b in bh), "Anker,", sum(b["art"] == "umschlag" for b in bh), "Umschlag", flush=True)
    ziel = os.environ.get("SCHIENE_ZIEL") or os.path.join(WURZEL, "karte_daten", "schiene.json")
    json.dump({"quelle": "© OpenStreetMap-Mitwirkende (ODbL)", "gebaut": time.strftime("%Y-%m-%d"), "strecken": strecken, "bahnhoefe": bh},
              open(ziel, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("geschrieben:", ziel, os.path.getsize(ziel) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
