"""Eigenes stilisiertes Emblem des Kronkanzleramts (29.11.2026): Ehrenhof mit Leitungsbau, geschwungenem Dach, Stelen,
Verwaltungsbauten, Vordach, Bäumen und Wasserbecken (nach Vorlage des Nutzers).
Gezeichnet als Vektor (assets/img/original/stilregierung.svg) → stilregierung.png/-1280/-640.webp.
    /root/imperium-dienst/.venv/bin/python _build/kanzleramt_emblem.py      (danach deploy.sh)
"""
import asyncio
import io
import json
import os

from PIL import Image, ImageChops

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/root/imperium-dienst/.browser")
from playwright.async_api import async_playwright  # noqa: E402

HIER = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HIER, "..", "assets", "img")
N = "#012547"
W, H, M = 1880, 560, 940
B = 452                      # Bodenlinie vorn
h = []                        # rechte Hälfte (x ab Mittelachse), wird gespiegelt
g = []                        # Mitte, nicht gespiegelt


def poly(*p, f="none", s=3.2, zu=True, ziel=None):
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in p) + ("Z" if zu else "")
    (h if ziel is None else ziel).append(f'<path d="{d}" fill="{f}" stroke-width="{s}"/>')


def linie(x1, y1, x2, y2, s=2.4, ziel=None):
    poly((x1, y1), (x2, y2), s=s, zu=False, ziel=ziel)


def rect(x, y, w, hh, f="#fff", s=3.2, ziel=None):
    poly((x, y), (x + w, y), (x + w, y + hh), (x, y + hh), f=f, s=s, ziel=ziel)


def mix(a, b, k):
    return a + (b - a) * k


# --- Verwaltungsbau außen (rechts)
rect(490, 143, 348, B - 143)
for y in (214, 268, 323, 378):
    linie(490, y, 544, y); linie(586, y, 838, y)
rect(544, 143, 42, B - 143)
for k in range(30):                                   # Lamellenschacht
    h.append(f'<rect x="549" y="{150 + k * 7.8:.1f}" width="20" height="4.6" fill="{N}" stroke="none"/>')
rect(572, 143, 11, 235, f=N, s=0)
poly((586, 143), (742, 143), (742, 158), (590, 158), f=N)                 # Loggia: verschattete Decke
linie(727, 158, 727, B); linie(742, 143, 742, B)
for x, y, hh in ((612, 226, 30), (612, 281, 30), (612, 336, 30)):          # Fensterbänder in der Loggia
    for n in range(4):
        h.append(f'<rect x="{x + n * 28}" y="{y}" width="23" height="{hh}" fill="{N}" stroke="none"/>')
# --- perspektivische Hofwand: vorn x=490 (y 150…B), hinten x=274 (y 244…428)
L, RR = (274, 244, 428), (490, 150, B)
ob = lambda k: mix(L[1], RR[1], k)
un = lambda k: mix(L[2], RR[2], k)
xx = lambda k: mix(L[0], RR[0], k ** 1.25)
pt = lambda k, v: (mix(L[0], RR[0], k), mix(ob(k), un(k), v))
poly(pt(0, 0), pt(1, 0), pt(1, 1), pt(0, 1), f="#fff")
poly((274, 236), (458, 141), (498, 152), pt(1, .05), pt(0, .09), f=N)         # Dachkante, dunkle Untersicht
poly((274, 232), (452, 139), (500, 139), (500, 150), (462, 146), (274, 243), f="#fff", s=2.8)
poly(pt(.93, .235), pt(.08, .25), pt(.08, 1), pt(.93, 1), f="none", s=2.6)
for a, b in ((.1, .21), (.28, .42), (.52, .71)):
    poly(pt(a, .34), pt(b, .32), pt(b, .66), pt(a, .68), f=N, s=1.5)
    poly(pt(a, .71), pt(b, .69), pt(b, .86), pt(a, .875), f="none", s=2.4)
    m = (a + b) / 2
    poly(pt(m, .70), pt(m, .868), s=2.2, zu=False)
