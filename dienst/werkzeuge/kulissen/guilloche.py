"""Erzeugt die Guilloche-Muster (Rosetten, Wellenbänder) als SVG nach statisch/themen/. Aufruf: python3 guilloche.py"""
import os


def guilloche(farbe, deck=.5, r=96, k=12, d=2):
    """Guilloche-Rosette wie auf Banknoten und Wertpapieren (Überlagerung verschobener Wellenkreise)."""
    import math
    pfade = []
    for mitte, hub, n, kk in ((.74, .25, d * 4, k), (.42, .16, d * 3, k - 3)):
        for j in range(n):
            ph = j * 2 * math.pi / n
            pk = []
            for i in range(0, 241):
                a = 2 * math.pi * i / 240
                q = r * (mitte + hub * math.sin(kk * a + ph))
                pk.append(f"{q * math.cos(a):.1f} {q * math.sin(a):.1f}")
            pfade.append("M" + "L".join(pk) + "Z")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -100 200 200"><path d="{"".join(pfade)}" fill="none" stroke="{farbe}" stroke-opacity="{deck}" stroke-width=".35"/></svg>')


def wellenband(farbe, deck=.55):
    """Guilloche-Band (waagerecht nahtlos, 120 px)."""
    import math
    p = ""
    for j in range(6):
        pk = []
        for i in range(0, 61):
            x = i * 2
            pk.append(f"{x} {10 + 7.5 * math.sin(2 * math.pi * (x / 60) + j * math.pi / 3) * math.cos(2 * math.pi * x / 120 + j * .5):.1f}")
        p += "M" + "L".join(pk)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="20"><path d="{p}" fill="none" stroke="{farbe}" stroke-opacity="{deck}" stroke-width=".6"/></svg>')


ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "statisch", "themen")
for name, inhalt in {"g_gold": guilloche("#9a7a34", .5), "g_gruen": guilloche("#2a6a48", .38), "g_blau": guilloche("#24408a", .34),
                     "w_gold": wellenband("#9a7a34", .75), "w_dunkel": wellenband("#d6b262", .5)}.items():
    with open(os.path.join(ZIEL, name + ".svg"), "w") as f:
        f.write(inhalt)
