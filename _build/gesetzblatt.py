"""Nimmt einen Eintrag aus dem Reichsgesetzblatt (Discord-Forum) in die Seite „Neue Erlasse und Gesetze“ auf.

Aufruf (vom Bot, nachdem per DM bestätigt wurde):
    python _build/gesetzblatt.py <ordner>

<ordner> enthält eintrag.json ({id, titel, tags, text, datum, dateien: [Dateiname], links: [URL]}) und die Dateien.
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


def ansichten(eid, ordner, dateien):
    """Legt die Seitenbilder an; gibt [(Bild-ID, Dateiname)] in Lesereihenfolge zurück."""
    stamm = "i" + hashlib.sha1(f"gesetzblatt-{eid}".encode()).hexdigest()[:16]
    ziel = os.path.join(ROOT, "assets", "img", "original")
    for alt in (glob.glob(os.path.join(ziel, stamm + "*"))
                + glob.glob(os.path.join(ROOT, "assets", "img", stamm + "*.webp"))):
        os.remove(alt)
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
                shutil.copy(os.path.join(tmp, bild), os.path.join(ziel, iid + ".png"))
                out.append((iid, name))
        elif name.lower().endswith(BILDER):
            iid = naechste()
            shutil.copy(quelle, os.path.join(ziel, iid + os.path.splitext(name)[1].lower()))
            out.append((iid, name))
    return out


def bilder_eintragen(iids):
    """WebP-Varianten und bilder.json nur für diese Bilder (bilder.py liest alle Originale neu ein und kennt keine SVG)."""
    if not iids:
        return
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
    alle.update(neu)
    with open(meta + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(alle, fh, indent=1)
    os.replace(meta + ".tmp", meta)


def main(ordner):
    with open(os.path.join(ordner, "eintrag.json"), encoding="utf-8") as fh:
        e = json.load(fh)
    eid = str(e["id"])
    if not eid.isdigit():
        raise SystemExit("Ungültige id")
    ablage = os.path.join(ROOT, "assets", "gesetzblatt", eid)
    shutil.rmtree(ablage, ignore_errors=True)
    if e["dateien"]:
        os.makedirs(ablage)
    for name in e["dateien"]:
        shutil.copy(os.path.join(ordner, name), os.path.join(ablage, name))
    bilder = ansichten(eid, ordner, e["dateien"])
    bilder_eintragen([iid for iid, _ in bilder])

    tags = e.get("tags") or ["Erlass"]
    eintraege = json.load(open(DATA, encoding="utf-8")) if os.path.exists(DATA) else []
    eintraege = [x for x in eintraege if x["id"] != eid]
    eintraege.append({"id": eid, "titel": e["titel"], "art": tags[0], "tags": tags, "text": e.get("text", ""),
                      "datum": e["datum"], "dateien": [f"gesetzblatt/{eid}/{n}" for n in e["dateien"]],
                      "links": e["links"], "vorschau": bilder[0][0] if bilder else None,
                      "seiten": [{"bild": iid, "datei": f"gesetzblatt/{eid}/{n}"} for iid, n in bilder]})
    eintraege.sort(key=lambda x: (x["datum"], int(x["id"])))
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(eintraege, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, DATA)
    print(f"Eintrag {eid} aufgenommen ({len(eintraege)} im Reichsgesetzblatt)")


if __name__ == "__main__":
    main(sys.argv[1])