for k in (.24, .46, .8, .87):
    poly(pt(k, .245), pt(k, 1), s=2.6, zu=False)
rect(258, 246, 16, 182, f=N, s=0)

# --- Leitungsbau
rect(-273, 58, 546, 370, s=0, ziel=g)
g.append(f'<rect x="-273" y="58" width="546" height="182" fill="#fff" stroke-width="4"/>')
g.append(f'<rect x="-265" y="66" width="530" height="172" fill="#fff" stroke-width="2.6"/>')
# dunkle Dachuntersicht mit geschwungenem Ausschnitt
g.append(f'<path d="M-258 68H258C196 74 150 96 106 122C80 112 44 102 0 102C-44 102 -80 112 -106 122C-150 96 -196 74 -258 68Z" fill="{N}" stroke-width="2"/>')
g.append(f'<path d="M-78 120C-50 104 50 104 78 120Z" fill="#fff" stroke="none"/>')
for x in (-46, 0, 46):
    g.append(f'<path d="M{x - 4} 102h8v19h-8Z" fill="{N}" stroke="none"/>')
linie(-106, 122, 106, 122, 3, g)
# oberes Geschoss: Glasrotunden, Wandscheiben, Stelen
h.append(f'<path d="M258 70L236 70L214 104V122H240Z" fill="{N}" stroke-width="2"/>')
h.append(f'<path d="M128 118C148 96 190 80 206 90C214 95 216 100 216 106V122H128Z" fill="#fff" stroke-width="2.6"/>')
for x, y in ((146, 107), (163, 98), (180, 92), (197, 90)):
    linie(x, y, x, 122, 2.4)
rect(203, 122, 48, 116)
for y in (160, 198):
    linie(203, y, 251, y)
for y in (134, 172, 210):
    h.append(f'<rect x="212" y="{y - 4}" width="30" height="20" fill="{N}" stroke="none"/>')
rect(176, 122, 22, 116)
rect(148, 130, 22, 108, f="#fff", s=2.6)
h.append(f'<path d="M78 238V132q14 -8 28 0V238Z" fill="#fff" stroke-width="3"/>')
h.append(f'<path d="M108 238V128q10 -6 20 0V238Z" fill="#fff" stroke-width="2.8"/>')
h.append(f'<path d="M30 238V140q13 -8 26 0V238Z" fill="#fff" stroke-width="3"/>')
for y in (146, 168, 190, 212):
    h.append(f'<rect x="3" y="{y}" width="22" height="18" fill="{N}" stroke="none"/>')
for y in (152, 180, 208):
    h.append(f'<rect x="60" y="{y}" width="14" height="22" fill="{N}" stroke="none"/>')
# Gesims und Fensterband
rect(-284, 236, 568, 11, f=N, s=2, ziel=g)
rect(-273, 247, 546, 31, ziel=g)
for k in range(1, 7):
    linie(k * 40, 247, k * 40, 278)
