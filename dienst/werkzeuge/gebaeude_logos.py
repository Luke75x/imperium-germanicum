"""Gebäudelogos der Reichsorgane für den Seitenkopf: logo_grundlage/gebaeude-<schl>.(webp|png) → amt_logos/gebaeude<schl>-kopf.png
(Rand abgeschnitten, 400 px hoch). organe.portal nimmt sie automatisch; ohne Gebäudelogo bleibt organ<schl>-kopf.png.
    /root/.ig-buildenv/bin/python werkzeuge/gebaeude_logos.py
"""
import glob
import os
import re

from PIL import Image

NAVY = (0, 27, 80)
SCHRIFT_AB = {"senat": 344, "reichstag": 412}   # Vorlagen mit heller Schrift (auf hellem Kopf unlesbar): ab dieser Zeile Schrift in Navy umfärben


def schrift_navy(im, ab):
    """Füllung und Kontur der Buchstaben → Navy; das Dunkelblau in Buchstabenhöhlen (D, R, A) → durchsichtig."""
    for y in range(ab, im.height):
        for x in range(im.width):
            r, g, b, a = im.getpixel((x, y))
            if a:
                im.putpixel((x, y), (0, 0, 0, 0) if r < 40 and g < 60 else NAVY + (a,))

HIER = os.path.dirname(os.path.abspath(__file__))
for p in sorted(glob.glob(os.path.join(HIER, "logo_grundlage", "gebaeude-*"))):
    schl = re.search(r"gebaeude-([a-z]+)\.", p)[1]
    im = Image.open(p).convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:
        print("Achtung, kein transparenter Hintergrund:", p)
    if schl in SCHRIFT_AB:
        schrift_navy(im, SCHRIFT_AB[schl])
    im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox())
    im = im.resize((round(im.width * 400 / im.height), 400), Image.LANCZOS)
    im.save(os.path.join(os.path.dirname(HIER), "amt_logos", f"gebaeude{schl}-kopf.png"), optimize=True)
    print(schl, im.size)
