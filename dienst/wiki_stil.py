"""Aussehen des Imperium-Wikis: Aufbau nach Wikipedia (Vector 2022), Farben und Schriften der Website (Navy #012547/Weiß, EB Garamond, Source Sans 3).

Einstellungen der Darstellung (Textgröße, Breite, Hell/Dunkel) speichert der Browser in localStorage (wk-groesse, wk-breite, wk-farbe).
"""

KOPF_JS = """<script>(function(){try{var d=document.documentElement,g=localStorage.getItem('wk-groesse')||'standard',b=localStorage.getItem('wk-breite')||'standard',
f=localStorage.getItem('wk-farbe')||'auto',m=localStorage.getItem('wk-menue');d.setAttribute('data-wk-groesse',g);d.setAttribute('data-wk-breite',b);
if(f==='auto'){f=matchMedia('(prefers-color-scheme: dark)').matches?'dunkel':'hell';d.setAttribute('data-wk-auto','1')}d.setAttribute('data-wk-farbe',f);
if(m==='aus')d.setAttribute('data-wk-menue','aus');}catch(e){}})();</script>"""

CSS = r"""<style>
@font-face{font-family:"EB Garamond";src:url("/assets/fonts/eb-garamond.woff2") format("woff2");font-weight:400 700;font-style:normal;font-display:swap}
@font-face{font-family:"EB Garamond";src:url("/assets/fonts/eb-garamond-italic.woff2") format("woff2");font-weight:400 700;font-style:italic;font-display:swap}
@font-face{font-family:"Source Sans 3";src:url("/assets/fonts/source-sans-3.woff2") format("woff2");font-weight:400 700;font-style:normal;font-display:swap}
@font-face{font-family:"Source Sans 3";src:url("/assets/fonts/source-sans-3-italic.woff2") format("woff2");font-weight:400;font-style:italic;font-display:swap}
:root{color-scheme:light;
 --navy:#012547;--navy-2:#12396a;--navy-3:#2a5187;--navy-4:#5d7398;--navy-10:#e4e8f1;--navy-5:#eef0f6;
 --grund:#ffffff;--flaeche:#f6f7fa;--flaeche-2:#eef0f6;--text:#0b1a30;--text-2:#34415b;--leise:#5f6a82;
 --linie:#dfe3ec;--linie-2:#c3cad9;--link:#1d4f91;--link-besucht:#4b4384;--link-neu:#b3261e;--link-neu-besucht:#a55858;
 --kopf-band:#012547;--akzent:#012547;--auf-akzent:#ffffff;--markiert:#fff3c4;
 --plus:#1f6b35;--minus:#a3261b;--del-rand:#e9b44c;--del-grund:#fdf0d5;--ins-rand:#7aa7e0;--ins-grund:#dcebff;
 --warn-grund:#fbf3e0;--warn-rand:#c48a00;--fehler-grund:#f8ecea;--fehler-rand:#a3261b;--ok-grund:#eaf4ec;--ok-rand:#2f6b3a;
 --serif:"EB Garamond","Garamond","Times New Roman",serif;--sans:"Source Sans 3","Segoe UI",system-ui,-apple-system,sans-serif;
 --mono:ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;--schrift:16px;--inhalt-max:960px;--seite-max:1596px}
:root[data-wk-farbe="dunkel"]{color-scheme:dark;
 --navy:#0b2342;--navy-2:#b8c8e8;--navy-3:#7f9cd0;--navy-4:#8ea3c9;--navy-10:#15294a;--navy-5:#0f2039;
 --grund:#0b1626;--flaeche:#101e33;--flaeche-2:#13243d;--text:#e8edf6;--text-2:#c4cbdb;--leise:#97a3bb;
 --linie:#1f3352;--linie-2:#33507a;--link:#8fb4ee;--link-besucht:#b7a8ea;--link-neu:#f08a80;--link-neu-besucht:#d9a09b;
 --kopf-band:#8fb4ee;--akzent:#c9d7f2;--auf-akzent:#06142a;--markiert:#4a3f12;
 --plus:#8fd3a0;--minus:#f2a59c;--del-rand:#b9892e;--del-grund:#3a2e12;--ins-rand:#4f7fc0;--ins-grund:#13294a;
 --warn-grund:#33290f;--warn-rand:#d6a531;--fehler-grund:#3a1714;--fehler-rand:#f2a59c;--ok-grund:#12301c;--ok-rand:#8fd3a0}
:root[data-wk-groesse="klein"]{--schrift:14px}:root[data-wk-groesse="gross"]{--schrift:18px}
:root[data-wk-breite="breit"]{--inhalt-max:100%;--seite-max:100%}
*{box-sizing:border-box}
html{font-size:16px;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--grund);color:var(--text);font-family:var(--sans);font-size:16px;line-height:1.6}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.wk-text a:visited{color:var(--link-besucht)}
a.neu,.wk-text a.neu:visited{color:var(--link-neu)}a.selbst{color:var(--text);font-weight:700}
a.extern::after{content:"";display:inline-block;width:.7em;height:.7em;margin-left:.2em;background:currentColor;opacity:.65;
 -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M6 1h5v5L9 4 5.5 7.5 4.5 6.5 8 3zM2 2h3v1.5H3.5v5h5V7H10v3H2z'/%3E%3C/svg%3E") center/contain no-repeat;
 mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M6 1h5v5L9 4 5.5 7.5 4.5 6.5 8 3zM2 2h3v1.5H3.5v5h5V7H10v3H2z'/%3E%3C/svg%3E") center/contain no-repeat}
a.extern-nr::after{display:none}
button,input,select,textarea{font:inherit;color:inherit}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.wk-springen{position:absolute;left:-999px;top:0;background:var(--akzent);color:var(--auf-akzent);padding:8px 14px;z-index:99}.wk-springen:focus{left:8px}

/* ---------- Kopf */
.wk-band{height:4px;background:var(--kopf-band)}
.wk-kopf{max-width:var(--seite-max);margin:0 auto;padding:10px 24px;display:flex;align-items:center;gap:18px;min-height:64px}
.wk-kopf-l{display:flex;align-items:center;gap:10px;flex:0 0 auto}
.wk-menueknopf{width:40px;height:40px;border:0;background:none;border-radius:2px;cursor:pointer;display:grid;place-items:center;color:var(--text)}
.wk-menueknopf:hover{background:var(--flaeche-2)}
.wk-menueknopf svg,.wk-ico{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.wk-marke{display:flex;align-items:center;gap:10px;color:var(--text);text-decoration:none!important}
.wk-marke img{width:46px;height:46px;object-fit:contain}
:root[data-wk-farbe="dunkel"] .wk-marke img,:root[data-wk-farbe="dunkel"] .wk-wasserzeichen{filter:brightness(0) invert(1)}
.wk-marke b{display:block;font-family:var(--serif);font-weight:600;font-size:1.5rem;line-height:1;letter-spacing:.01em;color:var(--akzent)}
.wk-marke small{display:block;font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;color:var(--leise);margin-top:4px}
.wk-suche{flex:1 1 auto;max-width:620px;display:flex;position:relative}
.wk-suche input{flex:1;min-width:0;height:40px;border:1px solid var(--linie-2);border-right:0;background:var(--grund);padding:0 12px 0 38px;border-radius:2px 0 0 2px;outline:0}
.wk-suche input:focus{border-color:var(--akzent);box-shadow:inset 0 0 0 1px var(--akzent)}
.wk-suche .wk-lupe{position:absolute;left:11px;top:10px;color:var(--leise);pointer-events:none}
.wk-suche button{height:40px;border:1px solid var(--akzent);background:var(--akzent);color:var(--auf-akzent);padding:0 16px;font-weight:600;cursor:pointer;border-radius:0 2px 2px 0}
.wk-vorschlaege{position:absolute;left:0;right:0;top:41px;background:var(--grund);border:1px solid var(--linie-2);box-shadow:0 8px 24px rgba(1,37,71,.14);z-index:60;display:none}
.wk-vorschlaege.offen{display:block}
.wk-vorschlaege a{display:flex;gap:10px;padding:8px 12px;color:var(--text);text-decoration:none;align-items:center}
.wk-vorschlaege a.aktiv,.wk-vorschlaege a:hover{background:var(--flaeche-2)}
.wk-vorschlaege .vb{width:40px;height:40px;flex:0 0 40px;background:var(--flaeche-2) center/cover no-repeat;border:1px solid var(--linie)}
.wk-vorschlaege b{display:block;font-weight:600}.wk-vorschlaege small{display:block;color:var(--leise);font-size:.82rem;line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:460px}
.wk-vorschlaege .alle{border-top:1px solid var(--linie);color:var(--link)}
.wk-konto{margin-left:auto;display:flex;align-items:center;gap:6px;flex:0 0 auto}
.wk-konto>a,.wk-konto>button,.wk-konto summary{display:inline-flex;align-items:center;gap:6px;height:38px;padding:0 10px;border:0;background:none;color:var(--text);cursor:pointer;border-radius:2px;font-size:.95rem;list-style:none}
.wk-konto summary::-webkit-details-marker{display:none}
.wk-konto>a:hover,.wk-konto>button:hover,.wk-konto summary:hover{background:var(--flaeche-2);text-decoration:none}
.wk-anmelden{border:1px solid var(--akzent)!important;color:var(--akzent)!important;font-weight:600}
.wk-ausklapp{position:relative}
.wk-ausklapp .wk-menue{position:absolute;right:0;top:44px;min-width:240px;background:var(--grund);border:1px solid var(--linie-2);box-shadow:0 10px 28px rgba(1,37,71,.16);z-index:70;padding:6px 0}
.wk-menue a,.wk-menue button{display:flex;gap:10px;align-items:center;width:100%;padding:8px 16px;color:var(--text);background:none;border:0;text-align:left;cursor:pointer;font-size:.95rem}
.wk-menue a:hover,.wk-menue button:hover{background:var(--flaeche-2);text-decoration:none}
.wk-menue .wk-menue-kopf{padding:8px 16px 10px;border-bottom:1px solid var(--linie);margin-bottom:4px;font-weight:600}
.wk-menue .wk-menue-kopf small{display:block;font-weight:400;color:var(--leise)}
.wk-menue form{margin:0}
.wk-nur-schmal{display:none}

/* ---------- Seitenraster */
.wk-seite{max-width:var(--seite-max);margin:0 auto;padding:0 24px;display:grid;grid-template-columns:15.5rem minmax(0,1fr) 13rem;column-gap:32px;
 grid-template-areas:"links inhalt rechts"}
:root[data-wk-menue="aus"] .wk-seite{grid-template-columns:0 minmax(0,1fr) 13rem;column-gap:24px}
:root[data-wk-menue="aus"] .wk-spalte-l .wk-hauptmenue{display:none}
.wk-spalte-l{grid-area:links;min-width:0}.wk-inhalt{grid-area:inhalt;min-width:0;max-width:var(--inhalt-max);width:100%;justify-self:center}
.wk-spalte-r{grid-area:rechts;min-width:0}
.wk-kasten-titel{display:flex;justify-content:space-between;align-items:center;font-size:.78rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--leise);
 border-bottom:1px solid var(--linie);padding:4px 0 6px;margin:0 0 6px}
.wk-kasten-titel button{border:1px solid var(--linie-2);background:var(--grund);font-size:.72rem;letter-spacing:.04em;text-transform:none;font-weight:600;color:var(--leise);padding:1px 7px;cursor:pointer;border-radius:2px}
.wk-hauptmenue{padding-top:18px}
.wk-hauptmenue h3{font-size:.8rem;font-weight:600;color:var(--leise);margin:14px 0 4px}
.wk-hauptmenue ul{list-style:none;margin:0;padding:0}
.wk-hauptmenue li a{display:block;padding:3px 0;font-size:.94rem}
.wk-toc{position:sticky;top:12px;margin-top:22px;max-height:calc(100vh - 24px);overflow:auto;padding-bottom:20px;scrollbar-width:thin}
.wk-toc ol{list-style:none;margin:0;padding:0}
.wk-toc ol ol{padding-left:12px}
.wk-toc a{display:block;padding:4px 0 4px 10px;border-left:2px solid transparent;color:var(--text-2);font-size:.92rem;line-height:1.35}
.wk-toc a:hover{color:var(--link);text-decoration:none}
.wk-toc a.aktiv{border-left-color:var(--akzent);color:var(--akzent);font-weight:600}
.wk-toc .wk-toc-oben{font-weight:600}
.wk-darstellung{position:sticky;top:12px;padding-top:18px}
.wk-darstellung fieldset{border:0;margin:0 0 14px;padding:0}
.wk-darstellung legend{font-weight:600;font-size:.9rem;margin-bottom:4px;padding:0}
.wk-darstellung label{display:flex;align-items:center;gap:8px;font-size:.92rem;padding:2px 0;cursor:pointer}
.wk-darstellung input{accent-color:var(--navy-3);margin:0}

/* ---------- Titel und Reiter */
.wk-titelzeile{display:flex;align-items:flex-end;gap:12px;border-bottom:1px solid var(--linie-2);padding-top:20px}
.wk-titel{font-family:var(--serif);font-weight:400;font-size:2.1rem;line-height:1.25;margin:0 0 4px;color:var(--text);overflow-wrap:anywhere}
.wk-titel .ns{color:var(--leise)}
.wk-toc-knopf{display:none;border:1px solid var(--linie-2);background:var(--grund);width:36px;height:36px;margin-bottom:8px;cursor:pointer;border-radius:2px;place-items:center;color:var(--text)}
.wk-reiter{display:flex;justify-content:space-between;align-items:flex-end;gap:8px;border-bottom:1px solid var(--linie);margin-bottom:6px;flex-wrap:wrap}
.wk-reiter ul{display:flex;list-style:none;margin:0;padding:0;gap:2px;flex-wrap:wrap}
.wk-reiter li>a,.wk-reiter li>button,.wk-reiter summary{display:inline-flex;align-items:center;gap:5px;padding:8px 9px 7px;font-size:.93rem;color:var(--link);border:0;
 border-bottom:2px solid transparent;background:none;cursor:pointer;list-style:none;margin-bottom:-1px}
.wk-reiter summary::-webkit-details-marker{display:none}
.wk-reiter li.aktiv>a{color:var(--text);border-bottom-color:var(--akzent);font-weight:600}
.wk-reiter li>a:hover,.wk-reiter summary:hover{text-decoration:none;border-bottom-color:var(--linie-2)}
.wk-reiter li>a.neu{color:var(--link-neu)}
.wk-reiter .wk-stern{width:18px;height:18px}
.wk-reiter .beobachtet .wk-stern{fill:var(--akzent);stroke:var(--akzent)}
.wk-reiter form{margin:0}
.wk-reiter .wk-menue{top:38px}
.wk-unter{font-size:.86rem;color:var(--leise);margin:4px 0 14px}
.wk-unter a{color:var(--link)}
.wk-weiter{font-size:.86rem;color:var(--leise);margin:-8px 0 12px}

/* ---------- Artikeltext */
.wk-text{font-size:var(--schrift);line-height:1.65;overflow-wrap:break-word}
.wk-text::after{content:"";display:table;clear:both}
.wk-text p{margin:.5em 0 .9em}
.wk-text h2,.wk-text h3,.wk-text h4,.wk-text h5,.wk-text h6{color:var(--text);margin:0}
.wk-text h2{font-family:var(--serif);font-weight:400;font-size:1.6em;line-height:1.3}
.wk-text h3{font-size:1.2em;font-weight:700;line-height:1.4}
.wk-text h4{font-size:1.05em;font-weight:700}.wk-text h5,.wk-text h6{font-size:1em;font-weight:700}
.abschnitt-kopf{display:flex;align-items:baseline;gap:10px;margin:1.1em 0 .35em}
.abschnitt-h2{border-bottom:1px solid var(--linie-2);padding-bottom:2px;margin-top:1.4em}
.abschnitt-bearbeiten{font-size:.78rem;font-family:var(--sans);color:var(--leise);white-space:nowrap}
.abschnitt-bearbeiten::before{content:"[ "}.abschnitt-bearbeiten::after{content:" ]"}
.wk-text ul,.wk-text ol{margin:.3em 0 .8em 1.5em;padding:0}.wk-text li{margin-bottom:.15em}
.wk-text li>ul,.wk-text li>ol{margin-top:.15em;margin-bottom:.1em}
.wk-text dl{margin:.3em 0 .8em}.wk-text dt{font-weight:700}.wk-text dd{margin-left:1.6em}
.wk-text hr{border:0;border-top:1px solid var(--linie-2);margin:1em 0}
.wk-text blockquote{margin:1em 0;padding:.2em 0 .2em 1.2em;border-left:3px solid var(--linie-2);color:var(--text-2)}
.wk-text code,.wk-text kbd,.wk-text tt{font-family:var(--mono);font-size:.88em;background:var(--flaeche-2);padding:1px 4px;border-radius:2px}
.wk-text pre{font-family:var(--mono);font-size:.88em;background:var(--flaeche);border:1px solid var(--linie);padding:12px 14px;overflow:auto;white-space:pre-wrap}
.wk-text mark{background:var(--markiert);color:inherit}
.wk-text .zentriert{text-align:center}
.wk-text sup.ref{font-size:.75em;line-height:1;white-space:nowrap}
.wk-text sup.ref a{color:var(--link)}
.fehler{color:var(--minus);font-weight:600}
.einzelnachweise{font-size:.9em;margin-left:1.8em!important}
.einzelnachweise li:target{background:var(--markiert)}
.ref-zurueck a{font-weight:700}
.hatnote{font-style:italic;color:var(--text-2);padding-left:1.6em;margin:0 0 .7em;position:relative;font-size:.95em}
.hatnote-zeichen{position:absolute;left:.2em;font-style:normal;color:var(--leise)}
.hatnote-kursiv{padding-left:0}
.zitat{margin:1.2em 0;padding:.3em 1.4em;border-left:3px solid var(--akzent);font-family:var(--serif);font-size:1.12em;font-style:italic}
.zitat footer{font-family:var(--sans);font-style:normal;font-size:.82em;color:var(--leise);margin-top:.3em}
.zitat footer::before{content:"— "}
.baustein{margin:0 0 1em;padding:10px 14px;border:1px solid var(--linie-2);border-left:5px solid var(--warn-rand);background:var(--warn-grund);font-size:.92em;clear:none}
.baustein-loeschen{border-left-color:var(--fehler-rand);background:var(--fehler-grund)}
.baustein-baustelle{border-left-color:#d9822b}
.baustein-ooc{border-left-color:var(--navy-4);background:var(--flaeche)}
.baustein-bkl{border-left-color:var(--akzent);background:var(--flaeche)}
.baustein-grund{display:block;margin-top:2px}
.navleiste{clear:both;border:1px solid var(--linie-2);margin:1.5em 0 .5em;font-size:.9em;background:var(--grund)}
.navleiste summary{background:var(--navy);color:#fff;text-align:center;padding:5px 30px;font-weight:600;cursor:pointer;position:relative;list-style:none}
:root[data-wk-farbe="dunkel"] .navleiste summary{background:var(--flaeche-2);color:var(--text)}
.navleiste summary::-webkit-details-marker{display:none}
.navleiste summary::after{content:"[Einklappen]";position:absolute;right:10px;font-weight:400;font-size:.85em;opacity:.8}
.navleiste:not([open]) summary::after{content:"[Ausklappen]"}
.navleiste summary a{color:#fff}
.navleiste-inhalt{padding:8px 14px;text-align:center;line-height:1.9}
.navleiste-inhalt p{margin:0}

/* Infobox */
.infobox{float:right;clear:right;width:22.5em;margin:.3em 0 1em 1.4em;border:1px solid var(--linie-2);background:var(--flaeche);border-collapse:collapse;font-size:.88em;line-height:1.45}
.infobox caption.ib-kopf{caption-side:top;background:var(--navy);color:#fff;font-family:var(--serif);font-size:1.32em;font-weight:600;padding:8px 10px;line-height:1.25;text-align:center;border:1px solid var(--navy)}
:root[data-wk-farbe="dunkel"] .infobox caption.ib-kopf{background:var(--flaeche-2);border-color:var(--linie-2);color:var(--text)}
.ib-unter{display:block;font-family:var(--sans);font-size:.72em;font-weight:400;opacity:.85;margin-top:2px}
.infobox th,.infobox td{padding:5px 9px;vertical-align:top;border-top:1px solid var(--linie);text-align:left}
.infobox th{width:42%;font-weight:600;color:var(--text)}
.infobox td.ib-bilder,.infobox td.ib-bild,.infobox td.ib-karte{text-align:center;padding:10px 8px;background:var(--grund)}
.ib-bilderreihe{display:flex;justify-content:center;gap:18px;align-items:flex-end;flex-wrap:wrap}
.ib-bilderreihe figure{margin:0}.ib-bilderreihe figcaption{font-size:.88em;color:var(--leise);margin-top:4px}
.ib-bilderreihe img{max-height:120px;width:auto;object-fit:contain}
.ib-flagge img{border:1px solid var(--linie-2)}
.ib-bild img,.ib-karte img{max-width:100%;height:auto}
.ib-logo img{max-height:210px;width:auto}
.ib-bildtext{font-size:.9em;color:var(--leise);margin-top:4px;line-height:1.35}
.infobox th.ib-abschnitt{background:var(--navy-10);text-align:center;width:auto;color:var(--text)}
.infobox ul{margin:0 0 0 1.1em}.infobox p{margin:0}

/* Bilder */
figure.mini{margin:.3em 0 1em 1.4em;float:right;clear:right;border:1px solid var(--linie-2);background:var(--flaeche);padding:4px;max-width:100%}
figure.mini-links{float:left;clear:left;margin:.3em 1.4em 1em 0}
figure.mini-zentriert,figure.mini-ohne{float:none;clear:both;margin:.5em auto 1em}
figure.mini img{display:block;max-width:100%;height:auto;background:var(--grund)}
figure.mini figcaption{font-size:.86em;line-height:1.4;padding:5px 3px 2px;color:var(--text-2)}
figure.mini .lupe{float:right;width:16px;height:16px;margin:2px 0 2px 6px;opacity:.55;background:currentColor;
 -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M9 1h6v6h-2V4.4L9.7 7.7 8.3 6.3 11.6 3H9zM1 9h2v2.6l3.3-3.3 1.4 1.4L4.4 13H7v2H1z'/%3E%3C/svg%3E") center/contain no-repeat;
 mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M9 1h6v6h-2V4.4L9.7 7.7 8.3 6.3 11.6 3H9zM1 9h2v2.6l3.3-3.3 1.4 1.4L4.4 13H7v2H1z'/%3E%3C/svg%3E") center/contain no-repeat}
.bild-rechts{float:right;clear:right;margin:.3em 0 1em 1.4em}.bild-links{float:left;margin:.3em 1.4em 1em 0}.bild-zentriert{text-align:center;margin:.5em 0}
.wk-text img{max-width:100%;height:auto}
.galerie{list-style:none;margin:1em 0!important;padding:0;display:flex;flex-wrap:wrap;gap:12px;clear:both}
.galerie li{width:190px;border:1px solid var(--linie);background:var(--flaeche);padding:6px;text-align:center;margin:0}
.galerie li img{height:150px;width:auto;max-width:100%;object-fit:contain}
.galerie-text{font-size:.85em;color:var(--text-2);margin-top:4px;line-height:1.35}

/* Tabellen */
.tabelle-rahmen{overflow-x:auto;margin:1em 0;max-width:100%}
.wikitable{border-collapse:collapse;background:var(--grund);font-size:.94em;border:1px solid var(--linie-2)}
.wikitable caption{font-weight:700;padding:4px;text-align:left}
.wikitable th,.wikitable td{border:1px solid var(--linie-2);padding:5px 10px;vertical-align:top}
.wikitable th{background:var(--navy-10);text-align:center;font-weight:700}
.wikitable tr:nth-child(even) td{background:var(--flaeche)}
.sortable th{cursor:pointer;position:relative;padding-right:22px}
.sortable th::after{content:"⇅";position:absolute;right:6px;opacity:.45;font-size:.8em}
.sortable th[data-ord="auf"]::after{content:"▲";opacity:.8}.sortable th[data-ord="ab"]::after{content:"▼";opacity:.8}
table.ohne-rahmen,table.ohne-rahmen td,table.ohne-rahmen th{border:0;background:none}

/* Hauptseite */
.hs-willkommen{display:flex;align-items:center;gap:22px;border:1px solid var(--linie-2);background:linear-gradient(120deg,var(--flaeche) 0%,var(--grund) 70%);padding:20px 26px;margin:6px 0 18px;position:relative;overflow:hidden}
.hs-willkommen img{width:86px;height:86px;object-fit:contain;flex:0 0 auto}
.hs-willkommen h2{font-family:var(--serif);font-weight:500;font-size:1.9em;margin:0;line-height:1.15;border:0}
.hs-willkommen p{margin:.3em 0 0;color:var(--text-2)}
.hs-willkommen .hs-zahl{font-weight:700;color:var(--akzent)}
.hs-spalten{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:18px;clear:both}
.hs-spalte{min-width:0;display:flex;flex-direction:column;gap:18px}
.hs-kasten{border:1px solid var(--linie-2);background:var(--grund)}
.hs-kopf{margin:0!important;font-family:var(--serif)!important;font-weight:600!important;font-size:1.22em!important;padding:6px 14px;background:var(--navy-10);border-bottom:1px solid var(--linie-2);color:var(--akzent)}
.hs-navy .hs-kopf{background:var(--navy);color:#fff}
:root[data-wk-farbe="dunkel"] .hs-navy .hs-kopf{background:var(--flaeche-2);color:var(--text)}
.hs-inhalt{padding:10px 16px 12px}.hs-inhalt>p:first-child{margin-top:0}
.hs-inhalt::after{content:"";display:table;clear:both}
.hs-aufmacher img{float:left;margin:4px 14px 6px 0;max-width:130px;height:auto;border:1px solid var(--linie)}
.hs-mehr{font-weight:600;font-size:.92em}
.hs-liste{margin:0!important;padding:0!important;list-style:none}
.hs-liste li{padding:4px 0;border-bottom:1px solid var(--linie);margin:0}
.hs-liste li:last-child{border-bottom:0}
.hs-liste small{color:var(--leise)}
.hs-portale{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.hs-portale a{display:flex;flex-direction:column;align-items:center;gap:6px;padding:12px 8px;border:1px solid var(--linie);background:var(--flaeche);text-align:center;font-weight:600;color:var(--akzent)}
.hs-portale a:hover{border-color:var(--akzent);text-decoration:none}
.hs-portale img{width:100%;height:92px;object-fit:contain}

/* Kategorien, Fuß, Hinweise */
.wk-kategorien{clear:both;border:1px solid var(--linie-2);background:var(--flaeche);padding:7px 12px;margin:2em 0 0;font-size:.9em}
.wk-kategorien ul{display:inline;list-style:none;margin:0;padding:0}.wk-kategorien li{display:inline}
.wk-kategorien li+li::before{content:" | ";color:var(--leise)}
.wk-kategorien .versteckt{color:var(--leise);display:block;margin-top:3px}
.wk-fuss{clear:both;max-width:var(--seite-max);margin:40px auto 0;padding:18px 24px 34px;border-top:1px solid var(--linie);font-size:.82rem;color:var(--leise);display:flex;gap:20px;align-items:flex-start}
.wk-fuss img{width:42px;height:42px;object-fit:contain;opacity:.85}
.wk-fuss p{margin:0 0 6px}.wk-fuss ul{list-style:none;margin:6px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:4px 16px}
.wk-box{border:1px solid var(--linie-2);background:var(--flaeche);padding:12px 16px;margin:0 0 16px;font-size:.95em}
.wk-box.warn{border-left:5px solid var(--warn-rand);background:var(--warn-grund)}
.wk-box.fehler{border-left:5px solid var(--fehler-rand);background:var(--fehler-grund);color:var(--text)}
.wk-box.ok{border-left:5px solid var(--ok-rand);background:var(--ok-grund)}
.wk-box.info{border-left:5px solid var(--navy-3)}
.wk-box p{margin:.2em 0}.wk-box p+p{margin-top:.5em}
.wk-leise{color:var(--leise)}
.wk-klein{font-size:.88em}

/* Formulare */
.wk-knopf{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:36px;padding:0 14px;border:1px solid var(--linie-2);background:var(--grund);color:var(--text);
 font-weight:600;cursor:pointer;border-radius:2px;font-size:.95rem;text-decoration:none!important}
.wk-knopf:hover{background:var(--flaeche-2)}
.wk-knopf.haupt{background:var(--akzent);border-color:var(--akzent);color:var(--auf-akzent)}
.wk-knopf.haupt:hover{filter:brightness(1.12)}
.wk-knopf.gefahr{background:var(--minus);border-color:var(--minus);color:#fff}
:root[data-wk-farbe="dunkel"] .wk-knopf.gefahr{color:#1b0b09}
.wk-feld{display:block;margin:0 0 12px}
.wk-feld>span{display:block;font-weight:600;font-size:.92rem;margin-bottom:4px}
.wk-feld input[type=text],.wk-feld input[type=search],.wk-feld input[type=file],.wk-feld select,.wk-feld textarea,.wk-eingabe{width:100%;max-width:640px;min-height:36px;border:1px solid var(--linie-2);
 background:var(--grund);padding:6px 10px;border-radius:2px}
.wk-feld textarea{max-width:none}
.wk-feld small{display:block;color:var(--leise);font-size:.85rem;margin-top:3px}
.wk-haken{display:inline-flex;align-items:center;gap:7px;margin:0 16px 10px 0;font-size:.95rem;cursor:pointer}
.wk-knoepfe{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:12px 0}
.wk-editor{border:1px solid var(--linie-2);background:var(--grund)}
.wk-werkzeugleiste{display:flex;flex-wrap:wrap;gap:2px;padding:5px;border-bottom:1px solid var(--linie);background:var(--flaeche)}
.wk-werkzeugleiste button,.wk-werkzeugleiste select{min-width:34px;height:32px;border:1px solid transparent;background:none;cursor:pointer;border-radius:2px;padding:0 8px;font-size:.9rem;color:var(--text)}
.wk-werkzeugleiste button:hover{border-color:var(--linie-2);background:var(--grund)}
.wk-werkzeugleiste select{border-color:var(--linie);background:var(--grund);max-width:190px}
.wk-werkzeugleiste .trenn{width:1px;background:var(--linie-2);margin:4px 5px}
.wk-editor textarea{display:block;width:100%;min-height:28em;border:0;padding:12px 14px;font-family:var(--mono);font-size:14px;line-height:1.55;resize:vertical;background:var(--grund);outline:0;tab-size:4}
.wk-vorschau-kopf{border:1px solid var(--warn-rand);background:var(--warn-grund);padding:8px 14px;margin:0 0 12px;font-weight:600}
.wk-vorschau{border:1px dashed var(--linie-2);padding:4px 20px 16px;margin-bottom:22px}

/* Versionen, Unterschiede, Listen */
.wk-liste{list-style:none;margin:0;padding:0}
.wk-liste li{padding:5px 0;border-bottom:1px solid var(--linie);font-size:.94rem;line-height:1.5}
.wk-liste li.aktuell{background:var(--flaeche)}
.wk-tag{font-family:var(--serif);font-size:1.2rem;font-weight:500;margin:18px 0 4px;border-bottom:1px solid var(--linie-2)}
.wk-plus{color:var(--plus);font-weight:600}.wk-minus{color:var(--minus);font-weight:600}.wk-null{color:var(--leise)}
.wk-gross{font-weight:700}
.wk-kommentar{color:var(--leise);font-style:italic}.wk-kommentar a{font-style:normal}
.wk-markierung{display:inline-block;font-weight:700;font-size:.78em;padding:0 4px;border:1px solid var(--linie-2);border-radius:2px;margin-right:3px;color:var(--text-2)}
.wk-markierung.n{color:var(--plus);border-color:var(--plus)}
.wk-diff{width:100%;border-collapse:separate;border-spacing:6px 2px;table-layout:fixed;font-size:.9rem;margin:10px 0 24px}
.wk-diff td{vertical-align:top;padding:4px 8px;font-family:var(--mono);font-size:.86rem;white-space:pre-wrap;word-wrap:break-word;line-height:1.5}
.wk-diff td.kopf{font-family:var(--sans);font-size:.9rem;text-align:center;white-space:normal;padding:8px 6px;border-bottom:1px solid var(--linie)}
.wk-diff td.zeile{font-family:var(--sans);font-weight:700;font-size:.82rem;color:var(--leise);white-space:normal;padding-top:12px}
.wk-diff td.del{border:1px solid var(--linie);border-left:4px solid var(--del-rand)}
.wk-diff td.ins{border:1px solid var(--linie);border-left:4px solid var(--ins-rand)}
.wk-diff td.ctx{color:var(--text-2);background:var(--flaeche);border:1px solid var(--linie);border-left:4px solid var(--linie)}
.wk-diff td.leer{background:none}
.wk-diff del{background:var(--del-grund);text-decoration:none;font-weight:700;border-radius:2px}
.wk-diff ins{background:var(--ins-grund);text-decoration:none;font-weight:700;border-radius:2px}
.wk-diff .zeichen{width:16px;font-family:var(--sans);color:var(--leise);text-align:center;padding:4px 0}
.wk-tabelle{border-collapse:collapse;width:100%;font-size:.94rem;margin:8px 0 18px}
.wk-tabelle th,.wk-tabelle td{text-align:left;border-bottom:1px solid var(--linie);padding:7px 10px;vertical-align:top}
.wk-tabelle th{background:var(--flaeche-2);font-weight:600}
.wk-alphabet{columns:3 220px;column-gap:28px;margin:0 0 16px}
.wk-alphabet h3{font-size:1.05rem;margin:10px 0 4px;break-after:avoid}
.wk-alphabet ul{list-style:none;margin:0;padding:0}.wk-alphabet li{break-inside:avoid;padding:1px 0}
.wk-treffer{list-style:none;margin:0;padding:0}
.wk-treffer li{margin:0 0 16px;display:flex;gap:14px}
.wk-treffer .tb{width:64px;height:64px;flex:0 0 64px;border:1px solid var(--linie);background:var(--flaeche) center/contain no-repeat}
.wk-treffer a.t{font-size:1.08rem;font-weight:600}
.wk-treffer .s{font-size:.92rem;color:var(--text-2)}.wk-treffer .m{font-size:.82rem;color:var(--leise)}
.wk-treffer mark{background:var(--markiert);font-weight:700;color:inherit}
.wk-seitenzahl{display:flex;gap:12px;margin:12px 0;font-size:.92rem}
.wk-filter{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;border:1px solid var(--linie);background:var(--flaeche);padding:10px 14px;margin:0 0 14px;font-size:.92rem}
.wk-filter select,.wk-filter input{min-height:32px;border:1px solid var(--linie-2);background:var(--grund);padding:2px 8px;border-radius:2px}
.wk-datei-bild{margin:0 0 14px;text-align:center;background:repeating-conic-gradient(var(--flaeche-2) 0% 25%,var(--grund) 0% 50%) 50%/20px 20px;border:1px solid var(--linie);padding:14px}
.wk-datei-bild img{max-width:100%;height:auto}
.wk-spezial{columns:2 300px;column-gap:40px}
.wk-spezial section{break-inside:avoid;margin-bottom:14px}
.wk-spezial h2{font-family:var(--serif);font-weight:500;font-size:1.3rem;margin:0 0 4px;border-bottom:1px solid var(--linie)}
.wk-spezial ul{margin:0;padding-left:1.2em}

/* Linkvorschau (wie Wikipedia „Seitenvorschau“) */
.wk-popup{position:absolute;z-index:80;width:340px;background:var(--grund);border:1px solid var(--linie-2);box-shadow:0 14px 36px rgba(1,37,71,.22);
 font-size:.92rem;line-height:1.5;display:none;overflow:hidden}
.wk-popup.offen{display:block}
.wk-popup .pb{height:170px;background:var(--flaeche) center/contain no-repeat;border-bottom:1px solid var(--linie)}
.wk-popup .pt{padding:10px 14px 12px}.wk-popup b{display:block;font-family:var(--serif);font-size:1.15rem;font-weight:600;margin-bottom:3px}
.wk-popup .pt p{margin:0;color:var(--text-2);display:-webkit-box;-webkit-line-clamp:7;-webkit-box-orient:vertical;overflow:hidden}

.hauptseite .wk-titelzeile{border:0;padding-top:6px}.hauptseite .wk-titel{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
/* Schmal */
.wk-schleier{display:none}
@media (max-width:1399px){
 .wk-seite{grid-template-columns:15.5rem minmax(0,1fr);grid-template-areas:"links inhalt"}
 :root[data-wk-menue="aus"] .wk-seite{grid-template-columns:0 minmax(0,1fr)}
 .wk-spalte-r{display:none}.wk-nur-schmal{display:inline-flex}
}
@media (max-width:999px){
 .wk-kopf{padding:8px 12px;gap:8px;flex-wrap:wrap}
 .wk-marke small{display:none}.wk-marke b{font-size:1.25rem}.wk-marke img{width:38px;height:38px}
 .wk-suche{order:3;flex:1 1 100%;max-width:none;min-width:0}.wk-suche input{width:0}
 .wikitable,.wk-tabelle{display:block;overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
 .tabelle-rahmen .wikitable{display:table}
 .wk-seite,:root[data-wk-menue="aus"] .wk-seite{display:block;padding:0 14px}
 .wk-spalte-l{position:fixed;inset:0 auto 0 0;width:min(300px,86vw);background:var(--grund);z-index:90;transform:translateX(-102%);transition:transform .2s;
  overflow:auto;padding:0 18px 20px;border-right:1px solid var(--linie-2)}
 :root[data-wk-menue="aus"] .wk-spalte-l .wk-hauptmenue{display:block}
 .wk-menue-offen .wk-spalte-l{transform:none}
 .wk-menue-offen .wk-schleier{display:block;position:fixed;inset:0;background:rgba(1,20,40,.45);z-index:85}
 .wk-spalte-l .wk-toc{display:none}
 .wk-toc-knopf{display:grid}
 .wk-toc-mobil{position:relative}
 .wk-toc-mobil .wk-toc{display:block;position:absolute;z-index:70;background:var(--grund);border:1px solid var(--linie-2);box-shadow:0 10px 28px rgba(1,37,71,.18);
  padding:10px 14px;margin:0;max-height:70vh;width:min(360px,92vw);top:0}
 .wk-titel{font-size:1.7rem}
 .infobox{float:none;width:auto;margin:0 0 1em}
 figure.mini,figure.mini-links{float:none;margin:.6em auto 1em}
 .hs-spalten{grid-template-columns:1fr}
 .wk-diff{border-spacing:2px}.wk-diff td{font-size:.78rem;padding:3px 5px}
 .wk-fuss{padding:16px 14px 30px}
 .wk-popup{display:none!important}
}
@media (max-width:520px){.wk-reiter li>a,.wk-reiter summary{padding:7px 6px;font-size:.88rem}.wk-konto .wk-text-weg{display:none}.hs-willkommen{flex-direction:column;text-align:center}}
@media print{.wk-band,.wk-kopf,.wk-spalte-l,.wk-spalte-r,.wk-reiter,.abschnitt-bearbeiten,.wk-fuss ul,.wk-toc-knopf{display:none!important}
 .wk-seite{display:block}.wk-text a{color:inherit}body{font-size:12pt}}
</style>"""

