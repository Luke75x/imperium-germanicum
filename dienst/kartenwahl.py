"""Kartenwahl „Wähle deine Karte“ (/schatzamt/bankkarte/waehlen, seit 28.11.2026) – im Stil der Trade-Republic-Kartenauswahl.

Ablauf (Nutzervorgabe): Erster Schatzamt-Besuch → Einführung (einfuehrung.py, Design-Optionen) → **Karte festlegen** → erst dann ist das
Schatzamt nutzbar. pruefen() läuft in der Middleware bankkarte.pin_sperre direkt nach einfuehrung.pruefen: Mitglieder ohne Bankkarte
(karte_von = None) werden bei jedem HTML-GET im Schatzamt hierher umgeleitet (Bankkarten-Pfade selbst sind frei).

Seite: schwarzes Vollbild, Titel, waagerechtes Karussell (scroll-snap). Die Karten stehen schräg (wie bei TR hochkant gekippt) und drehen sich beim
Wischen um ihre Längsachse (--d je Dia, per JS aus der Scrollposition), mit Spiegelung am Boden und wanderndem Glanz. Darunter Name, Unterzeile,
Beschreibung und ein weißer Kapsel-Knopf „Name ›“. Der Knopf öffnet ein Blatt von unten (Hintergrund wird abgedunkelt): Karteninhaber, Design,
Gültigkeit und Bank-PIN (2×) → „Fertig ✓“ → bankkarte.beantragen(..., stil) und „Mein Geld“ entsperrt, weiter zum ursprünglichen Ziel.
Mit ?aendern=1 (Knopf „Design ändern“ auf der Bankkarten-Seite) ändert dieselbe Seite nur das Design einer vorhandenen Karte (kein PIN).
Vormerken (auch mit vorhandener Karte): vormerken(con, konto_id) setzt nutzer_einstellung kartenwahl=offen → Umleitung wie oben, dann
Design-Modus ohne „Abbrechen“; Speichern löscht die Vormerkung. Farben folgen sa_hell (hell/dunkel/auto) aus Einführung bzw. Mein Profil.
Designs: bankkarte.STILE mit Preis (alle außer Reichsblau kosten einmalig, Unterzeile „50 Kr einmalig“; Blatt zeigt Preis + Guthaben und sperrt „Fertig“
bei fehlender Deckung). Gold nur für Adelsstände – andere sehen es gesperrt. Gebucht wird über bankkarte.design_bezahlen.
"""
import html
from datetime import datetime, timedelta
from urllib.parse import quote

from aiohttp import web

import amt
import anmeldung
import bankkarte as bk
import geld
import post
import schatzamt as sa

PFAD = bk.PFAD + "waehlen"
esc = html.escape


def url(weiter=None):
    return PFAD + "?weiter=" + quote(weiter or sa.PFAD, safe="/")


def _weiter(w):
    w = str(w or sa.PFAD)
    return w if w.startswith(sa.PFAD) and not w.startswith(bk.PFAD) and not w.startswith(sa.PFAD + "willkommen/") else sa.PFAD


def braucht_karte(con, k):
    return bool(k and k["mitglied"] and not bk.karte_von(con, k["id"]))


def vorgemerkt(con, kid):
    return post.einstellung(con, kid, "kartenwahl", "") == "offen"


def vormerken(con, kid):
    """Kartenwahl beim nächsten Schatzamt-Besuch erzwingen (auch wenn schon eine Karte da ist)."""
    post.einstellung_setzen(con, kid, "kartenwahl", "offen")
    con.commit()


def offen(con, k):
    """Muss die Kartenwahl noch durchlaufen werden?"""
    return bool(k and k["mitglied"] and (braucht_karte(con, k) or vorgemerkt(con, k["id"])))


def pruefen(request, con, k):
    """Middleware-Teil: ohne Bankkarte geht es im Schatzamt erst nach der Kartenwahl weiter."""
    if (not k or not k["mitglied"] or request.method != "GET" or request.path.startswith(bk.PFAD)
            or request.path.startswith(sa.PFAD + "willkommen/") or request.path.startswith(sa.PFAD + "statisch/")
            or "text/html" not in request.headers.get("Accept", "") or request.query.get("nur")):
        return
    if offen(con, k):
        raise web.HTTPFound(url(request.path_qs))


