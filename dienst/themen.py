"""Themenbasiertes Design des Schatzamt-Portals: „Das Bankhaus“ (seit 26.11.2026, Neubau 29.11.2026).

Jeder Bereich ist ein Raum. Oben die Kulisse (gerendertes Bild: Bankierslampe, Tresor, Schalterhalle …), darunter die Arbeitsfläche, darauf liegt
die Seite (#inhalt) als Blatt; Seitenleiste, Kopf und Tableiste sind Möbel (Holz, Leder, Stahl, Samt) mit Messingbeschlägen.
Räume: schalterhalle=marmor (Geld & Bank), direktion (Mein Teilstaat, Etat, alles Übrige), lesesaal (Statistiken, Etatübersicht, Tarife),
archiv (Verwaltung), schliessfach (Mein Profil, Suche), regie (RP-Leitung), plantisch (Verteidigung), leitwarte (Energie), kontor (Handel),
katalog (Privatbesitz), tresor (Gold), krisenstab (Krisen), planung (Entwicklung).
JEDE Seite des Portals hat einen Raum (Standard: direktion). Glas gibt es im themenbasierten Design nirgends: schatzamt.ant bindet dann
rp_glas.ohne_glas() ein, und hier wird jeder backdrop-filter abgeschaltet.

Bilder: statisch/themen/ – k_<raum>_tag.webp / _abend.webp (2400×520), Materialkacheln *.webp. Alles selbst gerendert:
werkzeuge/kulissen/ (eigener Path-Tracer in C++, Räume in raeume.cpp, Kacheln in texturen.cpp; bauen.sh erzeugt alles neu).
Licht: Abends (20–6 Uhr), im Dunkelmodus oder per Klick auf die Kulisse (Lampe) brennt nur die Lampe (html.th-abend, LAMPE_JS).
Mein Teilstaat → Land bündelt Entwicklung/Energie/Krisen: dort wechselt der Raum mit dem sichtbaren Untertab (:has()).
Dunkelmodus: dunkel.py + DUNKEL hier (Räume in DUNKEL_RAEUME bekommen dunkles Papier, die übrigen bleiben ihr Material bei Abendlicht).

Ein-/Ausschalten: Mein Profil → Darstellung → „Themenbasiertes Design“ (Schlüssel sa_thema, Standard „an“; profil_sa.thema_an).
Alle Regeln beginnen mit dem Bereich „§“ (html:root bzw. html:root:has(...)). SCHNELL ZURÜCK: AKTIV = False + systemctl restart imperium-dienst.
Fassung davor: /root/backup-standarten/*.vor-bankhaus.
"""
import os as _os

AKTIV = True
STANDARD = "direktion"

# Seitenschlüssel (aktiv aus sa.ant) → Raum
SEITEN = {
    "sa-verteidigung": "plantisch", "sa-rp-katalog": "plantisch",
    "sa-energie": "leitwarte", "sa-rp-energie": "leitwarte",
    "sa-handel": "kontor", "sa-rp-handel": "kontor", "sa-rp-foerder": "kontor",
    "sa-besitz": "katalog", "sa-rp-besitz": "katalog",
    "sa-gold": "tresor",
    "sa-krisen": "krisenstab",
    "sa-entwicklung": "planung",
    # Geld & Bank: Schalterhalle aus Marmor (schwarz/weiß)
    "sa-start": "marmor", "sa-konto": "marmor", "sa-ueberweisen": "marmor", "sa-steuern": "marmor", "sa-gehalt": "marmor", "sa-gewerbe": "marmor",
    "sa-bankkarte": "marmor", "sa-finanzen": "marmor", "sa-staatshaushalt": "marmor", "sa-etats": "marmor", "sa-notlage": "marmor", "sa-ts-fin": "marmor",
    "sa-amt-konten": "marmor", "sa-amt-geld": "marmor", "sa-amt-bankkarten": "marmor", "sa-amt-besoldung": "marmor", "sa-amt-steuern": "marmor", "sa-rp-konten": "marmor",
    # Nachschlagen
    "sa-etatuebersicht": "lesesaal", "sa-statistiken": "lesesaal", "sa-tarife": "lesesaal",
    # Verwaltung
    "sa-amt": "archiv", "sa-amt-gewerbe": "archiv", "sa-amt-protokoll": "archiv", "sa-amt-tarife": "archiv", "sa-rp-protokoll": "archiv",
    # Persönliches
    "sa-profil": "schliessfach", "sa-suche": "schliessfach",
    # RP-Leitung
    "sa-rp": "regie", "sa-rp-faelle": "regie", "sa-rp-konfig": "regie", "sa-rp-stell": "regie", "sa-rp-teilstaaten": "regie",
}
# Seiten mit Untertabs: Raum je sichtbarem Abschnitt
UNTERTABS = {"sa-ts-land": {"entwicklung": "planung", "energie": "leitwarte", "krisen": "krisenstab"}}
# Vollbildseiten mit eigener Gestaltung (Einführung): kein Raum
OHNE = {"sa-willkommen"}

NAMEN = {"marmor": "Schalterhalle (Geld & Bank)", "direktion": "Direktion (Mein Teilstaat, Etat)", "lesesaal": "Lesesaal (Statistiken, Etatübersicht)", "archiv": "Aktenkammer (Verwaltung)",
         "schliessfach": "Schließfachraum (Profil, Suche)", "regie": "Regie (RP-Leitung)", "plantisch": "Plantisch (Verteidigung)", "leitwarte": "Leitwarte (Energie)",
         "kontor": "Handelskontor (Handel)", "katalog": "Auktionshaus (Privatbesitz)", "tresor": "Tresor (Goldreserven)", "krisenstab": "Lagezentrum (Krisen)", "planung": "Planungsbüro (Entwicklung)"}

_STAT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "statisch")


def statisch_url(name):
    return f"/schatzamt/statisch/{name}?v={int(_os.path.getmtime(_os.path.join(_STAT, name)))}"


def _bild(name):
    return f"url('{statisch_url(name)}')"


def _kachel(name, groesse=512):
    return f"{_bild('themen/' + name + '.webp')} 0 0/{groesse}px {groesse}px"


MARMOR = _bild("marmor.jpg")
MARMOR_DUNKEL_URL = _bild("marmor_dunkel.jpg")   # invertiert, für den Dunkelmodus (dunkel.py) und die schwarzen Marmormöbel
ANTIQUA = '"IG Antiqua","EB Garamond",Garamond,Georgia,"Times New Roman",serif'
SCHREIBMASCHINE = '"Courier New",Courier,"Nimbus Mono PS","Liberation Mono",monospace'
SCHMAL = '"Arial Narrow","Roboto Condensed","Nimbus Sans Narrow","Helvetica Neue",Arial,sans-serif'
SERIF = ANTIQUA
ANZEIGE = 'ui-monospace,"SF Mono",Menlo,Consolas,"DejaVu Sans Mono",monospace'


def _svg(s):
    return "url(\"data:image/svg+xml," + s.replace("#", "%23").replace('"', "'").replace("\n", "") + "\")"


HOEHENLINIEN = _svg("""<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420"><g fill="none" stroke="#7a5a2a" stroke-opacity=".2" stroke-width="1.2">
<path d="M120 200c40-70 160-80 210-30s20 130-60 140-190-40-150-110z"/><path d="M150 205c30-45 120-52 160-20s15 90-45 96-145-28-115-76z"/>
<path d="M185 208c20-24 75-28 100-10s8 50-28 54-90-16-72-44z"/><path d="M450 90c60-30 150 10 150 80s-90 110-160 80-50-140 10-160z"/>
<path d="M470 110c40-18 100 8 100 55s-60 72-105 52-35-92 5-107z"/><path d="M495 130c18-8 50 4 50 28s-30 36-52 26-18-46 2-54z"/>
<path d="M-20 360c120-40 260 30 380 0s220-60 300-20"/><path d="M-20 392c120-40 260 30 380 0s220-60 300-20"/></g></svg>""")

