"""Blasse Wasserzeichen für den rechten Seitenrand (regierung.rahmen): amt_logos/wz<name>.png, einfarbig Navy wie wappen-wz-hell.webp der Website.
    /root/.ig-buildenv/bin/python werkzeuge/wasserzeichen.py
"""
import os

from PIL import Image

HIER = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(os.path.dirname(HIER), "amt_logos")
WEB = "/var/www/imperium/assets/img/"
QUELLEN = {"reichstag": f"{LOGOS}/gebaeudereichstag-kopf.png", "senat": f"{LOGOS}/gebaeudesenat-kopf.png",
           "reichsgerichtshof": f"{HIER}/logo_grundlage/reichsgerichtshof.webp", "stabschefs": f"{HIER}/logo_grundlage/streitkraefte.webp",
           "regierung": f"{HIER}/logo_grundlage/adler.png", "krs": WEB + "i4dd5fb31eadc1d24-1280.webp", "kanzlei": WEB + "icf5ad018407fe134-1280.webp",
           "crownestates": WEB + "i6b2e0c7d41a95f38-1280.webp", "kronstatthalterschaft": WEB + "i3c7a91e5d20b84f6-1280.webp"}
DECKUNG = 17      # höchste Deckkraft (von 255)
for name, p in QUELLEN.items():
    im = Image.open(p).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    if name in ("reichstag", "senat"):      # nur das Gebäude, ohne Schriftzug
        im = im.crop((0, 0, im.width, round(im.height * (.82 if name == "reichstag" else .86))))
    im = im.resize((640, round(im.height * 640 / im.width)), Image.LANCZOS)
    grau, a = im.convert("L"), im.getchannel("A")
    grund = 0 if a.getextrema()[0] == 255 or name == "regierung" else .12      # Vorlagen mit weißem Hintergrund: kein Kasten
    deck = Image.new("L", im.size)
    deck.putdata([round((grund + (1 - grund) * (1 - g / 255)) * x / 255 * DECKUNG) for g, x in zip(grau.getdata(), a.getdata())])
    out = Image.new("RGBA", im.size, (1, 37, 71, 0))
    out.putalpha(deck)
    out.save(f"{LOGOS}/wz{name}.png", optimize=True)
    print(name, out.size)
