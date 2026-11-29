"""Logos der Reichsorgane (organe.py): amt_logos/organ<schl>-kopf.png (Emblem, Balken, Name) und emblem<schl>.png (nur Emblem, Aufmacher + Website-Icon).
Aufbau wie werkzeuge/pool_logos.py. Reichsgerichtshof und Streitkräfte: Vorlagen des Nutzers (29.11.2026) in logo_grundlage/.
    .venv/bin/python werkzeuge/organ_logos.py
"""
import asyncio
import base64
import os

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.join(WURZEL, ".browser"))
from playwright.async_api import async_playwright  # noqa: E402

GRUND = os.path.join(HIER, "logo_grundlage")
AUS = os.path.join(WURZEL, "amt_logos")
WEB = "/var/www/imperium/assets/img/"
# Schlüssel: (Bild im Logo, Emblem, Zeilen, Höhe des Bildes im Logo)
ORGANE = {
    # Emblem und Icon des Reichstags kommen seit 29.11.2026 aus reichstag_emblem.py (danach erneut ausführen)
    "reichstag": (os.path.join(GRUND, "adler.png"), WEB + "i9aaec4e5a4cd55cd-1280.webp", ["Der", "Reichstag"], 186),
    "senat": (os.path.join(GRUND, "adler.png"), WEB + "i0ed2170b7ed819f2-1280.webp", ["Der kaiserliche", "Senat"], 186),
    "reichsgerichtshof": (os.path.join(GRUND, "reichsgerichtshof.webp"),) * 2 + (["Der", "Reichsgerichtshof"], 300),
    "stabschefs": (os.path.join(GRUND, "streitkraefte.webp"),) * 2 + (["Die Stabschefs", "der Streitkräfte"], 300),
}


def b64(p):
    with open(p, "rb") as fh:
        return base64.b64encode(fh.read()).decode()


def daten(p):
    return f"data:image/{p.rsplit('.', 1)[1]};base64,{b64(p)}"


def logo(bild, zeilen, hoehe):
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:SS;src:url(data:font/woff2;base64,{b64(os.path.join(GRUND, "source-sans-3.woff2"))});font-weight:200 900}}
html,body{{margin:0;background:transparent}}
#l{{display:inline-flex;align-items:center;padding:0 30px 0 0}}img{{height:{hoehe}px;width:auto;display:block}}
.b{{width:28px;height:226px;margin:0 0 0 44px;background:linear-gradient(#000 0 58%,#fc0 58% 100%);flex:none}}
.t{{font:400 94px/100px SS;color:#000;margin:0 0 0 57px;white-space:nowrap;letter-spacing:-.5px}}
</style><div id="l"><img src="{daten(bild)}"><div class="b"></div><div class="t">{"<br>".join(zeilen)}</div></div>"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 2400, "height": 900})
        for schl, (bild, emblem, zeilen, hoehe) in ORGANE.items():
            for ziel, html in ((f"organ{schl}-kopf.png", logo(bild, zeilen, hoehe)),
                               (f"emblem{schl}.png", "<style>html,body{margin:0;background:transparent}#l{display:inline-block;line-height:0}img{height:560px;width:auto}</style>"
                                f'<div id="l"><img src="{daten(emblem)}"></div>')):
                await pg.set_content(html)
                await pg.evaluate("document.fonts.ready")
                await (await pg.query_selector("#l")).screenshot(path=os.path.join(AUS, ziel), omit_background=True)
                print(ziel)
        # Website-Icons: quadratisch, unverzerrt, transparent
        for schl, (_, emblem, _, _) in ORGANE.items():
            await pg.set_content('<style>html,body{margin:0;background:transparent}#l{width:256px;height:256px;display:grid;place-items:center}img{max-width:256px;max-height:256px}</style>'
                                 f'<div id="l"><img src="{daten(emblem)}"></div>')
            await (await pg.query_selector("#l")).screenshot(path=os.path.join(AUS, f"icon{schl}.png"), omit_background=True)
        await b.close()


asyncio.run(main())
