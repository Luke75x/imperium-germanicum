"""Wandelt die gerenderten PPM-Bilder nach WebP: bilder.py <quelle> <statisch/themen>."""
import glob
import os
import sys

from PIL import Image

Q, Z = sys.argv[1:3]
for f in sorted(glob.glob(Q + "/*.ppm")):
    n = os.path.basename(f)[:-4]
    if n.endswith("_abend"):
        continue
    if n.endswith("_tag"):   # Kulisse: Abend mit einem Hauch Restlicht, sonst verschwindet die linke Hälfte im Schwarz
        tag, abend = Image.open(f).convert("RGB"), Image.open(f.replace("_tag", "_abend")).convert("RGB")
        tag.save(f"{Z}/k_{n}.webp", quality=82, method=6)
        Image.blend(abend, tag, .15).save(f"{Z}/k_{n[:-4]}_abend.webp", quality=82, method=6)
    elif n not in ("stein", "stein_gruen", "leder_schwarz"):
        i = Image.open(f)
        g = 640 if n in ("papier", "buetten", "karton", "stahl_hell", "messing") else 768 if n in ("leder_gruen", "leder_blau", "hammer") else 1024
        i.resize((g, g), Image.LANCZOS).save(f"{Z}/{n}.webp", quality=58 if g == 768 else 70, method=6)