linie(0, 247, 0, 278, 2.4, g)
rect(-273, 278, 546, 7, f=N, s=1, ziel=g)
# Erdgeschoss: Glasfront, Stelen
for x, w in ((4, 34), (90, 30), (178, 26), (206, 26)):
    for y, hh in ((290, 26), (319, 26), (348, 34), (385, 42)):
        h.append(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" fill="{N}" stroke="none"/>')
for x, w, y in ((44, 24, 285), (72, 12, 285), (124, 22, 277), (152, 20, 285), (240, 18, 285)):
    h.append(f'<path d="M{x} 428V{y}q{w / 2} -5 {w} 0V428Z" fill="#fff" stroke-width="3"/>')
linie(0, 428, 274, 428, 3.2)
# Vordach: geschwungenes Segel
dach = [f'<path d="M-156 346C-96 372 96 372 156 346L158 356L102 388C60 374 -60 374 -102 388L-158 356Z" fill="#fff" stroke-width="3.6"/>']
# Fahnen
fahnen = ""
for s in (-1, 1):
    x = M + s * 240
    fahnen += (f'<path d="M{x} 60V-2" stroke="{N}" stroke-width="6"/><path d="M{x + 3} 2q14 -7 24 0t24 1v30q-13 5 -24 -1t-24 0Z" fill="{N}" stroke="{N}" stroke-width="2"/>')


def baum(x, y, r, hh):
    ob_ = y - hh
    return (f'<path d="M{x} {y - 4}V{B + 6}" stroke-width="9"/><path d="M{x} {ob_}c{r * .5} -8 {r * .95} 8 {r * .92} {hh * .3}c{r * .25} {hh * .3} 0 {hh * .6} {-r * .42} {hh * .68}'
            f'c{-r * .25} 8 {-r * .75} 8 {-r} 0c{-r * .42} {-hh * .08} {-r * .67} {-hh * .38} {-r * .42} {-hh * .68}c{-r * .03} {-hh * .22} {r * .42} {-hh * .38} {r * .92} {-hh * .3}Z" '
            'fill="url(#s)" stroke-width="3.4"/>')


baeume = "".join(baum(*b) for b in ((642, 418, 34, 78), (690, 420, 38, 88), (740, 420, 42, 98), (796, 422, 48, 110), (862, 422, 54, 118)))
# Boden, Vorplatz mit Wasserbecken und Weg
vorn = []
rect(300, 462, 560, 9, f=N, s=0, ziel=vorn)
poly((118, 440), (470, 440), (560, 456), (140, 456), f=N, s=1, ziel=vorn)
poly((176, 478), (640, 478), (760, 500), (212, 500), f=N, s=1, ziel=vorn)
mitte = [f'<path d="M-92 430H92L196 520H-196Z" fill="#fff" stroke-width="3.4"/>']
for y in (444, 458, 474, 492):
    k = (y - 430) / 90
    mitte.append(f'<path d="M{-92 - 104 * k:.1f} {y}H{92 + 104 * k:.1f}" stroke-width="3"/>')
fontaene = "".join(f'<path d="M{x} {y}c0 -{q * 1.3:.0f} {w} -{q * 1.3:.0f} {w} 0Z" fill="#fff" stroke-width="2.6"/>'
                   for x, y, w, q in ((250, 452, 12, 34), (286, 452, 14, 42), (326, 452, 13, 36), (366, 452, 14, 42), (406, 452, 13, 34),
                                      (300, 494, 16, 34), (356, 494, 17, 44), (414, 494, 16, 34), (472, 494, 17, 42), (530, 494, 16, 32)))
boden = f'<path d="M470 {B}H930" stroke-width="5"/>'
rechts = boden + "".join(h) + baeume + "".join(vorn) + fontaene
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -10 {W} {H}" width="{W}" height="{H}"><defs><pattern id="s" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
       f'<rect width="6" height="6" fill="#fff"/><rect width="4.2" height="6" fill="{N}"/></pattern></defs>'
       f'<g fill="none" stroke="{N}" stroke-linejoin="round"><g transform="translate({M} 0)">{"".join(g)}<g>{rechts}</g><g transform="scale(-1 1)">{rechts}</g>{"".join(mitte)}{"".join(dach)}</g>{fahnen}</g></svg>')


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        await pg.set_content(f"<style>*{{margin:0;background:transparent}}</style>{svg}")
        roh = await pg.screenshot(omit_background=True)
        await br.close()
    im = Image.open(io.BytesIO(roh)).convert("RGBA")
    deck = ImageChops.multiply(im.getchannel("A"), im.convert("L").point(lambda v: max(0, min(255, round((255 - v) * 255 / 222)))))      # weiße Flächen → durchsichtig
    im = Image.new("RGBA", im.size, (1, 37, 71, 0))
    im.putalpha(deck)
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
