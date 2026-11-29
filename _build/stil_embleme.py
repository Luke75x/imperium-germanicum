"""Stilisierte Embleme in Navy (wie das Reichswappen ibeaf46b6d63d94cd) für Staatsaufbau, Menü und Seitenköpfe: assets/img/stil<name>-*.webp + bilder.json.
    /root/.ig-buildenv/bin/python _build/stil_embleme.py
"""
import json
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HIER = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HIER, "..", "assets", "img")
NAVY = (1, 37, 71)
# name: (Quelle, Ausschnitt relativ (l,o,r,u), Art)  – scheibe: helle Zeichnung auf Navy-Scheibe; farbe: farbiges Emblem; frei: freigestellt
QUELLEN = {
    "etikette": ("i1ed8e9913dc91849", (.24, .22, .76, .78), "scheibe"),
    "hand": ("i87afe1585055e89f", (.02, .22, .98, .555), "scheibe"),
    "senat": ("i14d08011977ebcfa", (.06, .34, .94, .612), "scheibe"),
    "reichstag": ("ifc5f3f77d4236032", (.04, .24, .96, .615), "scheibe"),
    "reichsgerichtshof": ("/root/imperium-dienst/werkzeuge/logo_grundlage/gebaeude-reichsgerichtshof.webp", (0, 0, 1, .865), "blau"),   # Gebäudelogo des Nutzers
    "stabschefs": ("i95c5a2d03728088a", (.04, .26, .96, .662), "scheibe"),
    "souveraen": ("i15c0c0ea6780ad72", (.03, .2, .97, .6), "scheibe"),
    "streitkraefte": ("i11aaca30dcc486be", (.17, .05, .83, .955), "farbe"),
    "krs": ("idf73bcf2259c33f2", (.2, .16, .8, .84), "farbe"),
    # "regierung" (Kronkanzleramt) ist eine eigene Zeichnung: kanzleramt_emblem.py
    "teilstaaten": ("i05f85b1d8736e0f0", (0, 0, 1, 1), "frei"),
}


def grund_fluten(im, schwelle):
    """Zusammenhängenden Hintergrund vom Rand her entfernen → Maske des Motivs (255 = Motiv)."""
    f = im.convert("RGB").copy()
    w, h = f.size
    for x in range(0, w, 6):
        for y in (0, h - 1):
            if f.getpixel((x, y)) != (255, 0, 255):
                ImageDraw.floodfill(f, (x, y), (255, 0, 255), thresh=schwelle)
    for y in range(0, h, 6):
        for x in (0, w - 1):
            if f.getpixel((x, y)) != (255, 0, 255):
                ImageDraw.floodfill(f, (x, y), (255, 0, 255), thresh=schwelle)
    d = ImageChops.difference(f, Image.new("RGB", f.size, (255, 0, 255))).convert("L")
    return d.point(lambda v: 0 if v == 0 else 255)


def stil(name, quelle, kasten, art):
    im = Image.open(quelle if quelle.startswith("/") else os.path.join(IMG, quelle + "-1280.webp")).convert("RGBA")
    w, h = im.size
    if name == "streitkraefte":     # Scheibenrand außerhalb des Kranzes entfernen
        rund = Image.new("L", im.size, 0)
        ImageDraw.Draw(rund).ellipse((.066 * w, .066 * h, .934 * w, .934 * h), fill=255)
        im = Image.composite(im, Image.new("RGBA", im.size, (255, 255, 255, 255)), rund)
    if art == "scheibe":        # alles außerhalb der Scheibe (samt Rand) in Scheibenfarbe
        rund = Image.new("L", im.size, 0)
        ImageDraw.Draw(rund).ellipse((.015 * w, .015 * h, .985 * w, .985 * h), fill=255)
        im = Image.composite(im, Image.new("RGBA", im.size, im.getpixel((w // 2, round(.08 * h)))), rund)
    im = im.crop((round(kasten[0] * w), round(kasten[1] * h), round(kasten[2] * w), round(kasten[3] * h)))
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    if art == "frei":
        maske = im.getchannel("A")
        tinte = im.convert("L").point(lambda v: 255 if v < 75 else 160 if v < 140 else 0)
        tinte = ImageChops.multiply(tinte, maske)
    elif art == "blau":
        maske = im.getchannel("A")
        tinte = ImageChops.multiply(im.convert("L").point(lambda v: max(0, min(255, round((215 - v) * 255 / 130)))), maske)
    else:
        maske = grund_fluten(im, 70 if name == "hand" else 95 if art == "scheibe" else 60)
        if art == "scheibe":      # Flecken abseits des Motivs entfernen
            kern = maske.filter(ImageFilter.MinFilter(15)).resize((maske.width // 8, maske.height // 8)).point(lambda v: 255 if v > 40 else 0)
            kern = kern.filter(ImageFilter.MaxFilter(27)).resize(maske.size, Image.NEAREST)
            maske = ImageChops.multiply(maske, kern)
        g = im.convert("L")
        if art == "scheibe" and name != "etikette":
            tinte = g.point(lambda v: max(0, min(255, round((205 - v) * 255 / 110))))
        else:       # farbige Embleme: dunkle Flächen voll, Zeichnung über den örtlichen Kontrast
            lokal = ImageChops.subtract(g.filter(ImageFilter.GaussianBlur(14)), g).point(lambda v: min(255, v * 9 if v > 8 else 0))
            tinte = ImageChops.lighter(lokal, g.point(lambda v: max(0, min(255, round((105 - v) * 255 / 60)))))
        tinte = ImageChops.multiply(tinte, maske)
        tinte = ImageChops.lighter(tinte, ImageChops.subtract(maske.filter(ImageFilter.MaxFilter(7)), maske))      # Umriss
    out = Image.new("RGBA", im.size, NAVY + (0,))
    out.putalpha(tinte.filter(ImageFilter.GaussianBlur(.6)))
    out = out.crop(out.getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox())
    n = 1280 / max(out.size)
    return out.resize((round(out.width * n), round(out.height * n)), Image.LANCZOS)


def main():
    pfad = os.path.join(HIER, "bilder.json")
    with open(pfad, encoding="utf-8") as fh:
        roh = fh.read()
    daten = json.loads(roh)
    for name, (q, k, art) in QUELLEN.items():
        im, iid = stil(name, q, k, art), "stil" + name
        im.save(os.path.join(IMG, iid + "-1280.webp"), quality=92)
        kl = im.copy()
        kl.thumbnail((640, 640), Image.LANCZOS)
        kl.save(os.path.join(IMG, iid + "-640.webp"), quality=92)
        im.save(os.path.join(IMG, "original", iid + ".png"), optimize=True)
        daten[iid] = {"file": iid + ".png", "w": im.width, "h": im.height}
        print(iid, im.size)
    with open(pfad, "w", encoding="utf-8") as fh:
        json.dump(daten, fh, ensure_ascii=False, indent=1 if "\n" in roh[:5] else None)


if __name__ == "__main__":
    main()
