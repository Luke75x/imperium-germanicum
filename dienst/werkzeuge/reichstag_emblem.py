"""Emblem des Reichstags (Vorlage des Nutzers 29.11.2026): amt_logos/emblemreichstag.png (Schrift weiß für dunkle Flächen) und iconreichstag.png (nur Adler).
    /root/.ig-buildenv/bin/python werkzeuge/reichstag_emblem.py
"""
import os

from PIL import Image, ImageChops, ImageFilter

HIER = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(os.path.dirname(HIER), "amt_logos")
im = Image.open(os.path.join(HIER, "logo_grundlage", "reichstag-emblem.png")).convert("RGBA")
assert im.getchannel("A").getextrema()[0] == 0, "Vorlage ohne transparenten Hintergrund"
T = round(im.height * .70)       # ab hier beginnt der Schriftzug
deck = ImageChops.multiply(im.getchannel("A"), ImageChops.invert(im.convert("L"))).crop((0, T, im.width, im.height))
schrift = Image.new("RGBA", deck.size, (255, 255, 255, 0))
schrift.putalpha(deck)
em = im.copy()
em.paste(schrift, (0, T))
em = em.resize((em.width * 2, em.height * 2), Image.LANCZOS)
# feine weiße Kontur nur um den Adler (Schrift bleibt fein)
adler_a = Image.new("L", em.size)
adler_a.paste(em.getchannel("A").crop((0, 0, em.width, 2 * T)), (0, 0))
kontur = Image.new("RGBA", em.size, (255, 255, 255, 0))
kontur.putalpha(adler_a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7)))
em = Image.alpha_composite(kontur, em)
em = em.crop(em.getchannel("A").getbbox())
em.save(os.path.join(LOGOS, "emblemreichstag.png"), optimize=True)
ad = im.crop((0, 0, im.width, T))
ad = ad.crop(ad.getchannel("A").getbbox())
ad.thumbnail((256, 256), Image.LANCZOS)
ic = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
ic.paste(ad, ((256 - ad.width) // 2, (256 - ad.height) // 2))
ic.save(os.path.join(LOGOS, "iconreichstag.png"), optimize=True)
