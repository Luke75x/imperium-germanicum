"""Nimmt einen Eintrag aus dem Reichsgesetzblatt (Discord-Forum) in die Seite „Neue Erlasse und Gesetze“ auf.

Aufruf (vom Bot, nachdem per DM bestätigt wurde):
    python _build/gesetzblatt.py <ordner>
    python _build/gesetzblatt.py --tags <id> <Tags als JSON-Liste>     (nur die Tags eines Eintrags ändern)

<ordner> enthält eintrag.json ({id, titel, tags, text, zeit, datum, dateien: [Dateiname], links: [URL]}) und die Dateien.
Die Dateien landen in assets/gesetzblatt/<id>/. Alle Seiten der PDFs (höchstens 20) und alle Bilder werden zu Ansichten
(assets/img/original + WebP, Eintrag in bilder.json), die erste ist das Vorschaubild. Die Einträge stehen in _build/gesetzblatt.json,
site.py zeigt sie mit ihren Tags vor den älteren Erlassen. Erneuter Aufruf mit derselben id ersetzt den Eintrag.
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "gesetzblatt.json")
BILDER = (".png", ".jpg", ".jpeg", ".webp")
MAX_SEITEN = 20


def bild_stamm(eid):
    return "i" + hashlib.sha1(f"gesetzblatt-{eid}".encode()).hexdigest()[:16]


def lesen():
    if not os.path.exists(DATA):
        return []
    with open(DATA, encoding="utf-8") as fh:
        return json.load(fh)


def schreiben(eintraege):
    with open(DATA + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(eintraege, fh, ensure_ascii=False, indent=1)
    os.replace(DATA + ".tmp", DATA)


def tags_setzen(eid, tags):
    eintraege = lesen()
    e = next((x for x in eintraege if x["id"] == eid), None)
    if e is None:
        raise SystemExit(f"Eintrag {eid} ist nicht auf der Website")
    e["tags"] = tags or ["Erlass"]
    e["art"] = e["tags"][0]
    schreiben(eintraege)
    print(f"Tags von {eid}: {', '.join(e['tags'])}")


def ansichten(eid, ordner, dateien):
    """Legt die Seitenbilder an; gibt [(Bild-ID, Dateiname)] in Lesereihenfolge zurück."""
    stamm = bild_stamm(eid)
    ziel = os.path.join(ROOT, "assets", "img", "original")
    neu = os.path.join(ordner, "seiten-neu")
    os.makedirs(neu)
    out = []

    def naechste():
        return stamm if not out else f"{stamm}s{len(out) + 1}"

    for name in dateien:
        quelle = os.path.join(ordner, name)
        frei = MAX_SEITEN - len(out)
        if frei <= 0:
            break
        if name.lower().endswith(".pdf"):
            tmp = os.path.join(ordner, f"seiten-{len(out)}")
            os.makedirs(tmp)
            subprocess.run(["pdftoppm", "-png", "-f", "1", "-l", str(frei), "-scale-to", "1600", quelle,
                            os.path.join(tmp, "s")], check=True, timeout=180)
            for bild in sorted(os.listdir(tmp)):  # pdftoppm füllt die Seitenzahlen mit Nullen auf
                iid = naechste()
                shutil.copy(os.path.join(tmp, bild), os.path.join(neu, iid + ".png"))
                out.append((iid, name))
        elif name.lower().endswith(BILDER):
            iid = naechste()
            shutil.copy(quelle, os.path.join(neu, iid + os.path.splitext(name)[1].lower()))
            out.append((iid, name))
    for bild in os.listdir(neu):
        Image.open(os.path.join(neu, bild)).load()  # beschädigte Bilder fallen hier auf, bevor etwas ersetzt wird
    # die alten Bilder erst ersetzen, wenn alle neuen fertig sind (eine Aktualisierung darf nichts zerstören)
    for alt in (glob.glob(os.path.join(ziel, stamm + "*"))
                + glob.glob(os.path.join(ROOT, "assets", "img", stamm + "*.webp"))):
        os.remove(alt)
    for bild in os.listdir(neu):
        shutil.copy(os.path.join(neu, bild), os.path.join(ziel, bild))
    return out


def bilder_eintragen(eid, iids):
    """WebP-Varianten und bilder.json nur für diese Bilder (bilder.py liest alle Originale neu ein und kennt keine SVG)."""
    stamm = bild_stamm(eid)
    meta = os.path.join(HERE, "bilder.json")
    quelle = os.path.join(ROOT, "assets", "img", "original")
    neu = {}
    for iid in iids:
        name = next(n for n in os.listdir(quelle) if os.path.splitext(n)[0] == iid)
        im = Image.open(os.path.join(quelle, name))
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        neu[iid] = {"file": name, "w": im.width, "h": im.height}
        for breite in (640, 1280):
            k = im if im.width <= breite else im.resize((breite, round(im.height * breite / im.width)), Image.LANCZOS)
            k.save(os.path.join(ROOT, "assets", "img", f"{iid}-{breite}.webp"), "WEBP", quality=82, method=6)
    with open(meta, encoding="utf-8") as fh:
        alle = json.load(fh)
    alle = {k: v for k, v in alle.items() if not k.startswith(stamm)} | neu  # entfallene Seiten austragen
    with open(meta + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(alle, fh, indent=1)
    os.replace(meta + ".tmp", meta)


def main(ordner):
    with open(os.path.join(ordner, "eintrag.json"), encoding="utf-8") as fh:
        e = json.load(fh)
    eid = str(e["id"])
    if not eid.isdigit():
        raise SystemExit("Ungültige id")
    bilder = ansichten(eid, ordner, e["dateien"])
    ablage = os.path.join(ROOT, "assets", "gesetzblatt", eid)
    shutil.rmtree(ablage, ignore_errors=True)
    if e["dateien"]:
        os.makedirs(ablage)
    for name in e["dateien"]:
        shutil.copy(os.path.join(ordner, name), os.path.join(ablage, name))
    bilder_eintragen(eid, [iid for iid, _ in bilder])

    tags = e.get("tags") or ["Erlass"]
    eintraege = [x for x in lesen() if x["id"] != eid]
    eintraege.append({"id": eid, "titel": e["titel"], "art": tags[0], "tags": tags, "text": e.get("text", ""),
                      "datum": e["datum"], "zeit": e.get("zeit", ""), "dateien": [f"gesetzblatt/{eid}/{n}" for n in e["dateien"]],
                      "links": e["links"], "vorschau": bilder[0][0] if bilder else None,
                      "seiten": [{"bild": iid, "datei": f"gesetzblatt/{eid}/{n}"} for iid, n in bilder]})
    eintraege.sort(key=lambda x: (x["datum"], int(x["id"])))
    schreiben(eintraege)
    print(f"Eintrag {eid} aufgenommen ({len(eintraege)} im Reichsgesetzblatt)")


if __name__ == "__main__":
    if sys.argv[1] == "--tags":
        tags_setzen(sys.argv[2], json.loads(sys.argv[3]))
    else:
        main(sys.argv[1])
