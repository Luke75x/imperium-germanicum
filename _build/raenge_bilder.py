"""Ranggrafiken für die Seite „Ranggefüge“ aufbereiten.

    /root/.ig-buildenv/bin/python _build/raenge_bilder.py <Ordner mit dem Drive-Download>

Der Ordner hat die Unterordner wie im Drive (Heer/Schulterklappen/…, Polizei/…). Je Kennung aus ranggefuege.QUELLE:
transparenter Rand weg, dann assets/img/raenge/<kennung>-s.webp (Tabelle, höchstens 600×320) und -l.webp
(Vergrößerung, höchstens 1400×1400); Maße der kleinen Fassung in _build/raenge_bilder.json.
"""
import json
import os
import sys

from PIL import Image

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import ranggefuege as RG  # noqa: E402

ZIEL = os.path.join(HIER, "..", "assets", "img", "raenge")


def zuschneiden(im):
    im = im.convert("RGBA")
    box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    return im.crop(box) if box else im


def passend(im, w, h):
    f = min(w / im.width, h / im.height, 1)
    return im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS) if f < 1 else im.copy()


def main(quelle):
    os.makedirs(ZIEL, exist_ok=True)
    masse, fehlt = {}, []
    for kennung, datei in RG.QUELLE.items():
        pfad = os.path.join(quelle, datei)
        if not os.path.exists(pfad):
            fehlt.append(datei)
            continue
        im = zuschneiden(Image.open(pfad))
        klein = passend(im, 600, 320)
        klein.save(os.path.join(ZIEL, f"{kennung}-s.webp"), "WEBP", quality=88, method=6)
        passend(im, 1400, 1400).save(os.path.join(ZIEL, f"{kennung}-l.webp"), "WEBP", quality=90, method=6)
        masse[kennung] = [klein.width, klein.height]
    with open(os.path.join(HIER, "raenge_bilder.json"), "w", encoding="utf-8") as fh:
        json.dump(masse, fh, indent=0, sort_keys=True)
    print(f"{len(masse)} Grafiken geschrieben")
    for d in fehlt:
        print("FEHLT:", d)


if __name__ == "__main__":
    main(sys.argv[1])
