"""Eigenes stilisiertes Emblem des Kronkanzleramts (29.11.2026): Leitungsbau mit großem Bogenfenster, Stelen, Flugdach und Verwaltungsflügeln.
Gezeichnet als Vektor (assets/img/original/stilregierung.svg) → stilregierung.png/-1280/-640.webp.
    /root/imperium-dienst/.venv/bin/python _build/kanzleramt_emblem.py      (danach deploy.sh)
"""
import asyncio
import io
import json
import math
import os

from PIL import Image

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/root/imperium-dienst/.browser")
from playwright.async_api import async_playwright  # noqa: E402

HIER = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HIER, "..", "assets", "img")
N = "#012547"
W, H, M = 1280, 560, 640
B = 500                       # Bodenlinie
o = []


def linie(x1, y1, x2, y2, s=2.2):
    o.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke-width="{s}"/>')


def kasten(x, y, w, h, s=2.6, voll=False):
    o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" stroke-width="{s}" fill="{N if voll else "none"}"/>')


def fenster(x, y, w, h, t=2, r=2):
    """Dunkle Scheibe mit hellen Sprossen (ausgespart)."""
    bw, bh = (w - (t - 1) * 2.4) / t, (h - (r - 1) * 2.4) / r
    for i in range(t):
        for j in range(r):
            o.append(f'<rect x="{x + i * (bw + 2.4):.1f}" y="{y + j * (bh + 2.4):.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{N}" stroke="none"/>')


def baum(x, h, b):
    top = B - h
    o.append(f'<rect x="{x - 2.5}" y="{B - 18}" width="5" height="18" fill="{N}" stroke="none"/>')
    o.append(f'<path d="M{x} {top}C{x + b * 1.15} {top + h * .16} {x + b * 1.25} {B - 10} {x} {B - 10}C{x - b * 1.25} {B - 10} {x - b * 1.15} {top + h * .16} {x} {top}Z" fill="{N}" stroke="none"/>')


def fluegel(s):
    """Verwaltungsflügel: Wechsel aus Wintergarten (hohe Verglasung) und Steinkopf, Flachdach mit Attika. s = Seite (-1/1)."""
    a, e = 262, 598
    x0 = M + a if s > 0 else M - e
    oben = B - 152
    kasten(x0, oben, e - a, 152)
    kasten(x0 - 5, oben - 11, e - a + 10, 11, 2.4, True)
    linie(x0, oben + 9, x0 + e - a, oben + 9, 1.6)
    n, br = 6, (e - a) / 6
    for i in range(n):
        x = x0 + i * br
        if i:
            linie(x, oben, x, B, 2.2)
        if i % 2 == (0 if s > 0 else 1):        # Wintergarten
            fenster(x + 8, oben + 20, br - 16, B - oben - 34, 4, 6)
        else:                                     # Bürokopf
            for k in range(4):
                fenster(x + 9, oben + 21 + k * 31, 15, 20, 1, 1)
                fenster(x + br - 24, oben + 21 + k * 31, 15, 20, 1, 1)
                linie(x + 4, oben + 47 + k * 31, x + br - 4, oben + 47 + k * 31, 1.3)
    # Verbindung zum Leitungsbau
    vx = M + 222 if s > 0 else M - 262
    kasten(vx, oben + 34, 40, 152 - 34)
    fenster(vx + 7, oben + 46, 26, 92, 3, 5)