CSS = """<style>
html:root body{overflow:hidden}
html:root .seite,html:root .kopf,html:root .tableiste,html:root .ladebalken{visibility:hidden}
html:root main#inhalt{animation:none;transform:none}
.kw-voll{--bg:#000;--ink:#fff;--ink2:rgba(255,255,255,.5);--ink3:rgba(255,255,255,.38);--ink9:rgba(255,255,255,.9);--blatt:#141414;--feld:#222224;--feld2:#262628;--knopf:#ececec;--knopf-h:#fff;--knopf-ink:#000;--aus:#2a2a2c;--pfeil:rgba(255,255,255,.1);--pfeil-h:rgba(255,255,255,.2);--punkt:rgba(255,255,255,.25);--boden:rgba(255,255,255,.10);--spiegel:rgba(255,255,255,.13);--dunkel:rgba(0,0,0,.45);--rand:rgba(255,255,255,.55);--blatt-sch:0 -10px 60px rgba(0,0,0,.6);--fehl:#ff8a80;--fehl-bg:rgba(255,69,58,.16);--karte-sch:rgba(0,0,0,.6);position:fixed;inset:0;z-index:300;background:var(--bg);color:var(--ink);font-family:var(--schrift,system-ui,-apple-system,sans-serif);overflow:hidden;
 -webkit-font-smoothing:antialiased;animation:kw-rein .6s cubic-bezier(.2,.8,.2,1) both;--w:min(40vh,64vw,360px)}
@keyframes kw-rein{from{opacity:0}}
.kw{height:100%;display:flex;flex-direction:column;position:relative}
.kw-kopf{box-sizing:border-box;width:100%;max-width:760px;margin:0 auto;padding:max(14px,env(safe-area-inset-top)) 24px 0;transition:opacity .4s,filter .4s}
.kw-griff{display:block;width:36px;height:5px;border-radius:9px;background:var(--ink9);margin:0 auto 22px}
.kw-zeile{display:flex;align-items:center;justify-content:space-between;gap:12px}
html:root .kw h1{font:700 24px/1.15 var(--schrift,system-ui,sans-serif);letter-spacing:-.02em;color:var(--ink);margin:0;padding:0;border:0;text-transform:none}
.kw-zu{color:var(--ink2);font-size:14px;text-decoration:none;padding:6px 2px}
.kw-zu:hover{color:var(--ink)}
.kw-fehl{box-sizing:border-box;width:calc(100% - 48px);max-width:712px;margin:12px auto 0;padding:10px 14px;border-radius:14px;background:var(--fehl-bg);color:var(--fehl);font-size:14px}
.kw-bahn{position:relative;flex:1;display:flex;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;scrollbar-width:none;
 padding:0 calc(50% - var(--w)*.53);transition:opacity .45s,filter .45s;outline:0;cursor:grab;-webkit-overflow-scrolling:touch}
.kw-bahn::-webkit-scrollbar{display:none}
.kw-bahn.zieht{cursor:grabbing;scroll-snap-type:none}
.kw-dia{flex:0 0 calc(var(--w)*1.06);scroll-snap-align:center;display:flex;flex-direction:column;justify-content:center;padding-bottom:max(18px,env(safe-area-inset-bottom));
 --d:0;--a:1}
.kw-buehne{position:relative;height:calc(var(--w)*1.24);perspective:1400px;-webkit-box-reflect:below -2px linear-gradient(transparent 88%,var(--spiegel))}
.kw-buehne::after{content:"";position:absolute;left:18%;right:18%;bottom:-4px;height:18px;border-radius:50%;background:radial-gradient(closest-side,var(--boden),transparent);
 opacity:calc(.3 + var(--a)*.7)}
.kw-karte{position:absolute;left:50%;top:50%;width:var(--w);aspect-ratio:85.6/54;container-type:inline-size;margin:calc(var(--w)*-.315) 0 0 calc(var(--w)*-.5);
 transform:rotateZ(-68deg) rotateX(calc(12deg + var(--d)*-58deg)) rotateY(calc(var(--d)*-8deg)) scale(calc(.9 + var(--a)*.1));transform-style:preserve-3d;
 will-change:transform}
.kw-karte .bk-seite{box-shadow:0 2.5cqw 7cqw var(--karte-sch),inset 0 0 0 .25cqw rgba(255,255,255,.08)}
.kw-karte .bk-glanz{animation:none;opacity:.95;background-position:calc(55% + var(--d)*140%) 0}
.kw-karte .bk-name{opacity:.9}
.kw-dia.zu .kw-karte{filter:saturate(.2) brightness(.55)}
.kw-text{padding:28px 6px 0;min-height:118px;opacity:max(.35,calc(1 - (1 - var(--a))*.75))}
.kw-text b{display:block;font-size:24px;font-weight:700;letter-spacing:-.01em}
.kw-text small{display:block;font-size:13px;font-weight:600;color:var(--ink9);margin:3px 0 10px}
.kw-text p{margin:0;font-size:13.5px;line-height:1.45;color:var(--ink2);max-width:34ch}
.kw-knopf{align-self:flex-end;margin:20px 6px 0;display:inline-flex;align-items:center;gap:34px;padding:14px 18px 14px 20px;border:0;border-radius:16px;
 background:var(--knopf);color:var(--knopf-ink);font:700 15px/1 var(--schrift,system-ui,sans-serif);cursor:pointer;transition:transform .2s cubic-bezier(.2,.9,.25,1.2),background .2s;
 opacity:max(.4,var(--a))}
.kw-knopf:hover{background:var(--knopf-h)}
.kw-knopf:active{transform:scale(.96)}
.kw-knopf svg{width:16px;height:16px}
.kw-knopf:disabled{background:var(--aus);color:var(--ink2);cursor:not-allowed}
.kw-pfeil{position:absolute;top:calc(50% - 60px);width:44px;height:44px;border-radius:50%;border:0;background:var(--pfeil);color:var(--ink);cursor:pointer;
 display:grid;place-items:center;z-index:2;transition:background .2s,opacity .3s}
.kw-pfeil:hover{background:var(--pfeil-h)}
.kw-pfeil.l{left:8px}.kw-pfeil.r{right:8px}
.kw-pfeil:disabled{opacity:0;pointer-events:none}
@media (hover:none){.kw-pfeil{display:none}}
.kw-punkte{display:flex;gap:7px;justify-content:center;padding:0 0 max(16px,env(safe-area-inset-bottom));transition:opacity .4s}
.kw-punkte i{width:6px;height:6px;border-radius:9px;background:var(--punkt);transition:all .35s cubic-bezier(.2,.8,.2,1)}
.kw-punkte i.an{width:20px;background:var(--ink)}
/* Blatt von unten */
.kw-dunkel{position:absolute;inset:0;background:var(--dunkel);opacity:0;pointer-events:none;transition:opacity .4s;z-index:3}
.kw-blatt{position:absolute;left:10px;right:10px;bottom:10px;max-width:520px;margin:0 auto;z-index:4;background:var(--blatt);border-radius:34px;
 padding:12px 24px max(22px,env(safe-area-inset-bottom));box-shadow:var(--blatt-sch);transform:translateY(calc(100% + 30px));
 transition:transform .55s cubic-bezier(.2,.95,.25,1);max-height:calc(100% - 40px);overflow-y:auto;overscroll-behavior:contain}
.kw-blatt .kw-griff{margin-bottom:18px;background:var(--ink9);cursor:grab;touch-action:none}
.kw-voll.offen .kw-blatt{transform:none}
.kw-voll.offen .kw-dunkel{opacity:1;pointer-events:auto}
.kw-voll.offen .kw-kopf,.kw-voll.offen .kw-bahn,.kw-voll.offen .kw-punkte{opacity:.35;filter:blur(1px)}
html:root .kw-blatt h2{font:700 22px/1.2 var(--schrift,system-ui,sans-serif);color:var(--ink);margin:0 0 6px;border:0;padding:0;text-transform:none;letter-spacing:-.01em}
.kw-blatt>p{margin:0 0 14px;color:var(--ink2);font-size:14px;line-height:1.45}
.kw-daten{margin:0 0 6px}
.kw-daten div{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:11px 0}
.kw-daten dt{font-size:14px;font-weight:600;color:var(--ink)}
.kw-daten dd{margin:0;font-size:13px;color:var(--ink2);text-align:right}
.kw-pin{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0 4px}
.kw-pin label{display:block;font-size:12px;color:var(--ink2);margin:0 0 6px}
html:root .kw-pin input{width:100%;box-sizing:border-box;background:var(--feld);border:1px solid transparent;border-radius:14px;color:var(--ink);padding:13px 10px;
 font:600 22px/1 ui-monospace,Menlo,monospace;letter-spacing:.45em;text-align:center;outline:0;transition:border-color .2s,background .2s;box-shadow:none}
html:root .kw-pin input:focus{border-color:var(--rand);background:var(--feld2)}
.kw-pinfehl{min-height:20px;margin:8px 0 0;font-size:13px;color:var(--fehl)}
.kw-deckung{min-height:0;margin:2px 0 6px;font-size:13px;color:var(--ink2)}
.kw-deckung.fehlt{color:var(--fehl)}
.kw-knopf[type=submit]:disabled{background:var(--aus);color:var(--ink2);cursor:not-allowed}
.kw-hinweis{font-size:12px;color:var(--ink3);line-height:1.45;margin:4px 0 0}
.kw-fertig{display:flex;justify-content:flex-end;margin-top:16px}
.kw-fertig .kw-knopf{opacity:1;margin:0;gap:40px}
.kw-voll.raus .kw-blatt{transform:translateY(calc(100% + 30px))}
.kw-voll.raus .kw-dia.mitte .kw-karte{transition:transform .8s cubic-bezier(.5,0,.2,1);transform:rotateZ(0) rotateX(0) scale(1.08)}
.kw-voll.raus .kw-kopf,.kw-voll.raus .kw-punkte,.kw-voll.raus .kw-dia:not(.mitte){opacity:0;transition:opacity .4s}
.kw-voll.raus .kw-bahn{opacity:1;filter:none}
.kw-voll.raus .kw-text,.kw-voll.raus .kw-dia .kw-knopf{opacity:0;transition:opacity .3s}
.kw-voll.weg{opacity:0;transition:opacity .45s .55s}
@media (max-width:560px){.kw-voll{--w:min(40vh,74vw)}.kw-kopf{padding-left:20px;padding-right:20px}.kw-blatt{left:8px;right:8px;bottom:8px;padding-left:20px;padding-right:20px}}
@media (prefers-reduced-motion:reduce){.kw-voll,.kw-blatt,.kw-karte{animation:none!important;transition:none!important}}
.js-aus .kw-blatt{position:relative;transform:none;left:0;right:0;bottom:0;margin:16px auto}
/* Erscheinungsbild aus der Einführung / Mein Profil (sa_hell) */
.kw-voll.kw-hell{--bg:#fff;--ink:#000;--ink2:rgba(0,0,0,.5);--ink3:rgba(0,0,0,.42);--ink9:rgba(0,0,0,.85);--blatt:#fff;--feld:#f1f1f3;--feld2:#ebebee;--knopf:#000;--knopf-h:#222;--knopf-ink:#fff;--aus:#e6e6e9;--pfeil:rgba(0,0,0,.06);--pfeil-h:rgba(0,0,0,.12);--punkt:rgba(0,0,0,.18);--boden:rgba(0,0,0,.22);--spiegel:rgba(0,0,0,.08);--dunkel:rgba(0,0,0,.25);--rand:rgba(0,0,0,.5);--blatt-sch:0 -8px 50px rgba(0,0,0,.18);--fehl:#c62828;--fehl-bg:rgba(198,40,40,.08);--karte-sch:rgba(0,0,0,.28)}
@media (prefers-color-scheme:light){.kw-voll.kw-auto{--bg:#fff;--ink:#000;--ink2:rgba(0,0,0,.5);--ink3:rgba(0,0,0,.42);--ink9:rgba(0,0,0,.85);--blatt:#fff;--feld:#f1f1f3;--feld2:#ebebee;--knopf:#000;--knopf-h:#222;--knopf-ink:#fff;--aus:#e6e6e9;--pfeil:rgba(0,0,0,.06);--pfeil-h:rgba(0,0,0,.12);--punkt:rgba(0,0,0,.18);--boden:rgba(0,0,0,.22);--spiegel:rgba(0,0,0,.08);--dunkel:rgba(0,0,0,.25);--rand:rgba(0,0,0,.5);--blatt-sch:0 -8px 50px rgba(0,0,0,.18);--fehl:#c62828;--fehl-bg:rgba(198,40,40,.08);--karte-sch:rgba(0,0,0,.28)}}
</style>"""