JS = r"""<script>(function(){
var d=document.documentElement;
function $(s,e){return (e||document).querySelector(s)}function $$(s,e){return Array.prototype.slice.call((e||document).querySelectorAll(s))}
/* Hauptmenü: am Desktop an-/abheften, schmal als Schublade */
$$('[data-wk-menue-knopf]').forEach(function(b){b.addEventListener('click',function(){
 if(matchMedia('(max-width:999px)').matches){document.body.classList.toggle('wk-menue-offen');return}
 var aus=d.getAttribute('data-wk-menue')==='aus';if(aus){d.removeAttribute('data-wk-menue');localStorage.removeItem('wk-menue')}else{d.setAttribute('data-wk-menue','aus');localStorage.setItem('wk-menue','aus')}})});
var schl=$('.wk-schleier');if(schl)schl.addEventListener('click',function(){document.body.classList.remove('wk-menue-offen')});
/* Ausklappmenüs schließen */
document.addEventListener('click',function(e){$$('details.wk-ausklapp[open]').forEach(function(x){if(!x.contains(e.target))x.removeAttribute('open')})});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){$$('details.wk-ausklapp[open]').forEach(function(x){x.removeAttribute('open')});document.body.classList.remove('wk-menue-offen')}});
/* Darstellung */
function setzen(k,w){if(k==='farbe'){localStorage.setItem('wk-farbe',w);var f=w;if(w==='auto'){f=matchMedia('(prefers-color-scheme: dark)').matches?'dunkel':'hell'}d.setAttribute('data-wk-farbe',f)}
 else{localStorage.setItem('wk-'+k,w);d.setAttribute('data-wk-'+k,w)}$$('input[data-wk-einst="'+k+'"]').forEach(function(i){i.checked=i.value===w})}
$$('input[data-wk-einst]').forEach(function(i){var k=i.getAttribute('data-wk-einst');var w=localStorage.getItem('wk-'+k)||(k==='farbe'?'auto':'standard');i.checked=i.value===w;
 i.addEventListener('change',function(){setzen(k,i.value)})});
/* Inhaltsverzeichnis: aktiver Abschnitt, mobil aufklappen */
var tocLinks=$$('.wk-spalte-l .wk-toc a[href^="#"]');
if(tocLinks.length&&'IntersectionObserver' in window){var ziele=tocLinks.map(function(a){return document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))}).filter(Boolean);
 var akt=null;function markieren(){var y=window.scrollY+110,best=null;ziele.forEach(function(z){if(z.getBoundingClientRect().top+window.scrollY<=y)best=z});
  var id=best?best.id:null;if(id===akt)return;akt=id;tocLinks.forEach(function(a){a.classList.toggle('aktiv',id?decodeURIComponent(a.getAttribute('href').slice(1))===id:a.classList.contains('wk-toc-oben'))})}
 window.addEventListener('scroll',markieren,{passive:true});markieren()}
var tk=$('.wk-toc-knopf');if(tk){tk.addEventListener('click',function(e){e.stopPropagation();var m=$('.wk-toc-mobil');m.hidden=!m.hidden});
 document.addEventListener('click',function(e){var m=$('.wk-toc-mobil');if(m&&!m.hidden&&!m.contains(e.target))m.hidden=true})}
/* Suchvorschläge */
var sf=$('.wk-suche input'),vb=$('.wk-vorschlaege'),timer=null,auswahl=-1;
if(sf&&vb){sf.addEventListener('input',function(){clearTimeout(timer);var q=sf.value.trim();if(!q){vb.classList.remove('offen');return}
 timer=setTimeout(function(){fetch('/wiki/_vorschlaege?q='+encodeURIComponent(q)).then(function(r){return r.json()}).then(function(l){auswahl=-1;
  vb.innerHTML='';l.forEach(function(t){var a=document.createElement('a');a.href=t.url;var b=document.createElement('span');b.className='vb';if(t.bild)b.style.backgroundImage='url("'+t.bild+'")';
   var s=document.createElement('span');var bb=document.createElement('b');bb.textContent=t.titel;var sm=document.createElement('small');sm.textContent=t.text||'';s.appendChild(bb);s.appendChild(sm);a.appendChild(b);a.appendChild(s);vb.appendChild(a)});
  var alle=document.createElement('a');alle.className='alle';alle.href='/wiki/Spezial:Suche?suche='+encodeURIComponent(q)+'&volltext=1';alle.textContent='Volltextsuche nach „'+q+'“';vb.appendChild(alle);
  vb.classList.add('offen')}).catch(function(){})},160)});
 sf.addEventListener('keydown',function(e){var as=$$('a',vb);if(!vb.classList.contains('offen')||!as.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();auswahl=(auswahl+(e.key==='ArrowDown'?1:-1)+as.length)%as.length;as.forEach(function(a,i){a.classList.toggle('aktiv',i===auswahl)})}
  else if(e.key==='Enter'&&auswahl>=0){e.preventDefault();location.href=as[auswahl].href}});
 document.addEventListener('click',function(e){if(!$('.wk-suche').contains(e.target))vb.classList.remove('offen')})}
/* Sortierbare Tabellen */
$$('table.sortable').forEach(function(t){var kopf=t.rows[0];if(!kopf)return;$$('th',kopf).forEach(function(th,idx){th.addEventListener('click',function(){
 var auf=th.getAttribute('data-ord')!=='auf';$$('th',kopf).forEach(function(x){x.removeAttribute('data-ord')});th.setAttribute('data-ord',auf?'auf':'ab');
 var zeilen=Array.prototype.slice.call(t.rows,1);function w(r){var c=r.cells[idx];var s=c?c.textContent.trim():'';var n=s.replace(/\./g,'').replace(',','.').replace(/[^\d.\-]/g,'');
  return (n&&!isNaN(parseFloat(n))&&/^[\d\s.,\-+%€Krkm²]+$/.test(s))?parseFloat(n):s.toLowerCase()}
 zeilen.sort(function(a,b){var x=w(a),y=w(b);if(typeof x==='number'&&typeof y==='number')return auf?x-y:y-x;return auf?String(x).localeCompare(String(y),'de'):String(y).localeCompare(String(x),'de')});
 zeilen.forEach(function(r){r.parentNode.appendChild(r)})})})});
/* Linkvorschau */
var pop=null,ptimer=null,cache={};
function zeigen(a){var u=new URL(a.href,location.href);var t=decodeURIComponent(u.pathname.replace(/^\/wiki\//,''));if(!t||/^Spezial:|^_/.test(t))return;
 function fuellen(j){if(!j||!j.text)return;if(!pop){pop=document.createElement('div');pop.className='wk-popup';document.body.appendChild(pop);
  pop.addEventListener('mouseleave',function(){pop.classList.remove('offen')})}
  pop.innerHTML='';if(j.bild){var b=document.createElement('div');b.className='pb';b.style.backgroundImage='url("'+j.bild+'")';pop.appendChild(b)}
  var tt=document.createElement('div');tt.className='pt';var h=document.createElement('b');h.textContent=j.titel;var p=document.createElement('p');p.textContent=j.text;tt.appendChild(h);tt.appendChild(p);pop.appendChild(tt);
  var r=a.getBoundingClientRect();pop.style.left=Math.max(8,Math.min(window.scrollX+r.left,window.scrollX+document.documentElement.clientWidth-352))+'px';pop.style.top=(window.scrollY+r.bottom+8)+'px';pop.classList.add('offen')}
 if(cache[t]!==undefined){fuellen(cache[t]);return}
 fetch('/wiki/_vorschau?titel='+encodeURIComponent(t)).then(function(r){return r.ok?r.json():null}).then(function(j){cache[t]=j;fuellen(j)}).catch(function(){})}
$$('.wk-text a[href^="/wiki/"]:not(.neu):not(.bild-link):not(.lupe)').forEach(function(a){
 a.addEventListener('mouseenter',function(){clearTimeout(ptimer);ptimer=setTimeout(function(){zeigen(a)},450)});
 a.addEventListener('mouseleave',function(){clearTimeout(ptimer);setTimeout(function(){if(pop&&!pop.matches(':hover'))pop.classList.remove('offen')},200)});
 a.removeAttribute('title')});
/* Editor */
var ta=$('#wk-quelltext');
if(ta){var geaendert=false,start=ta.value;ta.addEventListener('input',function(){geaendert=ta.value!==start});
 window.addEventListener('beforeunload',function(e){if(geaendert){e.preventDefault();e.returnValue=''}});
 $$('form').forEach(function(f){f.addEventListener('submit',function(){geaendert=false})});
 function einfuegen(vor,nach,beispiel){var s=ta.selectionStart,e=ta.selectionEnd,txt=ta.value.slice(s,e)||beispiel||'';
  ta.setRangeText(vor+txt+nach,s,e,'end');if(!ta.value.slice(s,e).length){}ta.focus();var p=s+vor.length;ta.setSelectionRange(p,p+txt.length);ta.dispatchEvent(new Event('input'))}
 $$('[data-wk-einfuegen]').forEach(function(b){b.addEventListener('click',function(){var w=JSON.parse(b.getAttribute('data-wk-einfuegen'));einfuegen(w[0],w[1],w[2])})});
 var vs=$('#wk-vorlagen-wahl');if(vs)vs.addEventListener('change',function(){if(vs.value){einfuegen(vs.value,'','');vs.selectedIndex=0}});
 ta.addEventListener('keydown',function(e){if((e.ctrlKey||e.metaKey)&&e.key==='b'){e.preventDefault();einfuegen("'''","'''","fetter Text")}
  if((e.ctrlKey||e.metaKey)&&e.key==='i'){e.preventDefault();einfuegen("''","''","kursiver Text")}
  if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();var k=$('button[name=aktion][value=speichern]');if(k)k.click()}})}
/* Versionsvergleich: Auswahl begrenzen */
var vf=$('#wk-versionen');if(vf){function pruefen(){var a=$('input[name=alt]:checked',vf),n=$('input[name=neu]:checked',vf);var ai=a?+a.getAttribute('data-i'):-1,ni=n?+n.getAttribute('data-i'):-1;
 $$('input[name=alt]',vf).forEach(function(x){x.style.visibility=(+x.getAttribute('data-i')<=ni)?'hidden':''});$$('input[name=neu]',vf).forEach(function(x){x.style.visibility=(+x.getAttribute('data-i')>=ai&&ai>=0)?'hidden':''})}
 vf.addEventListener('change',pruefen);pruefen()}
addEventListener('pageshow',function(e){if(e.persisted)location.reload()});
})();</script>"""

ICONS = {
    "menue": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>',
    "lupe": '<svg class="wk-ico wk-lupe" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>',
    "person": '<svg class="wk-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.5" r="3.8"/><path d="M4.5 20c1.2-3.8 4-5.6 7.5-5.6s6.3 1.8 7.5 5.6"/></svg>',
    "stern": '<svg class="wk-stern wk-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3.6 2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg>',
    "pfeil": '<svg class="wk-ico" viewBox="0 0 24 24" aria-hidden="true" style="width:14px;height:14px"><path d="m6 9 6 6 6-6"/></svg>',
    "liste": '<svg class="wk-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/></svg>',
    "auge": '<svg class="wk-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/></svg>',
    "darstellung": '<svg class="wk-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v17A8.5 8.5 0 0 0 12 3.5z" fill="currentColor"/></svg>',
}