def bau():
    for s in (-1, 1):
        fluegel(s)
    l, r, oben = M - 222, M + 222, B - 372
    # Leitungsbau
    kasten(l, oben, r - l, B - oben, 3.4)
    # Flugdach: weit auskragende Platte mit leicht geschwungener Unterkante
    o.append(f'<path d="M{l - 34} {oben - 28}H{r + 34}V{oben - 12}Q{M} {oben - 2} {l - 34} {oben - 12}Z" fill="{N}" stroke="none"/>')
    linie(l - 34, oben - 33, r + 34, oben - 33, 2)
    for x in range(int(l) + 14, int(r), 26):
        linie(x, oben + 2, x, oben + 18, 1.5)
    linie(l, oben + 20, r, oben + 20, 2.2)
    for i in range(9):      # Stützen des Flugdachs
        kasten(l + 4 + i * (r - l - 14) / 8, oben - 14, 6, 14, 1.4, True)
    # großes Bogenfenster
    cy, R = oben + 222, 166
    o.append(f'<path d="M{M - R - 12} {cy}A{R + 12} {R + 12} 0 0 1 {M + R + 12} {cy}" stroke-width="3.2"/>')
    o.append(f'<clipPath id="b"><path d="M{M - R} {cy}A{R} {R} 0 0 1 {M + R} {cy}Z"/></clipPath>')
    o.append(f'<path d="M{M - R} {cy}A{R} {R} 0 0 1 {M + R} {cy}Z" fill="{N}" stroke="none"/>')
    weiss = []
    for k in range(-6, 7):
        weiss.append(f'<path d="M{M + k * 25.4:.1f} {cy - R}V{cy}"/>')
    for k in range(1, 7):
        weiss.append(f'<path d="M{M - R} {cy - k * 25.4:.1f}H{M + R}"/>')
    weiss.append(f'<path d="M{M - 96} {cy}A96 96 0 0 1 {M + 96} {cy}" stroke-width="6"/>')
    maske.append(f'<g clip-path="url(#b)" stroke="#000" stroke-width="2.6" fill="none">{"".join(weiss)}</g>')
    # Keilsteine rund um den Bogen
    for k in range(0, 25):
        w = math.pi * k / 24
        linie(M - (R + 14) * math.cos(w), cy - (R + 14) * math.sin(w), M - (R + 30) * math.cos(w), cy - (R + 30) * math.sin(w), 1.5)
    o.append(f'<path d="M{M - R - 31} {cy}A{R + 31} {R + 31} 0 0 1 {M + R + 31} {cy}" stroke-width="1.8"/>')
    kasten(l, cy, r - l, 13, 2.4, True)
    # Stelen und Glasfront des Erdgeschosses
    y1 = cy + 13
    for i in range(8):
        x = l + 14 + i * 53.4
        if i in (3, 4):
            continue
        fenster(x + 8, y1 + 12, 28, B - y1 - 20, 2, 4)
    fenster(M - 47, y1 + 18, 45, B - y1 - 18, 2, 3)
    fenster(M + 2, y1 + 18, 45, B - y1 - 18, 2, 3)
    for x in [l + 4 + i * 53.4 for i in range(4)] + [r - 4 - i * 53.4 for i in range(4)]:
        kasten(x - 4.5 if x < M else x - 4.5, y1, 9, B - y1, 2)
    # Freitreppe
    for k in range(4):
        linie(M - 118 - k * 16, B + 7 + k * 7, M + 118 + k * 16, B + 7 + k * 7, 2)
    # Reichsadler im Giebelfeld entfällt bei kleiner Darstellung; Fahnen
    for s in (-1, 1):
        x = M + s * 196
        linie(x, oben - 33, x, oben - 104, 4)
        o.append(f'<path d="M{x + 2} {oben - 103}q14 -7 27 0t27 0v30q-14 7 -27 0t-27 0Z" fill="{N}" stroke="none"/>')
    # Boden, Bäume
    for x, h, b in ((58, 92, 19), (106, 74, 16), (150, 98, 20), (262, 82, 17), (318, 70, 15)):
        maske.append(f'<ellipse cx="{x}" cy="{B - h * .45}" rx="{b * .98}" ry="{h * .54}" fill="#000"/><ellipse cx="{W - x}" cy="{B - h * .45}" rx="{b * .98}" ry="{h * .54}" fill="#000"/>')
        baeume.append((x, h, b))
        baeume.append((W - x, h, b))


maske, baeume = [], []
bau()
haus = "".join(o)
o.clear()
linie(20, B, W - 20, B, 4.5)
for b in baeume:
    baum(*b)
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><defs><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
       f'<rect width="{W}" height="{H}" fill="#fff"/>{"".join(maske)}</mask></defs>'
       f'<g fill="none" stroke="{N}"><g mask="url(#m)">{haus}</g>{"".join(o)}</g></svg>')


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        await pg.set_content(f"<style>*{{margin:0;background:transparent}}</style>{svg}")
        roh = await pg.screenshot(omit_background=True)
        await br.close()
    im = Image.open(io.BytesIO(roh)).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    im = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
    with open(os.path.join(IMG, "original", "stilregierung.svg"), "w") as fh:
        fh.write(svg)
    im.save(os.path.join(IMG, "original", "stilregierung.png"), optimize=True)
    im.save(os.path.join(IMG, "stilregierung-1280.webp"), quality=92)
    im.resize((640, round(im.height / 2)), Image.LANCZOS).save(os.path.join(IMG, "stilregierung-640.webp"), quality=92)
    pfad = os.path.join(HIER, "bilder.json")
    d = json.load(open(pfad, encoding="utf-8"))
    d["stilregierung"] = {"file": "stilregierung.png", "w": im.width, "h": im.height}
    json.dump(d, open(pfad, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(im.size)

asyncio.run(main())