JS = """<script>(function(){var f=document.getElementById('kw'),V=f.closest('.kw-voll');document.body.appendChild(V);V.classList.remove('js-aus');
var B=f.querySelector('.kw-bahn'),D=[].slice.call(B.querySelectorAll('.kw-dia')),P=[].slice.call(f.querySelectorAll('.kw-punkte i')),
L=f.querySelector('.kw-pfeil.l'),R=f.querySelector('.kw-pfeil.r'),S=f.querySelector('[name=stil]'),n=0,ruhig=matchMedia('(prefers-reduced-motion: reduce)').matches;
function lauf(){var m=B.scrollLeft+B.clientWidth/2,best=1e9;D.forEach(function(d,i){var x=(d.offsetLeft+d.offsetWidth/2-m)/d.offsetWidth;x=Math.max(-1.6,Math.min(1.6,x));
 d.style.setProperty('--d',x.toFixed(3));d.style.setProperty('--a',Math.max(0,1-Math.abs(x)).toFixed(3));if(Math.abs(x)<best){best=Math.abs(x);n=i}});
 D.forEach(function(d,i){d.classList.toggle('mitte',i===n)});P.forEach(function(p,i){p.classList.toggle('an',i===n)});if(L){L.disabled=n===0;R.disabled=n===D.length-1}}
var raf=0;B.addEventListener('scroll',function(){if(!raf)raf=requestAnimationFrame(function(){raf=0;lauf()})},{passive:true});addEventListener('resize',lauf);
function geh(i,sanft){i=Math.max(0,Math.min(D.length-1,i));var d=D[i];B.scrollTo({left:d.offsetLeft+d.offsetWidth/2-B.clientWidth/2,behavior:sanft===false||ruhig?'auto':'smooth'})}
if(L){L.onclick=function(){geh(n-1)};R.onclick=function(){geh(n+1)}}
B.addEventListener('keydown',function(e){if(e.key==='ArrowRight'){e.preventDefault();geh(n+1)}else if(e.key==='ArrowLeft'){e.preventDefault();geh(n-1)}});
/* Ziehen mit der Maus */
var zx=null,sl=0,bewegt=false;B.addEventListener('pointerdown',function(e){if(e.pointerType!=='mouse'||e.target.closest('button'))return;zx=e.clientX;sl=B.scrollLeft;bewegt=false;B.classList.add('zieht')});
addEventListener('pointermove',function(e){if(zx===null)return;var dx=e.clientX-zx;if(Math.abs(dx)>4)bewegt=true;B.scrollLeft=sl-dx});
addEventListener('pointerup',function(e){if(zx===null)return;var dx=e.clientX-zx;zx=null;B.classList.remove('zieht');var x=parseFloat(D[n].style.getPropertyValue('--d'))||0;
 geh(Math.abs(dx)>40&&Math.abs(x)<.25?n+(dx<0?1:-1):n)});
B.addEventListener('click',function(e){if(bewegt){e.preventDefault();e.stopPropagation();bewegt=false;return}var d=e.target.closest('.kw-dia');if(d&&!e.target.closest('button')){var i=D.indexOf(d);if(i!==n)geh(i)}},true);
/* Blatt */
var bl=f.querySelector('.kw-blatt'),pin=f.querySelector('[name=pin]'),fe=f.querySelector('.kw-pinfehl');
function auf(stil){var d=D.filter(function(x){return x.dataset.stil===stil})[0];if(!d)return;S.value=stil;
 f.querySelectorAll('[data-design]').forEach(function(x){x.textContent=d.dataset.name});
 var pr=+d.dataset.preis||0,sd=+V.dataset.saldo||0,dk=f.querySelector('.kw-deckung'),sb=f.querySelector('.kw-fertig .kw-knopf');
 f.querySelectorAll('[data-preisfeld]').forEach(function(x){x.textContent=d.dataset.preistext});
 dk.classList.toggle('fehlt',pr>sd);dk.textContent=pr>sd?'Dein Guthaben reicht für dieses Design nicht aus. Wähle Reichsblau – das ist kostenlos.':pr?'Der Betrag wird einmalig von deinem Privatkonto an die Reichskasse abgebucht.':'';sb.disabled=pr>sd;var k=f.querySelector('.kw-fertig .kw-name');if(k)k.textContent=d.dataset.knopf||'Fertig';
 V.classList.add('offen');bl.setAttribute('aria-hidden','false');setTimeout(function(){(pin||bl.querySelector('button')).focus({preventScroll:true})},ruhig?0:380)}
function zu(){V.classList.remove('offen');bl.setAttribute('aria-hidden','true');bl.style.transform='';var b=D[n].querySelector('.kw-knopf');if(b)b.focus({preventScroll:true})}
f.addEventListener('click',function(e){var b=e.target.closest('[data-waehle]');if(b&&!b.disabled){e.preventDefault();var i=D.indexOf(b.closest('.kw-dia'));if(i!==n){geh(i);setTimeout(function(){auf(b.dataset.waehle)},350)}else auf(b.dataset.waehle)}});
f.querySelector('.kw-dunkel').onclick=zu;addEventListener('keydown',function(e){if(e.key==='Escape'&&V.classList.contains('offen'))zu()});
var g=bl.querySelector('.kw-griff'),gy=null;g.addEventListener('pointerdown',function(e){gy=e.clientY;bl.style.transition='none';g.setPointerCapture(e.pointerId)});
g.addEventListener('pointermove',function(e){if(gy===null)return;bl.style.transform='translateY('+Math.max(0,e.clientY-gy)+'px)'});
g.addEventListener('pointerup',function(e){if(gy===null)return;var dy=e.clientY-gy;gy=null;bl.style.transition='';if(dy>70)zu();else bl.style.transform=''});
/* Absenden */
var fertig=false;f.addEventListener('submit',function(e){if(fertig)return;e.preventDefault();
 if(pin){var a=pin.value,b=f.querySelector('[name=pin2]').value;fe.textContent='';
  if(!/^\\d{4,6}$/.test(a)){fe.textContent='Der PIN muss aus 4 bis 6 Ziffern bestehen.';pin.focus();return}
  if(a!==b){fe.textContent='Die beiden Eingaben stimmen nicht überein.';f.querySelector('[name=pin2]').focus();return}
  if(/^(\\d)\\1+$/.test(a)||['1234','4321','12345','54321','123456','654321','0123','3210'].indexOf(a)>=0){fe.textContent='Dieser PIN ist zu einfach.';pin.focus();return}}
 fertig=true;V.classList.remove('offen');V.classList.add('raus','weg');setTimeout(function(){f.submit()},ruhig?0:1000)});
[].forEach.call(f.querySelectorAll('.kw-pin input'),function(x){x.addEventListener('input',function(){x.value=x.value.replace(/\\D/g,'').slice(0,6);fe.textContent=''})});
var start=D.map(function(d){return d.dataset.stil}).indexOf(V.dataset.start);lauf();if(start>0)geh(start,false);requestAnimationFrame(lauf);
if(V.dataset.offen)setTimeout(function(){auf(V.dataset.start)},300);B.focus({preventScroll:true})})();</script>"""