KOMPASS = _svg("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-50 -50 100 100"><g fill="none" stroke="#3a3a28" stroke-width=".8"><circle r="44"/><circle r="40"/>
<path d="M0-44V-40M0 40V44M-44 0H-40M40 0H44M31 31l-3-3M-31-31l3 3M31-31l-3 3M-31 31l3-3"/></g>
<g fill="#3a3a28"><path d="M0-34 5 0 0 34-5 0z"/><path d="M-34 0 0-4 34 0 0 4z" opacity=".55"/></g><path d="M0-34 5 0H-5z" fill="#8f2a1c"/>
<text y="-20" font-size="9" text-anchor="middle" font-family="monospace" font-weight="700" fill="#3a3a28">N</text></svg>""")


def _schraube(pos, hell="#fff3c9", mitte="#b98d3c", dunkel="#5c3f12", g=12):
    """Schlitzschraube (Messing oder Stahl)."""
    s = _svg(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs><radialGradient id="g" cx=".35" cy=".28" r=".85"><stop offset="0" stop-color="{hell}"/><stop offset=".5" stop-color="{mitte}"/>'
             f'<stop offset="1" stop-color="{dunkel}"/></radialGradient></defs><circle cx="12" cy="12.6" r="11" fill="#000" fill-opacity=".35"/><circle cx="12" cy="12" r="10.5" fill="url(#g)"/>'
             f'<path d="M5 17 17.6 5.2 19 6.6 6.4 18.6z" fill="{dunkel}"/><path d="M6.4 18.6 19 6.6l.6.7L7 19.4z" fill="{hell}" fill-opacity=".6"/></svg>')
    return f"{s} {pos}/{g}px {g}px no-repeat"


def _schrauben(*a):
    return ",".join(_schraube(p, *a) for p in ("top 9px left 9px", "top 9px right 9px", "bottom 9px left 9px", "bottom 9px right 9px"))


SCHRAUBEN_STAHL = _schrauben("#fff", "#9aa3a8", "#4a5156", 13)
MESSING = f"linear-gradient(180deg,rgba(255,246,214,.8),rgba(255,226,150,.12) 38%,rgba(60,34,4,.34)),{_kachel('messing', 320)}"
CHROM = f"linear-gradient(180deg,rgba(255,255,255,.85),rgba(255,255,255,.1) 42%,rgba(20,26,30,.28)),{_kachel('stahl_hell', 320)}"
SCHWARZ_MARMOR = f"linear-gradient(rgba(10,10,11,.45),rgba(10,10,11,.45)),{MARMOR_DUNKEL_URL} 0 0/820px 820px"

BESCHLAG = {   # Metall der Beschläge: Fläche, Schrift darauf, Kante hell/dunkel, Schriftfarbe auf Möbeln (Gravur)
    "messing": dict(flaeche=MESSING, text="#2c1c05", hell="#f1d68c", dunkel="#6e4a14", gravur="#e7c981", schraube=("#fff3c9", "#b98d3c", "#5c3f12")),
    "chrom": dict(flaeche=CHROM, text="#15191c", hell="#f4f6f7", dunkel="#59636a", gravur="#dfe5e8", schraube=("#fff", "#9aa3a8", "#4a5156")),
}

# ---------------------------------------------------------------- gemeinsamer Aufbau
BASIS = """
§{background:var(--th-vignette),var(--th-tisch);min-height:100%;--kulisse:clamp(150px,calc((100vw - 252px)*.185),330px);--kopf-h:56px;color-scheme:light;
 --glas:var(--th-karte);--glas-kopf:transparent;--glas-leiste:transparent;--glas-blatt:transparent;--glas-sheet:var(--th-sheet);--glas-dicht:transparent;--glas-rand:var(--linie);--glas-linie:var(--linie);--glas-schatten:0 0 transparent;--glas-licht:0 0 transparent;--glas-blur:none;
 --th-vignette:linear-gradient(90deg,rgba(0,0,0,.28),transparent 14% 86%,rgba(0,0,0,.34))}
§ *,§ *::before,§ *::after,§ dialog::backdrop{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
§ body{background:transparent;background-image:none;min-height:100vh}
§ ::selection{background:var(--th-kante-hell);color:#000}
/* ---- Möbel: Seitenleiste als Schrank, Kopf als Gesims */
§ body .seite{background:linear-gradient(90deg,rgba(255,255,255,.05),transparent 8% 88%,rgba(0,0,0,.42)),linear-gradient(180deg,rgba(0,0,0,.08),rgba(0,0,0,.32)),var(--th-holz);border:0;color:var(--th-nav-text);scrollbar-color:var(--th-kante-dunkel) transparent}
§ body .kopf{background:linear-gradient(180deg,rgba(255,255,255,.12),transparent 22%,rgba(0,0,0,.35)),var(--th-holz);border:0;color:var(--th-nav-text);
 box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 1px 0 var(--th-kante-dunkel),0 3px 0 var(--th-kante-hell),0 4px 0 var(--th-kante-dunkel),0 8px 18px rgba(0,0,0,.5)}
@media (min-width:801px){
 § body .seite{top:0;height:100vh;margin:0;border-radius:0;padding:16px 16px 12px 14px;z-index:16;box-shadow:inset -1px 0 0 rgba(0,0,0,.6),1px 0 0 var(--th-kante-dunkel),4px 0 0 var(--th-kante-hell),5px 0 0 var(--th-kante-dunkel),10px 0 26px rgba(0,0,0,.5)}
 § body .kopf{top:0;margin:0;border-radius:0;min-height:var(--kopf-h);height:var(--kopf-h);padding:0 20px 0 30px}
 § body .kopf::before{content:var(--th-raum);font:500 21px/1 var(--th-raum-schrift);letter-spacing:.05em;color:var(--th-gravur);text-shadow:0 -1px 0 rgba(0,0,0,.75),0 1px 0 rgba(255,255,255,.1);white-space:nowrap}
}
/* Logo als Emailleschild */
§ body .seite .logo,§ body .kopf .logo{background:linear-gradient(180deg,#fffdf6,#efe8d6);border-radius:3px;box-shadow:0 0 0 1px var(--th-kante-dunkel),0 0 0 3px var(--th-kante-hell),0 0 0 4px var(--th-kante-dunkel),0 5px 12px rgba(0,0,0,.55),inset 0 2px 5px rgba(120,90,30,.22)}
§ body .seite .logo{margin:2px 4px 18px;padding:9px 10px}
§ body .kopf .logo{padding:3px 7px}§ body .kopf .logo img{height:28px}
§ body .seite .gruppe-titel{font:500 13.5px/1 var(--th-titel-nav,var(--th-raum-schrift));letter-spacing:.06em;text-transform:none;color:var(--th-gravur);padding:12px 8px 6px;margin:0 2px 3px;text-shadow:0 -1px 0 rgba(0,0,0,.7);border-bottom:1px solid rgba(0,0,0,.5);box-shadow:0 1px 0 rgba(255,255,255,.09)}
§ body .seite a.ein{color:var(--th-nav-text);border-radius:3px;font-size:14.5px;text-shadow:0 1px 1px rgba(0,0,0,.45);transition:background .18s,color .18s}
§ body .seite a.ein .icon{color:var(--th-gravur);opacity:.85}
§ body .seite a.ein:hover{background:rgba(0,0,0,.26);color:#fff;box-shadow:inset 0 1px 3px rgba(0,0,0,.45),0 1px 0 rgba(255,255,255,.07)}
§ body .seite a.ein.aktiv{background:var(--th-beschlag);color:var(--th-beschlag-text);text-shadow:0 1px 0 rgba(255,255,255,.4);font-weight:650;border-radius:3px;
 box-shadow:inset 0 1px 0 rgba(255,255,255,.65),inset 0 0 0 1px var(--th-kante-dunkel),0 3px 8px rgba(0,0,0,.5)}
§ body .seite a.ein.aktiv .icon{color:var(--th-beschlag-text);opacity:1}
§ body .seite a.ein.aktiv::after{content:"";position:absolute;right:7px;top:50%;width:9px;height:9px;margin-top:-4.5px;background:var(--th-schraube) center/9px 9px no-repeat}
§ body .seite .fuss{border-top:1px solid rgba(0,0,0,.5);box-shadow:inset 0 1px 0 rgba(255,255,255,.09)}
§ body .seite .fuss a.ein{color:var(--th-nav-text)}
§ body .seite .konto-text b{color:#fff}§ body .seite .konto-text small{color:var(--th-gravur)}
§ body .seite .avatar{background:var(--th-beschlag);color:var(--th-beschlag-text);box-shadow:inset 0 1px 0 rgba(255,255,255,.6),0 0 0 1px var(--th-kante-dunkel),0 2px 6px rgba(0,0,0,.5)}
§ body .seite .knopf-rund,§ body .kopf .knopf-rund{color:var(--th-gravur)}
§ body .seite .knopf-rund:hover,§ body .kopf .knopf-rund:hover{background:rgba(0,0,0,.3);color:#fff}
§ body .zahl{border-radius:3px}
§ body .kopf .krumen,§ body .kopf .krumen *{color:var(--th-gravur)}
/* Kippschalter Staatl./Privat */
§ body .sa-modus{background:rgba(0,0,0,.42);border:0;border-radius:4px;padding:3px;box-shadow:inset 0 2px 5px rgba(0,0,0,.7),0 1px 0 rgba(255,255,255,.12)}
§ body .sa-modus a{color:var(--th-nav-text);border-radius:3px}
§ body .sa-modus a.aktiv,§ body .sa-modus a.aktiv:hover{color:var(--th-beschlag-text)}
§ body .sa-modus .pille{background:var(--th-beschlag);border-radius:3px;box-shadow:inset 0 1px 0 rgba(255,255,255,.65),0 0 0 1px var(--th-kante-dunkel),0 2px 5px rgba(0,0,0,.5)}
§ body .rp-ooc{background:#7d1519;color:#fff;border:0;border-radius:2px;box-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 1px 3px rgba(0,0,0,.5)}
/* Suche: Elfenbeinfeld im Beschlag */
§ body .kopf input[type=search]{background:linear-gradient(180deg,#efe6d0,#fbf6e8);border:0;border-radius:3px;color:#231a0c;box-shadow:inset 0 2px 4px rgba(70,45,10,.35),0 0 0 1px var(--th-kante-dunkel),0 0 0 3px var(--th-kante-hell),0 0 0 4px var(--th-kante-dunkel)}
§ body .kopf input[type=search]:focus{background:#fffdf6;box-shadow:inset 0 1px 3px rgba(70,45,10,.3),0 0 0 1px var(--th-kante-dunkel),0 0 0 3px #fff3cf,0 0 0 4px var(--th-kante-dunkel)}
§ body .kopf input[type=search]::placeholder{color:#8a7a5c}
§ body .kopf form.suche .sv{background:#fbf6e8;border:1px solid var(--th-kante-dunkel);border-radius:3px;box-shadow:0 14px 34px rgba(0,0,0,.5)}
§ body .kopf form.suche .sv a{color:#231a0c;border-color:#e4d8ba}§ body .kopf form.suche .sv a small,§ body .kopf form.suche .sv p{color:#6e5f45}
§ body .kopf form.suche .sv a:hover,§ body .kopf form.suche .sv a.fokus{background:#f0e4c6}
/* ---- Kulisse */
§ .spalte{position:relative;isolation:isolate}
§ .spalte::before,§ .spalte::after{content:"";position:absolute;left:0;right:0;top:var(--kopf-h);height:var(--kulisse);z-index:-1;background:var(--th-kulisse-tag) 100% 38%/cover no-repeat;
 box-shadow:0 1px 0 rgba(255,255,255,.14),0 16px 30px rgba(0,0,0,.45);transition:opacity .45s cubic-bezier(.3,0,.2,1);pointer-events:none}
§ .spalte::after{background-image:var(--th-kulisse-abend);opacity:0}
§.th-abend .spalte::after{opacity:1}
§ .th-lampe{all:unset;position:absolute;right:0;top:var(--kopf-h);width:46%;height:calc(var(--kulisse) - 20px);z-index:1;cursor:pointer;-webkit-tap-highlight-color:transparent}
§ .th-lampe:focus-visible{outline:2px solid var(--th-kante-hell);outline-offset:-6px}
/* ---- Blatt */
§ #inhalt{position:relative;width:auto;min-width:0;background:var(--th-schein),var(--th-blatt);border:var(--th-blatt-rand);border-radius:var(--th-radius);box-shadow:var(--th-blatt-schatten);outline:var(--th-rahmen);outline-offset:var(--th-rahmen-ab);
 margin:calc(var(--kulisse) - 22px) 26px 40px 30px;padding:34px 38px 60px;color:var(--ink);font-family:var(--th-text);max-width:1240px;z-index:2;
 --th-schein:radial-gradient(70% 420px at 78% -40px,rgba(255,232,176,.55),transparent 72%)}
§.th-abend #inhalt{--th-schein:radial-gradient(80% 560px at 78% -60px,rgba(255,206,120,.34),transparent 70%),linear-gradient(90deg,rgba(30,18,6,.16),transparent 70%)}
§.th-abend{--th-vignette:linear-gradient(rgba(8,5,2,.5),rgba(8,5,2,.5))}
/* Namensschild am oberen Blattrand */
§ #inhalt::before{content:var(--th-marke);position:absolute;right:34px;top:-15px;font:700 14.5px/1 var(--th-marke-schrift);letter-spacing:.02em;color:#1d1203;padding:9px 30px;white-space:nowrap;border-radius:3px;
 background:var(--th-schraube) 8px 50%/10px 10px no-repeat,var(--th-schraube) calc(100% - 8px) 50%/10px 10px no-repeat,linear-gradient(rgba(255,246,220,.28),rgba(255,246,220,.28)),var(--th-beschlag);text-shadow:0 1px 0 rgba(255,255,255,.5);
 box-shadow:inset 0 1px 0 rgba(255,255,255,.7),inset 0 0 0 1px var(--th-kante-dunkel),0 4px 10px rgba(0,0,0,.42)}
§ #inhalt h1{font-family:var(--th-titel);font-size:var(--th-titel-groesse,31px);font-weight:var(--th-titel-gewicht,600);letter-spacing:var(--th-titel-sperr);text-transform:var(--th-titel-gross);color:var(--th-titel-farbe);line-height:1.15;font-feature-settings:"lnum"}
§ #inhalt h2,§ #inhalt .ts-tabteil>h3{font-family:var(--th-titel);color:var(--th-titel-farbe);font-size:19px;font-weight:600;letter-spacing:.01em;text-transform:none;border-bottom:var(--th-h2-linie);padding-bottom:6px}
§ #inhalt h3{color:var(--ink)}
§ #inhalt .az,§ #inhalt .sa-krumen,§ #inhalt .sa-krumen a,§ #inhalt .sa-hinweis,§ #inhalt .sa-bereich-name{color:var(--grau)}
§ #inhalt a:not([class]){color:var(--akzent)}
/* Karten */
§ #inhalt .kennzahlen>div,§ #inhalt .sa-karte,§ #inhalt .ts-karte,§ #inhalt .sa-erkl,§ #inhalt details.sa-auf,§ #inhalt .rp-kachel,§ #inhalt .pb-karte,§ #inhalt .pf-karte,§ #inhalt .sa-pruef,§ #inhalt .rs-block,§ #inhalt .rt-karten a,
§ #inhalt .sa-schnell a,§ #inhalt .sa-todo>div,§ #inhalt .zf-kopf,§ #inhalt .ts-tabs .ts-tabteil>.ts-karte,§ #inhalt .hinweis,§ #inhalt .st-karte,§ #inhalt .rp-staat,§ #inhalt .rp-massnahme,§ #inhalt .kr-fall,§ #inhalt .kr-opt,§ #inhalt .en-modul,§ #inhalt .en-effekte div,§ #inhalt .en-rueck,§ #inhalt .ee-lage,§ #inhalt .mw-staat,§ #inhalt .zf-live,§ #inhalt .sv-liste,§ #inhalt .bk-daten,§ #inhalt .ep-hf,§ #inhalt .ep-sticky{
 background:var(--th-karte);border:var(--th-karte-rand);border-radius:var(--th-karte-radius);box-shadow:var(--th-karte-schatten);color:var(--ink)}
§ #inhalt .hinweis{border-left:4px solid var(--akzent)}§ #inhalt .hinweis.fehler{border-left-color:var(--rot)}
§ #inhalt .sa-todo>div.warn{border-left:4px solid var(--akzent)}
§ #inhalt .warnung{border-radius:3px}
§ #inhalt .rp-kachel,§ #inhalt a.ts-karte,§ #inhalt .sa-schnell a,§ #inhalt .rp-staat,§ #inhalt .kennzahlen>div{transition:transform .2s cubic-bezier(.2,.8,.2,1),box-shadow .2s}
§ #inhalt .rp-kachel:hover,§ #inhalt .kz-links>div:has(a):hover,§ #inhalt a.ts-karte:hover,§ #inhalt .sa-schnell a:hover,§ #inhalt .rp-staat:hover{background:var(--th-karte-hover);border:var(--th-karte-rand);transform:translateY(-2px);box-shadow:var(--th-karte-schatten),0 12px 22px rgba(0,0,0,.16)}
§ #inhalt .rp-kachel .icon,§ #inhalt .ts-karte .icon,§ #inhalt .sa-schnell .icon,§ #inhalt .st-karte .icon{color:var(--th-symbol,var(--akzent))}
§ #inhalt .rp-kachel.gefahr .icon{color:var(--rot)}
/* Kennzahlen: Schauschild mit Beschlagrahmen */
§ #inhalt .kennzahlen{gap:14px;margin:16px 0}
§ #inhalt .kennzahlen>div{padding:15px 18px 13px;border-radius:3px;min-width:0}
§ #inhalt .kennzahlen b{font-family:var(--th-zahl);color:var(--th-zahl-farbe);font-weight:var(--th-zahl-gewicht);font-size:var(--th-zahl-groesse,30px);font-feature-settings:"lnum","tnum";letter-spacing:-.005em;line-height:1.15}
§ #inhalt .kennzahlen>div{overflow-wrap:anywhere;hyphens:auto}
§ #inhalt .kennzahlen>div>span,§ #inhalt .kennzahlen>div>small{color:var(--grau)}
§ #inhalt .sa-saldo{font-family:var(--th-zahl);font-feature-settings:"lnum","tnum";font-weight:600;font-size:38px}
/* Tabellen */
§ #inhalt th{font-family:var(--th-tab-kopf);color:var(--th-tab-kopf-farbe,var(--grau));border-bottom:var(--th-tab-linie);text-transform:none;letter-spacing:.02em;font-size:14.5px;font-weight:600;background:transparent}
§ #inhalt td,§ #inhalt table.daten th{border-bottom:1px solid var(--linie)}
§ #inhalt tbody tr:hover td{background:var(--th-zeile,rgba(120,90,30,.06))}
§ #inhalt td.num,§ #inhalt .num{font-family:var(--th-ziffern);font-feature-settings:"lnum","tnum"}
§ #inhalt td.sa-betrag{font-family:var(--th-ziffern);font-feature-settings:"lnum","tnum"}
/* Reiter: Registerblätter */
§ #inhalt .reiter,§ #inhalt .ts-nav{background:none;border-radius:0;border:0;border-bottom:2px solid var(--th-reiter-aktiv);padding:0;gap:3px;display:flex;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;max-width:100%;box-shadow:none;margin:10px 0 20px;align-items:flex-end}
§ #inhalt .reiter a,§ #inhalt .ts-nav a{color:var(--ink);background:linear-gradient(180deg,rgba(255,255,255,.32),rgba(0,0,0,.05)),var(--th-reiter);border:1px solid var(--th-reiter-rand,rgba(60,40,10,.22));border-bottom:0;border-radius:5px 5px 0 0;padding:8px 14px 7px;margin:4px 0 0;
 font:500 15px/1.2 var(--th-reiter-schrift,var(--th-titel));white-space:nowrap;box-shadow:inset 0 1px 0 rgba(255,255,255,.5);letter-spacing:0;transition:margin .16s,padding .16s,background .16s}
§ #inhalt .reiter a:hover,§ #inhalt .ts-nav a:hover{margin-top:1px;padding-bottom:10px;background:linear-gradient(180deg,rgba(255,255,255,.55),rgba(255,255,255,.1)),var(--th-reiter);color:var(--ink)}
§ #inhalt .reiter a.aktiv,§ #inhalt .ts-nav a.aktiv{background:linear-gradient(180deg,rgba(255,255,255,.16),transparent),var(--th-reiter-aktiv);color:var(--th-reiter-aktiv-text);border-color:transparent;margin-top:0;padding-bottom:11px;font-weight:600;box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 -3px 10px rgba(0,0,0,.14)}
@media (max-width:760px){§ #inhalt .sa-bereich .reiter{-webkit-mask-image:none;mask-image:none;padding-right:0}}
/* Umschalter */
§ #inhalt .ts-modus,§ #inhalt .ep-arten,§ #inhalt .st-leiste{background:var(--th-reiter);border:1px solid var(--th-reiter-rand,rgba(60,40,10,.22));border-radius:4px;box-shadow:inset 0 1px 4px rgba(0,0,0,.16)}
§ #inhalt .ts-modus a,§ #inhalt .ts-modus span,§ #inhalt .ep-arten button,§ #inhalt .st-leiste a{color:var(--ink);border-radius:3px}
§ #inhalt .ts-modus .aktiv,§ #inhalt .ep-arten button[aria-pressed=true],§ #inhalt .st-leiste a.aktiv,§ #inhalt .rp-leiste a.aktiv,§ #inhalt .rw-unter a.aktiv{background:var(--th-reiter-aktiv);color:var(--th-reiter-aktiv-text);border-color:transparent;box-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 1px 3px rgba(0,0,0,.3)}
§ #inhalt .rp-leiste a{border-radius:3px}§ #inhalt .rp-leiste a:hover{background:var(--th-reiter)}
/* Knöpfe */
§ #inhalt .btn,§ #inhalt button.btn{border-radius:4px;padding:9px 17px;font-weight:600}
§ #inhalt .btn.klein{padding:5px 11px}
§ #inhalt .btn:not(.zweit):not(.gefahr),§ #inhalt button.btn:not(.zweit):not(.gefahr){background:linear-gradient(180deg,rgba(255,255,255,.2),rgba(255,255,255,.02) 46%,rgba(0,0,0,.18)),var(--th-knopf);color:var(--th-knopf-text);border:1px solid var(--th-kante-dunkel);
 box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--th-kante-hell) 62%,transparent),0 3px 7px rgba(0,0,0,.32);text-shadow:0 -1px 0 rgba(0,0,0,.4)}
§ #inhalt .btn:hover{filter:brightness(1.1)}§ #inhalt .btn:active{transform:translateY(1px)}
§ #inhalt .btn.zweit,§ #inhalt .btn.gefahr,§ #inhalt .rp-chip,§ #inhalt .pb-chips a,§ #inhalt .hd-chips a,§ #inhalt .rs-chips a,§ #inhalt .fz-wahl a{background:linear-gradient(180deg,rgba(255,255,255,.6),rgba(0,0,0,.04)),var(--th-karte-flach);border:1px solid var(--th-karte-kante);color:var(--ink);border-radius:4px;box-shadow:inset 0 1px 0 rgba(255,255,255,.7),0 1px 3px rgba(0,0,0,.16)}
§ #inhalt .btn.gefahr{color:var(--rot)}
§ #inhalt .rp-chip.aktiv,§ #inhalt .pb-chips a.aktiv,§ #inhalt .hd-chips a.aktiv,§ #inhalt .rs-chips a.aktiv,§ #inhalt .fz-wahl a.aktiv{background:var(--th-reiter-aktiv);color:var(--th-reiter-aktiv-text);border-color:transparent}
§ #inhalt .rp-chip.aktiv *,§ #inhalt .pb-chips a.aktiv *{color:inherit}
/* Felder: Formularzeilen */
§ #inhalt input[type=text],§ #inhalt input[type=search],§ #inhalt input[type=number],§ #inhalt input[type=date],§ #inhalt input[type=password],§ #inhalt input[type=file],§ #inhalt select,§ #inhalt textarea{background-color:var(--th-feld);border:1px solid var(--th-karte-kante);border-radius:3px;color:var(--ink);box-shadow:inset 0 1px 3px rgba(0,0,0,.12)}
§ #inhalt input:focus,§ #inhalt select:focus,§ #inhalt textarea:focus{background-color:var(--th-feld);border-color:var(--akzent);box-shadow:inset 0 1px 2px rgba(0,0,0,.08),0 0 0 3px color-mix(in srgb,var(--akzent) 18%,transparent)}
§ #inhalt label{color:var(--grau)}
§ #inhalt input[type=checkbox],§ #inhalt input[type=radio],§ #inhalt input[type=range]{accent-color:var(--th-reiter-aktiv)}
§ #inhalt .pf-links a{background:linear-gradient(180deg,rgba(255,255,255,.5),rgba(0,0,0,.03)),var(--th-karte-flach);border:1px solid var(--th-karte-kante);border-radius:3px;color:var(--ink);box-shadow:none}
/* Vermerke als Stempel */
§ #inhalt .status{background:transparent;border:1.5px solid currentColor;border-radius:3px;padding:1px 7px;font:700 12px/1.4 var(--th-stempel,var(--schrift));letter-spacing:.04em;box-shadow:inset 0 0 0 1px rgba(255,255,255,.25);opacity:.92}
§ #inhalt .status.s-ok{color:var(--ok)}§ #inhalt .status.s-offen{color:var(--warn)}§ #inhalt .status.s-nein{color:var(--rot)}
/* Fenster: Formularbogen im Beschlagrahmen */
§ #inhalt dialog,§ #inhalt dialog.rp-sheet{background:var(--th-sheet);font-family:var(--th-text);color:var(--ink);border:1px solid var(--th-kante-dunkel);border-radius:5px;box-shadow:0 0 0 3px var(--th-kante-hell),0 0 0 4px var(--th-kante-dunkel),0 30px 90px rgba(0,0,0,.6)}
§ #inhalt dialog::backdrop{background:rgba(12,8,4,.62)}
§ #inhalt .rp-sheet-kopf{background:linear-gradient(180deg,rgba(255,255,255,.1),rgba(0,0,0,.3)),var(--th-holz);border-bottom:1px solid var(--th-kante-dunkel);color:var(--th-nav-text)}
§ #inhalt .rp-sheet-titel{color:var(--th-gravur);font:600 18px/1.2 var(--th-raum-schrift)}
§ #inhalt .rp-sheet-kopf .knopf-rund{color:var(--th-gravur)}§ #inhalt .rp-sheet-kopf .knopf-rund:hover,§ #inhalt .rp-sheet-kopf .knopf-rund:focus-visible{background:rgba(0,0,0,.32);outline-color:var(--th-kante-hell);color:#fff}
§ #inhalt .rp-sheet-kopf::before{background:rgba(255,255,255,.35)!important}
§ #inhalt .rp-ac{background:var(--th-karte-flach);border:1px solid var(--th-karte-kante);border-radius:3px;box-shadow:0 12px 28px rgba(0,0,0,.28)}
§ #inhalt .ts-schritt>span{background:var(--th-beschlag);color:var(--th-beschlag-text);box-shadow:inset 0 1px 0 rgba(255,255,255,.6),0 0 0 1px var(--th-kante-dunkel),0 2px 4px rgba(0,0,0,.3);font-family:var(--th-titel)}
/* ---- Handy */
§ body .schleier{background:rgba(8,5,2,.6)}
@media (max-width:800px){
 §{--kulisse:124px;--kopf-h:calc(56px + env(safe-area-inset-top))}
 § body{padding-bottom:calc(var(--tab) + 14px + env(safe-area-inset-bottom))}
 § body .kopf{border-radius:0;margin:0}
 § body .kopf.suche-offen form.suche{background:var(--th-holz);border:0;padding:10px 12px 14px}
 § #inhalt{margin:calc(var(--kulisse) - 14px) 9px 22px;padding:26px 20px 44px}
 § #inhalt::before{right:50%;transform:translateX(50%);top:-13px;font-size:12px;padding:7px 24px}
 § #inhalt h1{font-size:26px}
 § #inhalt .zf-tab{font-size:13px}§ #inhalt .zf-tab th{font-size:12.5px;white-space:normal}§ #inhalt .zf-tab td,§ #inhalt .zf-tab th{padding-left:0;padding-right:6px}
 § #inhalt .kennzahlen>div{padding:13px 14px 11px}
 § #inhalt .kennzahlen b{font-size:min(23px,17.5cqi)!important}
 § .th-lampe{width:60%}
 § .spalte::before,§ .spalte::after{background-position:86% 42%}
 § body .tableiste{left:0;right:0;bottom:0;height:calc(var(--tab) + env(safe-area-inset-bottom));padding:0 6px env(safe-area-inset-bottom);border:0;border-radius:0;background:linear-gradient(180deg,rgba(255,255,255,.12),rgba(0,0,0,.3)),var(--th-holz);
  box-shadow:0 -1px 0 var(--th-kante-dunkel),0 -3px 0 var(--th-kante-hell),0 -4px 0 var(--th-kante-dunkel),0 -10px 24px rgba(0,0,0,.45)}
 § body .tableiste a,§ body .tableiste button{color:var(--th-nav-text);border-radius:4px;margin:6px 1px}
 § body .tableiste .icon{color:var(--th-gravur)}
 § body .tableiste .aktiv{background:var(--th-beschlag);color:var(--th-beschlag-text);box-shadow:inset 0 1px 0 rgba(255,255,255,.65),0 0 0 1px var(--th-kante-dunkel),0 2px 6px rgba(0,0,0,.5)}
 § body .tableiste .aktiv .icon{color:var(--th-beschlag-text)}
 § body .seite{border-radius:8px 8px 0 0;box-shadow:0 -1px 0 var(--th-kante-dunkel),0 -4px 0 var(--th-kante-hell),0 -5px 0 var(--th-kante-dunkel),0 -18px 50px rgba(0,0,0,.6)}
 § body .blatt-kopf{background:transparent;position:relative;color:var(--th-gravur)}§ body .blatt-kopf b{font:600 20px/1 var(--th-raum-schrift)}
 § body .blatt-kopf::before{background:rgba(255,255,255,.35)}
 § #inhalt dialog.rp-sheet{border-radius:6px 6px 0 0}
}
@media (min-width:801px) and (max-width:1400px){§ #inhalt{margin-left:20px;margin-right:16px;padding-left:26px;padding-right:26px}§ #inhalt table{font-size:14px}§ #inhalt th{font-size:13.5px}§ #inhalt .ep-raster{gap:18px;grid-template-columns:minmax(220px,300px) 1fr}§ #inhalt .ep-tab{font-size:13.5px}§ #inhalt .ep-tab th,§ #inhalt .ep-tab td{padding-right:7px}}
§ #inhalt .ep-rl,§ #inhalt .st-leer,§ #inhalt .wk-marke,§ #inhalt .wk-ausg{border-radius:4px}
@media print{§,§ #inhalt{background:#fff!important}§ .spalte::before,§ .spalte::after,§ .th-lampe,§ #inhalt::before{display:none}§ #inhalt{margin:0;border:0;box-shadow:none}}
"""

SCHRIFTEN = (f"@font-face{{font-family:'IG Antiqua';src:{_bild('themen/eb-garamond.woff2')} format('woff2');font-weight:400 800;font-style:normal;font-display:swap}}"
             f"@font-face{{font-family:'IG Antiqua';src:{_bild('themen/eb-garamond-italic.woff2')} format('woff2');font-weight:400 800;font-style:italic;font-display:swap}}")

# ---------------------------------------------------------------- Räume
_PAPIER_SCHATTEN = "0 1px 0 #fffaf0 inset,0 1px 1px rgba(0,0,0,.4),0 4px 0 -1px #e9dfc6,0 5px 1px -1px rgba(0,0,0,.35),0 8px 0 -2px #ddd1b4,0 9px 2px -2px rgba(0,0,0,.4),0 26px 60px rgba(0,0,0,.5)"
_RAHMEN_GOLD = "3px double rgba(150,112,40,.62)"   # Zierrahmen des Blatts (outline)


def _raum(raum, marke, kulisse, holz, tisch, blatt, beschlag="messing", nav_text="#f1e4cb", **v):
    """Baut die CSS-Variablen eines Raums; v überschreibt die Papier-Standardwerte (Unterstrich statt Bindestrich)."""
    b = BESCHLAG[beschlag]
    w = {"raum": f'"{raum}"', "marke": f'"{marke}"', "kulisse-tag": _bild(f"themen/k_{kulisse}_tag.webp"), "kulisse-abend": _bild(f"themen/k_{kulisse}_abend.webp"),
         "holz": holz, "tisch": tisch, "blatt": blatt, "beschlag": b["flaeche"], "beschlag-text": b["text"], "kante-hell": b["hell"], "kante-dunkel": b["dunkel"], "gravur": b["gravur"],
         "schraube": _schraube("0 0", *b["schraube"]).rsplit(" 0 0/", 1)[0], "nav-text": nav_text, "raum-schrift": ANTIQUA, "marke-schrift": ANTIQUA,
         "blatt-rand": "0", "radius": "2px", "rahmen": _RAHMEN_GOLD, "rahmen-ab": "-11px", "blatt-schatten": _PAPIER_SCHATTEN, "text": "inherit",
         "titel": ANTIQUA, "titel-sperr": "0", "titel-gross": "none", "titel-farbe": "#2a1c0c", "h2-linie": "1px solid rgba(150,112,40,.6)",
         "zahl": ANTIQUA, "zahl-farbe": "#2a1c0c", "zahl-gewicht": "600", "ziffern": "inherit", "tab-kopf": ANTIQUA, "tab-linie": "3px double rgba(110,78,24,.75)",
         "karte-flach": "#fdf8ea", "karte-kante": "rgba(130,96,36,.42)", "karte": "linear-gradient(180deg,#fffcf2,#f8f0dc)", "karte-hover": "#fffdf6", "karte-rand": "1px solid rgba(130,96,36,.42)", "karte-radius": "3px",
         "karte-schatten": "inset 0 1px 0 #fff,inset 0 0 0 3px rgba(255,255,255,.35),inset 0 0 0 4px rgba(150,112,40,.16),0 2px 5px rgba(60,36,6,.16)",
         "reiter": "#e6d8b6", "reiter-aktiv": "#4a1f10", "reiter-aktiv-text": "#f6e6c2", "knopf": "#4a1f10", "knopf-text": "#f8e9c8", "feld": "#fffdf5", "sheet": "#faf3e0"}
    w.update({k.replace("_", "-"): x for k, x in v.items()})
    return ";".join(f"--th-{k}:{x}" for k, x in w.items())


_TINTE = "--ink:#2a2014;--grau:#6d5d45;--linie:rgba(110,80,30,.22);--akzent:#7a3416;--ok:#2c6a30;--rot:#9b1c1c;--warn:#8a5a00"
_PAPIER = _kachel("papier", 420)
_BUETTEN = _kachel("buetten", 420)

THEMEN = {
    # Geld & Bank: Schalterhalle, schwarz-weißer Marmor
    "marmor": {
        "vars": _raum("Schalterhalle", "Schatz- und Währungsamt", "schalterhalle", SCHWARZ_MARMOR, SCHWARZ_MARMOR,
                      f"linear-gradient(rgba(255,255,255,.84),rgba(255,255,255,.84)),{MARMOR} 300px 200px/900px 900px,#fff", nav_text="#f2efe8",
                      radius="2px", rahmen="4px double #1a1a1a", rahmen_ab="-13px", blatt_schatten="inset 0 0 0 1px #fff,inset 0 0 0 4px rgba(160,120,50,.55),inset 0 0 0 5px #fff,0 1px 0 #c9c5bd,0 6px 0 #a9a49b,0 7px 0 #5a564f,0 30px 70px rgba(0,0,0,.6)",
                      titel_farbe="#0d0d0d", h2_linie="1px solid #111", zahl_farbe="#0d0d0d", tab_linie="3px double #111", tab_kopf_farbe="#111",
                      karte_flach="#fff", karte_kante="rgba(0,0,0,.28)", karte="linear-gradient(180deg,#fff,#f4f3f1)", karte_hover="#fff", karte_rand="1px solid rgba(0,0,0,.3)",
                      karte_schatten="inset 0 0 0 3px #fff,inset 0 0 0 4px rgba(160,120,50,.55),0 3px 8px rgba(0,0,0,.14)",
                      reiter="#e9e7e3", reiter_aktiv="#111", reiter_aktiv_text="#f1d68c", reiter_rand="rgba(0,0,0,.22)", knopf="#141414", knopf_text="#f4e2b2", feld="#fff", sheet="#fff", symbol="#8a6420", zeile="rgba(0,0,0,.035)"),
        "ink": "--ink:#0d0d0d;--grau:#5a5853;--linie:rgba(0,0,0,.14);--akzent:#0d0d0d;--rot:#9b1c1c;--ok:#1d6b34",
        "extra": """
§ #inhalt{padding:40px 44px 64px}
§ #inhalt .kennzahlen>div{background:GUILLOCHE right -46px center/150px 150px no-repeat,linear-gradient(180deg,#fff,#f3f1ec)}
§ #inhalt .sa-karte{position:relative;overflow:hidden;padding:30px 22px 20px;background:BAND 0 5px/120px 20px repeat-x,GUILLOCHE right -60px bottom -70px/260px 260px no-repeat,linear-gradient(180deg,#fffef9,#f5f1e4);
 box-shadow:inset 0 0 0 3px #fffdf6,inset 0 0 0 4px rgba(150,112,40,.7),0 1px 0 #d9d2c0,0 4px 12px rgba(0,0,0,.2)}
§ #inhalt .sa-saldo,§ #inhalt .sa-saldo .sa-plus{color:#0d0d0d}
§ #inhalt a:not([class]){color:#0d0d0d;text-decoration-color:#a0782f;text-underline-offset:3px}
@media (max-width:800px){§ #inhalt{padding:30px 22px 44px}}
""".replace("GUILLOCHE", _bild("themen/g_gold.svg")).replace("BAND", _bild("themen/w_gold.svg")),
    },
    # Direktion: Mahagoni, grünes Leder, Briefpapier
    "direktion": {
        "vars": _raum("Direktion", "Direktion", "direktion", _kachel("mahagoni"), _kachel("leder_gruen", 460), _PAPIER, reiter_aktiv="#153f2b", reiter_aktiv_text="#f1d68c", knopf="#153f2b", symbol="#1d5a3c", titel_farbe="#17301f"),
        "ink": _TINTE.replace("#7a3416", "#1d5a3c"),
        "extra": "§ #inhalt .kennzahlen>div{background:GUILLOCHE right -50px center/150px 150px no-repeat,linear-gradient(180deg,#fffdf5,#f6eeda)}".replace("GUILLOCHE", _bild("themen/g_gruen.svg")),
    },
    # Lesesaal: Bücherwand, Nussbaum, Bütten
    "lesesaal": {
        "vars": _raum("Lesesaal", "Reichsstatistik", "lesesaal", _kachel("nussbaum"), _kachel("nussbaum", 620), _BUETTEN, reiter="#ddcda6", reiter_aktiv="#5a1a16", reiter_aktiv_text="#f4deb0", knopf="#5a1a16", titel_farbe="#4a1410",
                      karte_flach="#fbf3de", karte="linear-gradient(180deg,#fcf5e2,#f3e7c9)", h2_linie="3px double rgba(90,26,22,.5)", symbol="#7a241d"),
        "ink": _TINTE.replace("#7a3416", "#7a241d"),
        "extra": "§ #inhalt h1::first-letter{color:#8f1d16}",
    },
    # Aktenkammer: Eiche, Karteikästen, Aktendeckel
    "archiv": {
        "vars": _raum("Aktenkammer", "Verwaltung", "archiv", "linear-gradient(rgba(38,18,4,.5),rgba(38,18,4,.5))," + _kachel("eiche"), "linear-gradient(rgba(60,32,8,.25),rgba(60,32,8,.25))," + _kachel("eiche", 620), _kachel("karton", 420),
                      rahmen="0", blatt_schatten="inset 0 1px 0 #fff6dc,inset 0 0 0 1px rgba(130,90,30,.35),0 4px 0 -1px #fbf6e8,0 5px 1px -1px rgba(0,0,0,.4),0 8px 0 -2px #f1e7cd,0 9px 2px -2px rgba(0,0,0,.4),0 13px 0 -3px #d8bd86,0 26px 56px rgba(0,0,0,.5)",
                      reiter="#dcc292", reiter_aktiv="#5b3413", reiter_aktiv_text="#f9e8c4", knopf="#5b3413", titel_farbe="#3c230c", karte_flach="#fffaf0", karte="linear-gradient(180deg,#fffbf2,#f9f1df)", zahl=SCHREIBMASCHINE, zahl_gewicht="700", ziffern=SCHREIBMASCHINE, zahl_groesse="25px", symbol="#8a4f18", stempel=SCHREIBMASCHINE),
        "ink": _TINTE,
        "extra": """
§ #inhalt .kennzahlen>div,§ #inhalt .rp-kachel,§ #inhalt .ts-karte{border-top:0;background:linear-gradient(#b7352a,#b7352a) 0 26px/100% 1px no-repeat,repeating-linear-gradient(transparent 0 21px,rgba(60,100,170,.17) 21px 22px) 0 28px,#fffbf2}
§ #inhalt .kennzahlen>div{padding-top:32px}§ #inhalt .kennzahlen>div::before{content:"";position:absolute;left:50%;bottom:7px;width:9px;height:9px;margin-left:-4px;border-radius:50%;background:#d9bd86;box-shadow:inset 0 1px 2px rgba(0,0,0,.5)}
§ #inhalt .kennzahlen>div{position:relative;padding-bottom:24px}
""",
    },
    # Schließfachraum: Messingfächer, schwarzer Goldader-Marmor
    "schliessfach": {
        "vars": _raum("Schließfachraum", "Persönliches Schließfach", "schliessfach", _kachel("ebenholz"), _kachel("stein_schwarz", 900), _PAPIER, reiter_aktiv="#6a4a12", reiter_aktiv_text="#fff0c8", knopf="#5c3f12", symbol="#8a6420"),
        "ink": _TINTE.replace("#7a3416", "#7a5614"),
        "extra": """
§ #inhalt .pf-karte,§ #inhalt .st-karte{background:SCHRAUBEN,linear-gradient(180deg,#fffcf2,#f6ecd2);border:1px solid #8a6420;box-shadow:inset 0 0 0 3px #e4c67c,inset 0 0 0 4px #8a6420,0 4px 12px rgba(50,30,0,.22);border-radius:4px;padding:24px 28px}
""".replace("SCHRAUBEN", _schrauben("#fff3c9", "#b98d3c", "#5c3f12", 11).replace("9px", "7px")),
    },
    # Regie der RP-Leitung: roter Vorhang, Schachbrett
    "regie": {
        "vars": _raum("Regie", "Server- und RP-Leitung", "regie", "linear-gradient(rgba(10,2,6,.2),rgba(10,2,6,.35))," + _kachel("samt", 420), _kachel("leder_blau", 460), _PAPIER, reiter_aktiv="#17234a", reiter_aktiv_text="#f1d68c", knopf="#17234a", symbol="#24408a", titel_farbe="#141d3c"),
        "ink": _TINTE.replace("#7a3416", "#24408a"),
        "extra": "§ #inhalt .kennzahlen>div{background:GUILLOCHE right -50px center/150px 150px no-repeat,linear-gradient(180deg,#fffdf5,#f6eeda)}".replace("GUILLOCHE", _bild("themen/g_blau.svg")),
    },
    # Verteidigung: Lagekarte auf dem Plantisch
    "plantisch": {
        "vars": _raum("Lageraum", "Nur für den Dienstgebrauch", "plantisch", "linear-gradient(rgba(14,18,6,.35),rgba(14,18,6,.35))," + _kachel("filz"), _kachel("filz"),
                      f"""{KOMPASS} right 30px bottom 26px/150px 150px no-repeat,{HOEHENLINIEN} 0 0/640px 420px,linear-gradient(rgba(70,74,40,.16) 1px,transparent 1px) -1px -1px/48px 48px,linear-gradient(90deg,rgba(70,74,40,.16) 1px,transparent 1px) -1px -1px/48px 48px,
 linear-gradient(rgba(120,90,30,.12),rgba(120,90,30,.12)),{_BUETTEN}""", rahmen="4px double rgba(58,52,30,.7)", rahmen_ab="-13px", blatt_schatten="inset 0 0 90px rgba(110,80,20,.28),0 1px 2px rgba(0,0,0,.5),0 26px 60px rgba(0,0,0,.55)",
                      titel=SCHMAL, titel_sperr=".05em", titel_gross="uppercase", titel_farbe="#262a1a", titel_gewicht="800", titel_groesse="28px", zahl=SCHREIBMASCHINE, zahl_farbe="#22261a", zahl_gewicht="700", zahl_groesse="25px", ziffern=SCHREIBMASCHINE, tab_kopf=SCHMAL, tab_linie="2px solid #4a4a30", h2_linie="1px dashed rgba(74,74,48,.6)",
                      karte_flach="#f8f1da", karte="linear-gradient(180deg,#fbf6e4,#efe5c6)", karte_kante="#a99a68", karte_rand="1px solid #a99a68", karte_radius="2px", karte_schatten="inset 0 1px 0 rgba(255,255,255,.7),0 5px 12px rgba(50,40,10,.25),0 1px 2px rgba(50,40,10,.25)",
                      reiter="#d6c99c", reiter_aktiv="#37452a", reiter_aktiv_text="#f1e8c8", knopf="#3d4a2a", knopf_text="#f6efd8", sheet="#f6eed6", feld="#fffcef", stempel=SCHREIBMASCHINE, reiter_schrift=SCHMAL, symbol="#7a2a1a"),
        "ink": "--ink:#23271a;--grau:#58593f;--linie:rgba(74,74,48,.28);--akzent:#7a2a1a;--ok:#3d5a1e;--rot:#9b1c1c",
        "extra": """
§ #inhalt{padding:40px 36px 190px}
§ #inhalt td.num,§ #inhalt td.sa-betrag{font-size:13px;letter-spacing:-.03em}
@media (max-width:1400px){§ #inhalt{padding-left:26px;padding-right:26px}§ #inhalt .sa-haushalt td,§ #inhalt .sa-haushalt th{padding-right:7px;font-size:12.5px}}
§ #inhalt .kennzahlen{gap:20px 16px}
§ #inhalt .kennzahlen>div{position:relative;overflow:visible}
§ #inhalt .kennzahlen>div::before{content:"";position:absolute;top:-7px;left:50%;width:15px;height:15px;margin-left:-7px;border-radius:50%;z-index:2;
 background:radial-gradient(circle at 34% 28%,#ffb3a4,#c0291c 48%,#5e0f09);box-shadow:2px 5px 4px rgba(0,0,0,.4)}
§ #inhalt .kennzahlen>div:nth-child(3n+1){transform:rotate(-.7deg)}§ #inhalt .kennzahlen>div:nth-child(3n+2){transform:rotate(.5deg)}
§ #inhalt .kennzahlen>div:nth-child(3n+2)::before{background:radial-gradient(circle at 34% 28%,#b5ccff,#244b9c 48%,#0c1d49)}
§ #inhalt h2{font-family:""" + SCHREIBMASCHINE + """;letter-spacing:.06em;font-size:17px;color:#3a3a24}
§ #inhalt td{border-bottom:1px dashed rgba(74,74,48,.36)}
§ #inhalt .sa-erkl{background:repeating-linear-gradient(transparent 0 23px,rgba(74,74,48,.12) 23px 24px),#f9f2dc}
@media (max-width:800px){§ #inhalt{padding:30px 22px 170px}}
""",
    },
    # Energie: Schalttafel einer Leitwarte
    "leitwarte": {
        "vars": _raum("Leitwarte", "Netzbetrieb", "leitwarte", "linear-gradient(rgba(16,24,20,.62),rgba(16,24,20,.62))," + _kachel("hammer", 460), "linear-gradient(rgba(18,26,22,.55),rgba(18,26,22,.55))," + _kachel("hammer", 460),
                      f"{SCHRAUBEN_STAHL},linear-gradient(rgba(226,233,227,.9),rgba(214,222,216,.9)),{_kachel('hammer', 380)}", beschlag="chrom", nav_text="#e7eee9", radius="6px",
                      rahmen="0", blatt_schatten="inset 0 1px 0 rgba(255,255,255,.8),inset 0 0 0 1px #6b776f,inset 0 0 0 3px rgba(255,255,255,.35),0 2px 0 #7c897f,0 5px 0 #56615a,0 28px 60px rgba(0,0,0,.6)",
                      titel=SCHMAL, titel_sperr=".04em", titel_gross="uppercase", titel_farbe="#1d2427", titel_gewicht="800", titel_groesse="28px", zahl=ANZEIGE, zahl_farbe="#ffb547", zahl_gewicht="600", zahl_groesse="25px", ziffern=ANZEIGE, tab_kopf=SCHMAL, tab_linie="2px solid #2b3236", h2_linie="0",
                      karte_flach="#eef2ee", karte="linear-gradient(180deg,#eff3ef,#dde4de)", karte_hover="#f4f7f4", karte_kante="#8b988f", karte_rand="1px solid #8b988f", karte_radius="5px", karte_schatten="inset 0 1px 0 #fff,0 2px 5px rgba(0,0,0,.18)",
                      reiter="#b9c5bc", reiter_aktiv="#1b2124", reiter_aktiv_text="#ffb547", reiter_rand="#7f8c83", knopf="#263034", knopf_text="#e9efe9", feld="#f4f7f4", sheet="#e6ece7", reiter_schrift=SCHMAL, raum_schrift=SCHMAL, marke_schrift=SCHMAL, symbol="#1f4e8c", zeile="rgba(0,0,0,.05)"),
        "ink": "--ink:#1b2225;--grau:#4a5650;--linie:rgba(43,50,54,.24);--akzent:#1f4e8c;--ok:#1d6b34;--rot:#a01c14",
        "extra": """
§ #inhalt h1::after{content:"";display:block;height:6px;width:100%;margin-top:4px;border-radius:3px;background:linear-gradient(180deg,rgba(255,255,255,.5),transparent 50%,rgba(0,0,0,.25)),linear-gradient(90deg,#c62828 0 33%,#1d7a3c 33% 66%,#1f4e8c 66%);box-shadow:0 1px 0 rgba(255,255,255,.7),0 2px 4px rgba(0,0,0,.3)}
§ #inhalt .kennzahlen>div{position:relative;background:linear-gradient(165deg,rgba(255,255,255,.14),transparent 38%),linear-gradient(180deg,#0c1113,#1a2226);border:0;border-radius:6px;padding:18px 18px 14px;
 box-shadow:inset 0 3px 12px rgba(0,0,0,.9),0 0 0 3px #39434a,0 0 0 5px #cdd6d0,0 0 0 6px #6b776f,0 6px 12px rgba(0,0,0,.35);margin:4px}
§ #inhalt .kennzahlen>div:hover,§ #inhalt .kz-links>div:has(a):hover{background:linear-gradient(165deg,rgba(255,255,255,.18),transparent 38%),linear-gradient(180deg,#12181b,#212a2f);border:0;transform:none;box-shadow:inset 0 3px 12px rgba(0,0,0,.8),0 0 0 3px #39434a,0 0 0 5px #fff,0 0 0 6px #6b776f,0 6px 12px rgba(0,0,0,.35)}
§ #inhalt .kennzahlen>div::after{content:"";position:absolute;top:9px;right:10px;width:9px;height:9px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#d8ffe2,#3fdc68 45%,#0f7a30);box-shadow:0 0 9px 2px rgba(70,224,110,.7)}
§ #inhalt .kennzahlen b{text-shadow:0 0 12px rgba(255,170,40,.6)}
§ #inhalt .kennzahlen>div,§ #inhalt .kennzahlen>div *:not(b){color:#a8b6ad}
§ #inhalt .kennzahlen>div b *{color:inherit}
§ #inhalt h2,§ #inhalt .ts-tabteil>h3{display:table;background:linear-gradient(180deg,rgba(255,255,255,.14),transparent 50%),#20282c;color:#f0f4f1;padding:7px 14px;border-radius:3px;border:0;font:700 15px/1.2 """ + SCHMAL + """;letter-spacing:.04em;box-shadow:inset 0 0 0 1px rgba(255,255,255,.16),0 1px 0 rgba(255,255,255,.6),0 2px 4px rgba(0,0,0,.3)}
§ #inhalt .ee-bar{border:2px solid #232b30;border-radius:4px;box-shadow:inset 0 2px 5px rgba(0,0,0,.5),0 0 0 2px #cdd6d0}
§ #inhalt .ee-lage,§ #inhalt .ee-lage.gut{background:linear-gradient(165deg,rgba(255,255,255,.12),transparent 40%),#10171a;color:#7cf09a;border:0;box-shadow:inset 0 2px 8px rgba(0,0,0,.8),0 0 0 3px #39434a,0 0 0 5px #cdd6d0;font-family:""" + ANZEIGE + """;text-shadow:0 0 10px rgba(70,224,110,.5)}
§ #inhalt .ee-lage .icon{color:#46e06e}
""",
    },
    # Handel: Hauptbuch im Kontor
    "kontor": {
        "vars": _raum("Handelskontor", "Hauptbuch", "kontor", _kachel("nussbaum"), "linear-gradient(rgba(60,32,8,.4),rgba(60,32,8,.4))," + _kachel("eiche", 620),
                      f"linear-gradient(90deg,transparent 46px,rgba(185,40,40,.42) 46px 47px,transparent 47px 50px,rgba(185,40,40,.42) 50px 51px,transparent 51px),repeating-linear-gradient(transparent 0 29px,rgba(60,100,170,.16) 29px 30px),linear-gradient(90deg,rgba(90,55,10,.28),transparent 34px),{_BUETTEN}",
                      rahmen="0", blatt_schatten="inset 0 0 0 1px rgba(150,110,40,.35),0 1px 0 #e9dcb8,0 3px 0 #cfbd92,0 4px 0 #efe3c4,0 6px 0 #cfbd92,0 7px 0 #efe3c4,0 9px 0 #b9a473,0 30px 66px rgba(30,12,0,.6)",
                      titel_farbe="#3a2914", zahl_farbe="#1f3a6e", tab_linie="3px double #8a6d3b", karte_flach="#fffaf0", karte="linear-gradient(180deg,#fffcf3,#faf2de)", reiter="#e2d2a8", reiter_aktiv="#5a3a22", reiter_aktiv_text="#f6efdc", knopf="#5a3a22", symbol="#8a4a1a"),
        "ink": "--ink:#2e2213;--grau:#6a573b;--linie:rgba(138,109,59,.3);--akzent:#1f3a6e;--ok:#2f6a2a;--rot:#9b1c1c",
        "extra": """
§ #inhalt{padding-left:74px}
§ #inhalt h1{font-style:italic}
§ #inhalt .kennzahlen>div{border-top:5px solid #8a6d3b}
@media (max-width:800px){§ #inhalt{padding-left:40px}§{--th-blatt:linear-gradient(90deg,transparent 22px,rgba(185,40,40,.42) 22px 23px,transparent 23px),repeating-linear-gradient(transparent 0 29px,rgba(60,100,170,.16) 29px 30px),""" + _BUETTEN + """}}
""",
    },
    # Privatbesitz: Auktionshaus
    "katalog": {
        "vars": _raum("Auktionshaus", "Katalog der Erwerbungen", "katalog", "linear-gradient(rgba(14,2,6,.15),rgba(14,2,6,.4))," + _kachel("samt", 420), _kachel("samt", 420), f"linear-gradient(rgba(255,253,247,.5),rgba(255,253,247,.5)),{_PAPIER}",
                      rahmen="4px double #c6a960", rahmen_ab="-15px", blatt_schatten="0 0 0 2px #7a5a1e,0 0 0 8px #d9b767,0 0 0 9px #f3dfa4,0 0 0 11px #7a5a1e,0 30px 70px rgba(0,0,0,.65)",
                      titel_farbe="#2a0e17", titel_gewicht="500", titel_groesse="34px", zahl_farbe="#7a5a14", zahl_gewicht="500", tab_linie="1px solid #c6a960", karte_flach="#fffdf8", karte="linear-gradient(180deg,#fffefa,#fbf5e6)", karte_kante="rgba(198,169,96,.65)", karte_rand="1px solid rgba(198,169,96,.65)", karte_radius="2px",
                      reiter="#efe3c6", reiter_aktiv="#4a1526", reiter_aktiv_text="#f0dda8", knopf="#4a1526", knopf_text="#f6e6bd", symbol="#8a6a1f"),
        "ink": "--ink:#2a1a1f;--grau:#75655a;--linie:rgba(198,169,96,.4);--akzent:#6d2236;--ok:#2f6a2a;--rot:#9b1c1c",
        "extra": """
§ #inhalt{padding:42px 46px 64px}
§ #inhalt h2{font-weight:500;color:#7a5a14;border:0;text-align:center;font-style:italic;font-size:21px}
§ #inhalt h2::before,§ #inhalt h2::after{content:"";display:inline-block;width:54px;height:5px;border-top:1px solid #c6a960;border-bottom:1px solid #c6a960;vertical-align:middle;margin:0 14px}
§ #inhalt .pb-karten{counter-reset:los}
§ #inhalt .pb-karte{counter-increment:los;position:relative;padding-top:34px;outline:1px solid #e6d5a6;outline-offset:-6px}
§ #inhalt .pb-karte::before{content:"Los " counter(los);position:absolute;top:13px;left:16px;font:italic 500 14px/1 """ + SERIF + """;color:#9a7a2c}
§ #inhalt .pb-karte h3{font-family:""" + SERIF + """;font-weight:600;font-size:20px}
@media (max-width:800px){§ #inhalt{margin-left:16px;margin-right:16px;padding:32px 22px 44px}}
""",
    },
    # Goldreserven: Tresor
    "tresor": {
        "vars": _raum("Tresor", "Goldreserve des Reiches", "tresor", _kachel("stahl"), _kachel("stahl", 620), f"{SCHRAUBEN_STAHL},linear-gradient(170deg,rgba(255,255,255,.45),rgba(160,170,180,.25)),{_kachel('stahl_hell', 420)}", nav_text="#eef1f3", radius="8px",
                      rahmen="0", blatt_schatten="inset 0 1px 0 #fff,inset 0 0 0 1px #87919a,inset 0 0 0 4px rgba(255,255,255,.4),0 2px 0 #9aa3ab,0 6px 0 #5c656d,0 30px 66px rgba(0,0,0,.65)",
                      titel_farbe="#23292f", zahl_farbe="#4a3305", zahl_gewicht="700", tab_linie="2px solid #59626b", h2_linie="1px solid #8d969f", karte_flach="#f4f6f7", karte="linear-gradient(180deg,#fafbfc,#e3e7ea)", karte_hover="#fdfdfd", karte_kante="#9aa3ab", karte_rand="1px solid #9aa3ab", karte_radius="5px", karte_schatten="inset 0 1px 0 #fff,0 3px 8px rgba(0,0,0,.2)",
                      reiter="#c9d0d6", reiter_aktiv="#23292f", reiter_aktiv_text="#f0d77d", reiter_rand="#8d969f", knopf="#2c3238", knopf_text="#f0d77d", feld="#fbfcfc", sheet="#eef0f2", symbol="#8a6420", zeile="rgba(0,0,0,.04)"),
        "ink": "--ink:#22272c;--grau:#525b64;--linie:rgba(89,98,107,.3);--akzent:#7a5a0e;--ok:#2f6a2a;--rot:#9b1c1c",
        "extra": """
§ #inhalt .kennzahlen>div{position:relative;background:linear-gradient(100deg,rgba(255,255,255,0) 30%,rgba(255,255,255,.65) 44%,rgba(255,255,255,0) 56%),linear-gradient(170deg,#fdf0b4 0%,#e5bf52 26%,#b98d26 60%,#e8c763 86%,#f7e7a6 100%);border:0;border-radius:4px;
 clip-path:polygon(5% 0,95% 0,100% 100%,0 100%);padding:18px 26px 16px;box-shadow:inset 0 3px 0 rgba(255,255,255,.75),inset 0 -5px 0 rgba(96,60,0,.4),inset 0 0 0 1px rgba(120,80,0,.5)}
§ #inhalt .kennzahlen>div,§ #inhalt .kennzahlen>div *:not(b){color:#503a08}
§ #inhalt .kennzahlen b{text-shadow:0 1px 0 rgba(255,248,210,.9),0 -1px 0 rgba(90,55,0,.3)}
§ #inhalt .kennzahlen>div:hover{filter:brightness(1.05)}
""",
    },
    # Krisen: Lagezentrum
    "krisenstab": {
        "vars": _raum("Lagezentrum", "Krisenstab", "krisenstab", _kachel("putz_dunkel"), _kachel("putz_dunkel"), f"repeating-linear-gradient(-45deg,#e0b000 0 16px,#1d1d1f 16px 32px) top/100% 10px no-repeat,linear-gradient(rgba(255,255,255,.4),rgba(255,255,255,.4)),{_PAPIER}", beschlag="chrom", nav_text="#e9ecef", radius="3px",
                      rahmen="0", blatt_schatten="0 1px 2px rgba(0,0,0,.5),0 4px 0 -1px #e6e0d2,0 5px 1px -1px rgba(0,0,0,.4),0 26px 60px rgba(0,0,0,.65)", titel_farbe="#1d1d1f", zahl_farbe="#1d1d1f", zahl_gewicht="700", tab_linie="2px solid #1d1d1f", h2_linie="2px solid #1d1d1f",
                      titel=SCHMAL, titel_gewicht="800", titel_gross="uppercase", titel_sperr=".03em", titel_groesse="28px", zahl=SCHREIBMASCHINE, zahl_groesse="25px", karte_flach="#fff", karte="#fffefa", karte_kante="#cfc8b6", karte_rand="1px solid #cfc8b6", karte_schatten="0 2px 6px rgba(0,0,0,.12)", reiter="#ddd6c6", reiter_aktiv="#9b1c1c", reiter_aktiv_text="#fff", knopf="#9b1c1c", knopf_text="#fff",
                      raum_schrift=SCHMAL, marke_schrift=SCHMAL, reiter_schrift=SCHMAL, tab_kopf=SCHMAL, stempel=SCHREIBMASCHINE, symbol="#9b1c1c"),
        "ink": "--ink:#1d1d1f;--grau:#5a564c;--linie:rgba(29,29,31,.17);--akzent:#9b1c1c;--rot:#9b1c1c;--ok:#1d6b34",
        "extra": """
§ #inhalt{padding-top:44px}
§ #inhalt .kennzahlen>div,§ #inhalt details.sa-auf,§ #inhalt .ts-karte{box-shadow:inset 5px 0 0 #9b1c1c,0 2px 6px rgba(0,0,0,.14)}
""",
    },
    # Entwicklung: Planpause auf der Schneidematte
    "planung": {
        "vars": _raum("Planungsbüro", "Entwicklungsplan", "planung", "linear-gradient(rgba(30,14,2,.45),rgba(30,14,2,.45))," + _kachel("eiche"), _kachel("matte"),
                      "linear-gradient(rgba(40,90,160,.15) 1px,transparent 1px) -1px -1px/40px 40px,linear-gradient(90deg,rgba(40,90,160,.15) 1px,transparent 1px) -1px -1px/40px 40px,linear-gradient(rgba(40,90,160,.06) 1px,transparent 1px) -1px -1px/8px 8px,linear-gradient(90deg,rgba(40,90,160,.06) 1px,transparent 1px) -1px -1px/8px 8px,#f5f8fb",
                      rahmen="2px solid #1d3c6e", rahmen_ab="-12px", blatt_schatten="0 1px 2px rgba(0,0,0,.45),0 26px 56px rgba(0,0,0,.5)", radius="1px",
                      titel=SCHMAL, titel_gewicht="800", titel_sperr=".06em", titel_gross="uppercase", titel_farbe="#1d3c6e", titel_groesse="28px", zahl=ANZEIGE, zahl_farbe="#1d3c6e", zahl_groesse="25px", ziffern=ANZEIGE, tab_kopf=SCHMAL, tab_linie="1.5px solid #1d3c6e", h2_linie="1.5px solid #1d3c6e",
                      karte_flach="#fff", karte="rgba(255,255,255,.92)", karte_hover="#fff", karte_kante="#8fa8c7", karte_rand="1px solid #8fa8c7", karte_radius="1px", karte_schatten="4px 4px 0 rgba(29,60,110,.16)", reiter="#d3deeb", reiter_aktiv="#1d3c6e", reiter_aktiv_text="#f3f7fb", reiter_rand="#8fa8c7", knopf="#1d3c6e", knopf_text="#f3f7fb", feld="#fff", sheet="#f5f8fb", reiter_schrift=SCHMAL, symbol="#1d3c6e", zeile="rgba(29,60,110,.05)"),
        "ink": "--ink:#14243f;--grau:#465b78;--linie:rgba(29,60,110,.22);--akzent:#1d3c6e;--rot:#b0241a;--ok:#1d6b34",
        "extra": """
§ #inhalt{padding:42px 44px 96px}
§ #inhalt::after{content:"Blatt 1 · M 1 : 100 000";position:absolute;right:10px;bottom:10px;padding:10px 18px;border:2px solid #1d3c6e;background:#fff;font:700 13px/1.4 """ + SCHMAL + """;letter-spacing:.04em;color:#1d3c6e}
§ #inhalt .kennzahlen>div{position:relative}
§ #inhalt .kennzahlen>div::before{content:"";position:absolute;left:-1px;right:-1px;bottom:-11px;height:7px;border:1px solid #8fa8c7;border-top:0}
§ #inhalt .kennzahlen{row-gap:24px}
@media (max-width:800px){§ #inhalt{padding:34px 20px 86px}}
""",
    },
}

# ---------------------------------------------------------------- Dunkelmodus (eingebunden von dunkel.css)
DUNKEL_RAEUME = {"marmor", "direktion", "lesesaal", "archiv", "schliessfach", "regie"}
_DUNKEL_BLATT = {"marmor": f"linear-gradient(rgba(10,10,10,.84),rgba(10,10,10,.84)),{MARMOR_DUNKEL_URL} 300px 200px/900px 900px,#0a0a0a"}
DUNKEL = """
§ body{background:transparent;background-image:none}
§{color-scheme:dark;--th-rahmen:3px double rgba(214,178,98,.5);--th-vignette:linear-gradient(rgba(6,4,2,.55),rgba(6,4,2,.55));--th-blatt:BLATT;--th-blatt-schatten:0 1px 0 rgba(255,255,255,.08),0 30px 70px rgba(0,0,0,.75);
 --th-titel-farbe:#f0d99c;--th-h2-linie:1px solid rgba(214,178,98,.45);--th-zahl-farbe:#f7e8c2;--th-tab-linie:3px double rgba(214,178,98,.6);--th-tab-kopf-farbe:#d9bd80;
 --th-karte-flach:#2a231c;--th-karte-kante:rgba(214,178,98,.32);--th-karte:linear-gradient(180deg,#29221b,#1f1914);--th-karte-hover:#302820;--th-karte-rand:1px solid rgba(214,178,98,.28);--th-karte-schatten:inset 0 1px 0 rgba(255,255,255,.06),0 3px 10px rgba(0,0,0,.45);
 --th-reiter:#2c241c;--th-reiter-rand:rgba(214,178,98,.25);--th-reiter-aktiv:#cfa759;--th-reiter-aktiv-text:#211404;--th-feld:#15110d;--th-sheet:#1d1813;--th-symbol:#d9b76a;--th-zeile:rgba(214,178,98,.07)}
§ #inhalt{--ink:#f1e8d6;--grau:#b9aa8e;--linie:rgba(214,178,98,.2);--akzent:#e2bd6c;--ok:#5fcf7c;--rot:#ff6b60;--warn:#f0b04a;--hell:#2a231c;--flaeche:#1f1914}
§ #inhalt .kennzahlen>div,§ #inhalt .rp-kachel,§ #inhalt .ts-karte,§ #inhalt .pf-karte,§ #inhalt .st-karte,§ #inhalt .sa-karte{background:var(--th-karte)}
§ #inhalt .sa-karte{background:BAND 0 5px/120px 20px repeat-x,var(--th-karte);box-shadow:var(--th-karte-schatten)}
§ #inhalt .pf-karte,§ #inhalt .st-karte{border-color:rgba(214,178,98,.4);box-shadow:var(--th-karte-schatten)}
§ #inhalt .reiter a,§ #inhalt .ts-nav a{background:var(--th-reiter);box-shadow:none;color:#d9c9a8}
§ #inhalt .reiter a:hover,§ #inhalt .ts-nav a:hover{background:#3a3026;color:#fff}
§ #inhalt .reiter a.aktiv,§ #inhalt .ts-nav a.aktiv{background:var(--th-beschlag);color:var(--th-beschlag-text)}
§ #inhalt .btn:not(.zweit):not(.gefahr),§ #inhalt button.btn:not(.zweit):not(.gefahr){background:var(--th-beschlag);color:var(--th-beschlag-text);text-shadow:0 1px 0 rgba(255,255,255,.4)}
§ #inhalt .btn.zweit,§ #inhalt .btn.gefahr,§ #inhalt .rp-chip:not(.aktiv),§ #inhalt .pb-chips a:not(.aktiv),§ #inhalt .hd-chips a:not(.aktiv),§ #inhalt .rs-chips a:not(.aktiv){background:linear-gradient(180deg,rgba(255,255,255,.07),transparent),#2a231c;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)}
§ #inhalt .zf-balken,§ #inhalt .en-bar,§ #inhalt .ee-bar{background-color:#3b3127}
§ #inhalt .pf-links a{background:#2a231c}
§ #inhalt .sa-saldo,§ #inhalt .sa-saldo .sa-plus{color:#f7e8c2}
§ #inhalt a:not([class]){color:var(--akzent)}
§ #inhalt h1::first-letter{color:inherit}
§ #inhalt .hinweis,§ #inhalt .warnung{background:#2a231c;color:var(--ink)}
§ #inhalt main svg text,§ #inhalt svg text{fill:var(--grau)}
§ #inhalt{--th-schein:radial-gradient(80% 560px at 78% -60px,rgba(255,206,120,.2),transparent 70%)}
§.th-abend #inhalt{--th-schein:radial-gradient(80% 560px at 78% -60px,rgba(255,206,120,.2),transparent 70%)}
""".replace("BAND", _bild("themen/w_dunkel.svg"))
DUNKEL_STANDARD_BLATT = f"linear-gradient(rgba(24,18,13,.86),rgba(20,15,11,.9)),{_kachel('ebenholz', 620)}"


def dunkel_css(name):
    """Dunkle Fassung eines Raums (nach dunkel.CSS eingebunden); „“, wenn der Raum sein helles Material behält."""
    if name not in DUNKEL_RAEUME:
        return ""
    return DUNKEL.replace("BLATT", _DUNKEL_BLATT.get(name, DUNKEL_STANDARD_BLATT)).replace("§", "html:root")


def _css_thema(name, bereich):
    t = THEMEN[name]
    return (f"§{{{t['vars']}}}§ #inhalt{{{t['ink']}}}" + BASIS + t["extra"]).replace("§", bereich)


def css(aktiv):
    """<style> für die Seite (leer, wenn das Design abgeschaltet ist oder die Seite keinen Raum hat)."""
    if not AKTIV or aktiv in OHNE:
        return ""
    if aktiv in UNTERTABS:
        inhalt = "".join(_css_thema(th, f"html:root:has(#t-{teil}:not([hidden]))") for teil, th in UNTERTABS[aktiv].items())
    else:
        inhalt = _css_thema(SEITEN.get(aktiv, STANDARD), "html:root")
    return f'<style id="sa-thema">{SCHRIFTEN}{inhalt}</style>'


# Lampe: Klick auf die Kulisse schaltet zwischen Tages- und Lampenlicht; sonst nach Uhrzeit (20–6 Uhr) bzw. Dunkelmodus.
LAMPE_JS = """<script>(function(){var d=document.documentElement,k="sa-lampe",w=null;try{w=sessionStorage.getItem(k)}catch(x){}
var st=new Date().getHours(),dk=DUNKEL;if(dk==="auto")dk=matchMedia("(prefers-color-scheme: dark)").matches;
var an=w===null?(dk||st>=20||st<6):w==="1";d.classList.toggle("th-abend",an);
document.addEventListener("DOMContentLoaded",function(){var s=document.querySelector(".spalte");if(!s)return;var b=document.createElement("button");b.type="button";b.className="th-lampe";
b.setAttribute("aria-label","Raumlicht umschalten");function t(){b.setAttribute("aria-pressed",an);b.title=an?"Tageslicht hereinlassen":"Nur die Lampe brennen lassen"}t();
b.onclick=function(){an=!an;d.classList.toggle("th-abend",an);try{sessionStorage.setItem(k,an?"1":"0")}catch(x){}t()};s.insertBefore(b,s.firstChild)})})();</script>"""


def lampe_js(modus):
    """Skript für <head>; modus = hell | dunkel | auto (dunkel.modus)."""
    return LAMPE_JS.replace("DUNKEL", {"dunkel": "true", "auto": '"auto"'}.get(modus, "false"))


# ---------------------------------------------------------------- Umbau-Animation beim Seitenwechsel (seit 26.11.2026)
# Seitenübergänge über View Transitions zwischen Dokumenten (Chrome/Edge ab 126, Safari ab 18.2). Statt des Ladeskeletts bleibt die alte Seite
# stehen, bis die neue da ist (amt.JS: laden() prüft html.vt, zeigt nur den Ladebalken). Dann:
# * „umbau“ (anderes Thema, z. B. Verteidigung → Energie), nacheinander: altes Blatt wird abgeräumt (sinkt, kippt, blendet aus), die Unterlage
#   wird ausgetauscht (neue schiebt sich von rechts herein, alte weicht dunkler nach links), das neue Blatt wird aufgelegt (von oben, setzt sich);
#   Seitenleiste/Kopf blenden ruhig über.
# * „blatt“ (gleiches Thema oder ohne Thema): nur das Blatt wechselt (kurzes Aus- und Einblenden, kein Skelett).
# <link rel=expect … blocking=render> hält die erste Darstellung an, bis die Seite bis zur Tableiste (#schnellzugriff in amt.rahmen) eingelesen ist –
# sonst erfasst der Browser (v. a. am Handy) das neue Blatt nicht einzeln. Welches Thema vorher war, merkt sich sessionStorage „sa-thema“. Ohne View Transitions: altes Skelett wie bisher, das neue Blatt baut sich bei
# Themenwechsel per CSS-Animation auf (html.th-aufbau). Aus bei „Bewegung: Ruhig“ und prefers-reduced-motion.

UMBAU_CSS = """<link rel="expect" href="#schnellzugriff" blocking="render"><style id="sa-umbau">
@view-transition{navigation:auto}
html:root #inhalt{view-transition-name:blatt}
html:root .seite{view-transition-name:seite}
html:root .kopf{view-transition-name:kopf}
html:root .tableiste{view-transition-name:leiste}
@media (prefers-reduced-motion:reduce){@view-transition{navigation:none}}
::view-transition-group(*){animation-duration:.42s;animation-timing-function:cubic-bezier(.2,.8,.2,1)}
/* gleiches Thema: nur das Blatt wechselt */
html.vt-blatt::view-transition-old(blatt){animation:th-blatt-weg .18s ease-in both}
html.vt-blatt::view-transition-new(blatt){animation:th-blatt-her .32s cubic-bezier(.2,.8,.2,1) .06s both}
html.vt-blatt::view-transition-group(blatt){animation-duration:.32s}
@keyframes th-blatt-weg{to{opacity:0;transform:translateY(-6px)}}
@keyframes th-blatt-her{from{opacity:0;transform:translateY(10px)}}
/* anderes Thema: Umbau in drei Schritten – 1. Blatt abräumen, 2. Unterlage austauschen, 3. neues Blatt auflegen (zusammen ~0,9 s) */
html.vt-umbau::view-transition-group(*){animation-duration:.9s}
html.vt-umbau::view-transition-group(blatt){animation:none}
html.vt-umbau::view-transition-old(root){animation:th-unterlage-weg .6s cubic-bezier(.7,0,.3,1) .12s both}
html.vt-umbau::view-transition-new(root){animation:th-unterlage-her .6s cubic-bezier(.7,0,.3,1) .12s both}
html.vt-umbau::view-transition-old(blatt){animation:th-abbau .34s cubic-bezier(.55,0,.8,.2) both;transform-origin:50% 30%}
html.vt-umbau::view-transition-new(blatt){animation:th-aufbau .52s cubic-bezier(.2,.9,.25,1.04) .44s both;transform-origin:50% 0}
html.vt-umbau::view-transition-old(seite),html.vt-umbau::view-transition-old(kopf),html.vt-umbau::view-transition-old(leiste){animation:th-aus .3s ease .2s both}
html.vt-umbau::view-transition-new(seite),html.vt-umbau::view-transition-new(kopf),html.vt-umbau::view-transition-new(leiste){animation:th-ein .3s ease .2s both}
@keyframes th-unterlage-weg{to{transform:translateX(-30%);filter:brightness(.45)}}
@keyframes th-unterlage-her{from{transform:translateX(100%);box-shadow:-30px 0 60px rgba(0,0,0,.5)}to{transform:none;box-shadow:-30px 0 60px rgba(0,0,0,0)}}
@keyframes th-abbau{to{transform:translateY(46px) scale(.9) rotate(-2.5deg);opacity:0;filter:blur(1.5px)}}
@keyframes th-aufbau{0%{transform:translateY(-26px) scale(1.05) rotate(-1.2deg);opacity:0}45%{opacity:1}
 75%{transform:translateY(3px) scale(.997) rotate(.2deg)}to{transform:none;opacity:1}}
@keyframes th-aus{to{opacity:0}}
@keyframes th-ein{from{opacity:0}}
/* Rückfall ohne View Transitions: neues Blatt baut sich auf */
html.th-aufbau #inhalt{animation:th-aufbau .52s cubic-bezier(.2,.9,.25,1.04) both;transform-origin:50% 0}
</style>"""

UMBAU_JS = """<script>(function(){var d=document.documentElement,neu=%s,alt=null;
try{alt=sessionStorage.getItem("sa-thema");sessionStorage.setItem("sa-thema",neu)}catch(x){}
var ruhig=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches,anders=alt!==null&&alt!==neu&&(alt||neu);
if(!ruhig&&"onpagereveal" in window&&"startViewTransition" in document){d.classList.add("vt");
 addEventListener("pagereveal",function(e){var v=e.viewTransition;if(!v)return;var k=anders?"vt-umbau":"vt-blatt";d.classList.add(k);
  v.finished.then(function(){d.classList.remove(k)},function(){d.classList.remove(k)})})}
else if(!ruhig&&anders){d.classList.add("th-aufbau");setTimeout(function(){d.classList.remove("th-aufbau")},900)}})();</script>"""


STATISCH = ("marmor.jpg", "marmor_dunkel.jpg", "schatzamt-kopf-dunkel.png", "schatzamt-kurz-dunkel.png")   # Texturen und Logo-Fassungen für den Dunkelmodus
_THEMEN_DATEIEN = frozenset(_os.listdir(_os.path.join(_STAT, "themen")))


async def _statisch(request):
    from aiohttp import web
    name = request.match_info["name"]
    if name not in STATISCH:
        raise web.HTTPNotFound()
    return web.FileResponse(_os.path.join(_STAT, name), headers={"Cache-Control": "public, max-age=31536000, immutable"})   # Adressen tragen ?v=Änderungszeit


async def _statisch_thema(request):
    from aiohttp import web
    name = request.match_info["name"]
    if name not in _THEMEN_DATEIEN:
        raise web.HTTPNotFound()
    art = {"webp": "image/webp", "svg": "image/svg+xml", "woff2": "font/woff2"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
    return web.FileResponse(_os.path.join(_STAT, "themen", name), headers={"Cache-Control": "public, max-age=31536000, immutable", "Content-Type": art})


def registrieren(app):
    app.router.add_get("/schatzamt/statisch/themen/{name}", _statisch_thema)
    app.router.add_get("/schatzamt/statisch/{name}", _statisch)


def name_fuer(aktiv):
    """Kennung des Raums einer Seite ('' = ohne); Mein Teilstaat → Land zählt als eigener."""
    if not AKTIV or aktiv in OHNE:
        return ""
    return "land" if aktiv in UNTERTABS else SEITEN.get(aktiv, STANDARD)


def umbau_kopf(aktiv):
    """HTML für <head>: Übergangs-CSS und das Skript, das den Übergang je nach Themenwechsel wählt."""
    import json
    # className="min" im Kopf von amt.rahmen läuft vorher; die Klassen hier werden danach gesetzt
    return UMBAU_CSS + UMBAU_JS % json.dumps(name_fuer(aktiv))