_PFEIL = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>')
_HAKEN = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')


def seite_html(request, k, karte=None):
    con = request.app["db"]
    adel = bk.ist_adel(k["rollen"])
    aendern = karte is not None
    name = geld.anzeigename(con, k["id"]) if aendern else k["name"]
    weiter = _weiter(request.query.get("weiter"))
    if aendern:
        muster = {"nummer": karte["nummer"], "art": karte["art"], "gueltig_bis": karte["gueltig_bis"]}
        jetzt_stil = bk.stil_von(karte)
    else:
        muster = {"nummer": bk.BIN + "•" * 12, "art": "gold" if adel else "standard",
                  "gueltig_bis": int((datetime.now() + timedelta(days=365 * bk.GUELTIG_JAHRE)).timestamp())}
        jetzt_stil = "gold" if adel else "reichsblau"
    start = request.query.get("stil") if request.query.get("stil") in bk.STIL else jetzt_stil
    dias = []
    for schl, titel, text, nur_adel, preis in bk.STILE:
        frei = not nur_adel or adel
        unter = bk.preis_text(schl) if frei else "Nur für Adelsstände"
        m = dict(muster, art="gold" if schl == "gold" else muster["art"])
        knopf = (f'<button class="kw-knopf" type="button" data-waehle="{schl}">{esc(titel)}{_PFEIL}</button>' if frei else
                 f'<button class="kw-knopf" type="button" disabled>{amt.ic("lock")} Nur Adelsstand</button>')
        if aendern and schl == jetzt_stil:
            unter = "Dein aktuelles Design"
            preis = 0
        dias.append(f'<div class="kw-dia{"" if frei else " zu"}" data-stil="{schl}" data-name="{esc(titel)}" data-preis="{preis}" data-preistext="{esc(bk.preis_text(schl) if preis else "Kostenlos")}" role="group" aria-roledescription="Karte" aria-label="{esc(titel)}">'
                    f'<div class="kw-buehne"><div class="kw-karte" aria-hidden="true">{bk.vorderseite(m, name, schl)}</div></div>'
                    f'<div class="kw-text"><b>{esc(titel)}</b><small>{esc(unter)}</small><p>{esc(text)}</p></div>{knopf}</div>')
    punkte = "".join("<i></i>" for _ in bk.STILE)
    ab = datetime.fromtimestamp(muster["gueltig_bis"]).strftime("%m/%Y")
    pk = geld.privatkonto(con, k["id"], anlegen=False)
    saldo = pk["saldo"] if pk else int(geld.einstellung(con, "startguthaben") or 0)   # neues Konto erhält das Startguthaben
    preis_zeilen = (f'<div><dt>Preis</dt><dd data-preisfeld>–</dd></div><div><dt>Guthaben</dt><dd>{esc(geld.mark(saldo))}</dd></div>')
    deckung = '<p class="kw-deckung" role="status"></p>'
    if aendern:
        blatt = (f'<h2>Design ändern</h2><p>Deine Karte bekommt ein neues Aussehen. Nummer, PIN und Gültigkeit bleiben gleich.</p>'
                 f'<dl class="kw-daten"><div><dt>Karte</dt><dd>•••• {esc(karte["nummer"][-4:])}</dd></div><div><dt>Neues Design</dt><dd data-design>–</dd></div>{preis_zeilen}</dl>{deckung}'
                 f'<div class="kw-fertig"><button class="kw-knopf" type="submit">Übernehmen{_HAKEN}</button></div>')
        kopf_zu = "" if vorgemerkt(con, k["id"]) else f'<a class="kw-zu" href="{bk.PFAD}">Abbrechen</a>'
    else:
        blatt = (f'<h2>Bank-PIN festlegen</h2><p>Mit deiner Karte bewegst du Geld im Reich. Der PIN öffnet „Mein Geld“ – Konto, Überweisen, Steuern, Gehalt und Gewerbe.</p>'
                 f'<dl class="kw-daten"><div><dt>Karteninhaber</dt><dd>{esc(name)}</dd></div><div><dt>Design</dt><dd data-design>–</dd></div>'
                 f'<div><dt>Gültig bis</dt><dd>{ab}</dd></div>{preis_zeilen}</dl>{deckung}'
                 '<div class="kw-pin"><div><label for="kw-p1">PIN (4–6 Ziffern)</label><input id="kw-p1" type="password" name="pin" inputmode="numeric" autocomplete="new-password" maxlength="6" required></div>'
                 '<div><label for="kw-p2">PIN wiederholen</label><input id="kw-p2" type="password" name="pin2" inputmode="numeric" autocomplete="new-password" maxlength="6" required></div></div>'
                 '<p class="kw-pinfehl" role="alert"></p><p class="kw-hinweis">Der PIN wird verschlüsselt gespeichert und kann nicht angezeigt werden. Das Schatzamt kann ihn nur zurücksetzen.</p>'
                 f'<div class="kw-fertig"><button class="kw-knopf" type="submit">Fertig{_HAKEN}</button></div>')
        kopf_zu = ""
    fehl = f'<div class="kw-fehl" role="alert">{esc(request.query["m"])}</div>' if request.query.get("m") and request.query.get("f") else ""
    offen = ' data-offen="1"' if fehl else ""
    import profil_sa
    hell = profil_sa.wert(con, k["id"], "sa_hell")
    farbe = {"dunkel": "kw-dunkel-modus", "auto": "kw-auto"}.get(hell, "kw-hell")
    return (CSS + f'''<div class="kw-voll js-aus {farbe}" role="dialog" aria-modal="true" aria-label="Karte wählen" data-saldo="{saldo}" data-start="{esc(start)}"{offen}>
<form class="kw" id="kw" method="post" action="{PFAD}">{amt.csrf_feld(request)}<input type="hidden" name="weiter" value="{esc(weiter)}">
<input type="hidden" name="stil" value="{esc(start)}">{'<input type="hidden" name="aendern" value="1">' if aendern else ""}
<header class="kw-kopf"><span class="kw-griff" aria-hidden="true"></span><div class="kw-zeile"><h1>{"Wähle dein Design" if aendern else "Wähle deine Karte"}</h1>{kopf_zu}</div></header>{fehl}
<button class="kw-pfeil l" type="button" aria-label="Vorherige Karte"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg></button>
<button class="kw-pfeil r" type="button" aria-label="Nächste Karte"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg></button>
<div class="kw-bahn" tabindex="0" aria-label="Kartendesigns, mit den Pfeiltasten blättern">{"".join(dias)}</div>
<div class="kw-punkte" aria-hidden="true">{punkte}</div>
<div class="kw-dunkel"></div>
<section class="kw-blatt" aria-hidden="true"><span class="kw-griff" aria-hidden="true"></span>{blatt}</section>
</form></div>''' + bk.CSS + JS)


@sa.seite("mitglied")
async def seite(request, k):
    con = request.app["db"]
    karte = bk.karte_von(con, k["id"])
    if karte and not request.query.get("aendern") and not vorgemerkt(con, k["id"]):
        raise web.HTTPFound(bk.PFAD)
    return sa.ant(request, k, "Karte wählen", "sa-bankkarte", seite_html(request, k, karte))


async def speichern(request):
    k = await anmeldung.konto(request)
    if not k:
        raise web.HTTPFound("/anmelden/")
    form = await sa.formular(request)
    con = request.app["db"]
    stil = str(form.get("stil", ""))
    weiter = _weiter(form.get("weiter"))
    karte = bk.karte_von(con, k["id"])
    if karte:   # nur Design ändern
        if not bk.stil_erlaubt(stil, k["rollen"]):
            sa.weiter(PFAD + "?aendern=1", "Dieses Kartendesign steht dir nicht zur Verfügung.", True)
        if stil != bk.stil_von(karte):
            try:
                bk.design_bezahlen(con, k, stil)
            except geld.Fehler as e:
                con.rollback()
                sa.weiter(f"{PFAD}?aendern=1&stil={quote(stil)}&weiter={quote(weiter, safe='/')}", f"Das Design kostet {bk.preis_text(stil)}: {e}", True)
        con.execute("UPDATE bk_karten SET stil=? WHERE id=?", (stil, karte["id"]))
        zwang = vorgemerkt(con, k["id"])
        post.einstellung_setzen(con, k["id"], "kartenwahl", "fertig")
        geld.protokoll(con, k, "Bankkarte: Design geändert", f'{k["name"]}: {stil}')
        con.commit()
        sa.weiter(weiter if zwang else bk.PFAD, f"Deine Karte hat jetzt das Design „{bk.STIL[stil][1]}“.")
    neu, fehler = bk.beantragen(con, k, str(form.get("pin", "")), str(form.get("pin2", "")), stil if stil in bk.STIL else "")
    if fehler:
        con.rollback()
        sa.weiter(f"{PFAD}?weiter={quote(weiter, safe='/')}&stil={quote(stil)}", fehler, True)
    bk.entsperren(con, request, k)
    post.einstellung_setzen(con, k["id"], "kartenwahl", "fertig")
    con.commit()
    sa.weiter(weiter, f"Deine Bankkarte „{bk.STIL[bk.stil_von(neu)][1]}“ ist ausgestellt. Willkommen im Schatzamt!")


def registrieren(app):
    amt.ICONS.setdefault("lock", '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>')
    app.router.add_get(PFAD, seite)
    app.router.add_post(PFAD, speichern)
