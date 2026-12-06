"""Webauftritte der Reichsorgane, jeder unter eigener Adresse (nginx → Dienst), im Rahmen der Reichsregierung (regierung.rahmen, portal["eigen"]):

  /reichstag/  /senat/  /reichsgerichtshof/  /stabschefs/
    ""                Startseite: Aufmacher, Leitung, auf einen Blick, Aufgaben, Aktuelles, Bilder
    aktuelles/(+id/)  Meldungen des Organs (Tabelle regierung_meldungen, ressort = Schlüssel; erscheinen NICHT bei der Reichsregierung)
    <mitglieder>/     Mitglieder live aus den Discord-Rollen (IC-Namen), <mitglieder>/<id>/ Person mit Lebenslauf (regierung_lebenslauf)
    <aufgaben>/       Aufgaben, Arbeitsweise, Rechtsgrundlage (Links in die Charta, deren Text steht nur dort)
    sitz/             Sitz (Stabschefs zusätzlich Flagge und Siegel)
    galerie/ suche/   Bilder aus der Regierungsgalerie (ressort = Schlüssel), Suche im Organ
    redaktion/        Kaiser, Kronkanzler, OOC-Admins und die Leitung des Organs (ORGANE[…]["redaktion"])

Seit 29.11.2026 ersetzen sie die Website-Seiten /informationen/der-reichstag/ usw. (dort nur noch Weiterleitungen, site.py).
Logos: werkzeuge/organ_logos.py. Neues Organ: Eintrag in ORGANE + Logo + nginx-Block.
"""
import os
import re
import time

from aiohttp import web

import anmeldung
import config
import regierung as R

esc, ic = R.esc, R.ic

ROLLE_PRAESIDIUM, ROLLE_LANDESHERR, ROLLE_ABGEORDNETER = "1522701497413144776", "1522701576295415969", "1528931629819494454"
ROLLE_HAND, ROLLE_KURFUERST = "1522693216053235903", "1522696237004881980"
ROLLE_OBERRICHTER, ROLLE_RICHTER = "1522699286406627348", "1522699549808787528"
ROLLE_OBERBEFEHL, ROLLE_HEER, ROLLE_MARINE, ROLLE_LUFT = "1522707672808292586", "1522721092127555666", "1522912530446684190", "1522913031456034938"
ROLLE_KRS = "1522913765035606086"
PRAESIDENT_ID = "204339783999160321"     # Vorsitz des Reichstags; das übrige Präsidium hat dieselbe Discord-Rolle

ARTEN = {"pressemitteilung": "Pressemitteilung", "artikel": "Artikel", "rede": "Rede"}

# Porträts aus dem Bildbestand der Website (Konto → Bild); beim Wechsel eines Amtsinhabers erscheint automatisch die Silhouette
# Stabschefs (Sayn, Dalberg, Stahmer, Bielicki): freigestellt (transparentes WebP, rembg birefnet-portrait) wie die Porträts der Reichsregierung, 06.12.2026;
# Sayn/Dalberg/Stahmer aus den Aufnahmen vom 29.11.2026 (Fassung mit Hintergrund: i33efb0a6e314df9e, i657ad359a8054625, i2169356ef1285138), Bielicki aus ic006686fc0a537eb; Stahmer seit 06.12.2026 neues Bild i372b492a8db596b2 (vorher i0f4a91028fec5b73); Karl v. Wittelsbach (Stabschef Luftwaffe, Rolle 1522913031456034938) freigestellt i851a0fef925665ab aus i84112a7b91aca791; Karl seit 06.12. abends neues Foto ibc92413433ba0fa9 (graue Uniform); Bielicki seit 06.12. dasselbe Bild wie im Reichskabinett (leitung_bilder/krs.png, 4:5 zugeschnitten) i4aed6e47ebd865b7
PORTRAETS = {"463089934765391872": "ib8cda28bc2d6a649", "371721827967434753": "ibc92413433ba0fa9", "204339783999160321": "if31e3be67eeb014f",
             "281152645505482753": "i3cbf9f00e59c1c8d", "713434599115456522": "i372b492a8db596b2", "334810677124399104": "i4aed6e47ebd865b7"}
# Porträts ohne Hintergrund (transparent): Karte ohne weißen Grund hinter dem Bild, die Person steht frei auf dem Seitenhintergrund
FREIGESTELLT = {"ibc92413433ba0fa9", "ib8cda28bc2d6a649", "i3cbf9f00e59c1c8d", "i372b492a8db596b2", "i4aed6e47ebd865b7"}
# Titel einer Person, die nicht schon aus dem Amt hervorgehen: Konto → [Zeilen]
# Anzeigenamen auf allen Organ-Seiten statt des IC-Namens aus der Bürgerakte (Nutzervorgabe 06.12.2026)
ANZEIGENAMEN = {"463089934765391872": "Alexander IX.", "371721827967434753": "Karl V.",
                "281152645505482753": "Jerome Ludwig Fürst von Dalberg zu Breisgau", "713434599115456522": "Julian Erwin Ritter von Stahmer"}
# Militärischer Rang klein über dem Namen, live aus den Discord-Rollen unter dem Trenner „Generalstab“ („OF-11 Großmarschall“ → „Großmarschall“,
# bei mehreren der höchste OF-Rang); nur auf Organ-Seiten mit "raenge": True (Stabschefs), nicht beim Oberbefehlshaber (Kaiser, Nutzervorgabe 06.12.2026)
RANG_GRUPPE = "Generalstab"
_RAENGE = {}
TITEL = {"463089934765391872": ["König der Westerwälder Union", "Amtierender Kaiser des Imperium Germanicum"],
         "371721827967434753": ["Erzherzogtum Kurpfalz", "Amtierende Hand des Kaisers"],
         "204339783999160321": ["König und Kurfürst von Hannover und Braunschweig-Lüneburg"]}
LINKS = {"463089934765391872": ("https://www.instagram.com/westwood.union?igsh=MTd2MHZ2YW8ybXh3cQ==", "Westerwälder Union"),
         "371721827967434753": ("https://www.instagram.com/kurfurstvonderpfalz?igsh=MWljYWx3eHd3amdhMA==", "Erzherzogtum Kurpfalz"),
         "204339783999160321": ("https://www.instagram.com/zelastprussian?igsh=MWE5M3VwdXFvN3hxOA==", "Königreich Hannover")}

# aemter: (Gruppe, Amt, Rolle, Anzahl Sitze oder None, Filter {"nur"|"ohne": Konto-ID} oder None). Eine Karte je Person und Gruppe.
ORGANE = {
    "reichstag": {
        "name": "Der Reichstag", "kurz": "Reichstag", "gen": "des Reichstags", "farbe": "",
        "lead": "Die legislative Versammlung aller Oberhäupter der Teilstaaten des Imperium Germanicum und ihrer Abgesandten.",
        "mitglieder": ("abgeordnete", "Abgeordnete", "Die Mitglieder des Reichstags"), "aufgaben_titel": "Aufgaben und Arbeitsweise",
        "mitglieder_lead": "Dem Reichstag gehören das Präsidium, die Landesherren der Teilstaaten und ihre Abgeordneten an. Sie sind an Aufträge und Weisungen nicht gebunden "
                           "und nur ihrem Gewissen und der Loyalität zum Souverän unterworfen.",
        "leitung_titel": "Das Präsidium", "start_gruppe": "Das Präsidium",
        "aemter": [("Das Präsidium", "Präsident des Reichstags", ROLLE_PRAESIDIUM, None, {"nur": PRAESIDENT_ID}),
                   ("Das Präsidium", "Mitglied des Präsidiums", ROLLE_PRAESIDIUM, None, {"ohne": PRAESIDENT_ID}),
                   ("Die Landesherren", "Landesherr", ROLLE_LANDESHERR, None, None),
                   ("Die Abgeordneten", "Abgeordneter", ROLLE_ABGEORDNETER, None, None)],
        "redaktion": [ROLLE_PRAESIDIUM], "arten": {**ARTEN, "beschluss": "Beschluss"},
        "band": [("Gewalt", "Legislative", "Berät und beschließt die Gesetze des Reiches"), ("Vorsitz", "Der Präsident", "Vom Souverän für eine Sitzungsperiode bestimmt"),
                 ("Sitzungsperiode", "Ein halbes Jahr", "Beginnt mit der Thronrede des Souveräns"), ("Sitz", "Reichstagsgebäude", "Groß-Berlin")],
        "text": ["Der Reichstag des Imperium Germanicum ist die legislative Versammlung aller Oberhäupter der Teilstaaten oder ihrer Abgesandten.",
                 "Der Reichstag stimmt über potenzielle Gesetze und Regelungen ab und sendet seine Beschlüsse weiter an den Senat, der dann ebenfalls erneut über den Antrag abstimmt.",
                 "Den Vorsitz im Reichstag führt der Präsident, welcher die Sitzungen einberuft, leitet und beendet, außerdem bestimmt er den Termin der nächsten Sitzung."],
        "aufgaben": ["Berät und beschließt die Reichsgesetze in erster Instanz.", "Wählt den Kanzler der Krone auf Vorschlag des Souveräns.",
                     "Kann dem Kanzler der Krone mit Dreiviertelmehrheit das Misstrauen aussprechen.",
                     "Kann die Charta mit Dreiviertelmehrheit ändern, ausgenommen die Grundrechte."],
        "abschnitte": [("gesetzgebung", "Der Weg eines Gesetzes", ["@weg"])],
        "charta": ["III"], "intern": ("Interne Sitzungen", "/informationen/der-reichstag/intern/",
                                     "Der Präsident, die Abgeordneten und die Landesherren melden sich mit ihrem Discord-Konto an. Im internen Bereich werden Sitzungen terminiert, "
                                     "Anträge eingebracht und der Tagesordnung einer Sitzung zugesprochen."),
        "sitz": ("Reichstagsgebäude", "i1230b12d712ff174", "reichstag",
                 ["Das Reichstagsgebäude in der Reichshauptstadt Groß-Berlin ist Sitz der Institution und beherbergt unter anderem auch die Büros des Vorsitzenden und seines Stabes."]),
    },
    "senat": {
        "name": "Der kaiserliche Senat", "kurz": "Senat", "gen": "des Senats",
        "lead": "Der exekutive Arm des Imperium Germanicum: die 9 Kurfürsten, die zusammen mit Seiner Majestät dem Kaiser das Reich führen.",
        "mitglieder": ("kurfuersten", "Kurfürsten", "Der gegenwärtige Senat"), "aufgaben_titel": "Aufgaben und Arbeitsweise",
        "mitglieder_lead": "Der Senat besteht aus den 9 Oberhäuptern der 9 Kurfürstentümer des Reiches. Den Vorsitz führt die Hand des Kaisers als Reichsombudsmann und primus inter pares.",
        "leitung_titel": "Der gegenwärtige Senat", "start_gruppe": "Die Kurfürsten",
        "aemter": [("Der Vorsitz", "Reichsombudsmann und Hand des Kaisers", ROLLE_HAND, None, None), ("Die Kurfürsten", "Kurfürst", ROLLE_KURFUERST, 9, None)],
        "redaktion": [ROLLE_HAND], "arten": {**ARTEN, "beschluss": "Beschluss"},
        "band": [("Gewalt", "Exekutive", "Führt mit dem Kaiser das Reich"), ("Mitglieder", "9 Kurfürsten", "Auf Vorschlag der Hand vom Souverän ernannt"),
                 ("Vorsitz", "Die Hand des Kaisers", "Als Reichsombudsmann primus inter pares"), ("Sitz", "Herrenhausgebäude", "Groß-Berlin")],
        "text": ["Der kaiserliche Senat ist der exekutive Arm des Imperium Germanicum, er setzt sich zusammen aus den 9 Kurfürsten des Reiches welche zusammen mit seiner Majestät dem Kaiser das Reich führen.",
                 "Der Senat berät ähnlich wie eine legislative Kammer über Gesetze ist aber auch für deren Ausführung verantwortlich, zusätzlich stimmt er nochmals über die im Reichstag entschiedenen Gesetze ab.",
                 "Alle vom Senat bewilligten Gesetze benötigen zu ihrer Gültigkeit die Unterschrift von seiner Majestät dem Kaiser."],
        "aufgaben": ["Wirkt bei der Gesetzgebung und Verwaltung des Imperiums mit.", "Wählt den Souverän aus den Reihen der Kurfürsten.",
                     "Hat ein Vetorecht auf die Entscheidungen des Reichstages.", "Stimmt Verträgen zu, welche die politischen Beziehungen des Imperiums regeln."],
        "abschnitte": [("gesetzgebung", "Der Weg eines Gesetzes", ["@weg"]),
                       ("kurpfalz", "Das Erzherzogtum Kurpfalz", ["Das Kurfürstentum der Pfalz besteht seit dem 15.10.2026 als Erzherzogtum Kurpfalz fort. Das Amt des Erzherzogs ist vakant, die "
                                                                "Regentschaft führt ein Regierungsrat aus den Herren Feldmarschällen und dem Herrn Großadmiral."])],
        "charta": ["IV"], "weitere": [("Die Hand des Kaisers", "/informationen/hand-des-kaisers/"), ("Der Souverän", "/der-souveraen/")],
        "sitz": ("Herrenhausgebäude", "ifaa30c71d018e2fa", "senat",
                 ["Der Senat versammelt sich für seine Sitzungen im Herrenhausgebäude in der Reichshauptstadt Groß-Berlin.", "Hier unterhalten auch alle Kurfürsten ein kleines Arbeitsbüro."]),
    },
    "reichsgerichtshof": {
        "name": "Der Reichsgerichtshof", "kurz": "Reichsgerichtshof", "gen": "des Reichsgerichtshofs",
        "lead": "Das oberste Organ der Justiz des Imperium Germanicum, allen anderen Reichsorganen gegenüber selbständig und nur dem Souverän verpflichtet.",
        "mitglieder": ("richter", "Die Richter", "Die Richter des Reichsgerichtshofs"), "aufgaben_titel": "Zuständigkeit und Verfahren",
        "mitglieder_lead": "Der Reichsgerichtshof besteht aus 5 Reichsrichtern, von denen einer als Oberster Reichsrichter den Vorsitz führt. Ihre Amtszeit dauert ein Jahr.",
        "leitung_titel": "Die Richter", "start_gruppe": "*",
        "aemter": [("Der Vorsitz", "Oberster Reichsrichter", ROLLE_OBERRICHTER, 1, None), ("Die Reichsrichter", "Reichsrichter", ROLLE_RICHTER, 4, {"ohne_rolle": ROLLE_OBERRICHTER})],
        "redaktion": [ROLLE_OBERRICHTER], "arten": {**ARTEN, "urteil": "Urteil", "beschluss": "Beschluss"},
        "band": [("Gewalt", "Judikative", "Oberstes Gericht des Reiches"), ("Besetzung", "5 Reichsrichter", "Vom Souverän ernannt"),
                 ("Amtszeit", "Ein Jahr", "Neuernennung unbegrenzt möglich"), ("Sitz", "Kammergerichtsgebäude", "Groß-Berlin")],
        "text": ["Der Reichsgerichtshof ist das oberste Organ der Justiz des Imperium Germanicum und entscheidet über Fragen der Auslegung der imperialen Charta und über Angelegenheiten der ordentlichen Gerichtsbarkeit.",
                 "Der Reichsgerichtshof besteht aus insgesamt 5 Reichsrichtern von denen einer als Oberster Reichsrichter den Vorsitz über die Institution hat.",
                 "Die Entscheidungen des Gerichtshofs können die aller anderen Gerichte innerhalb des Imperium Germanicum aufheben und sind generell von keiner anderen Institution anfechtbar, "
                 "lediglich das Gericht selbst kann seine Entscheidungen rückgängig machen."],
        "aufgaben": ["Entscheidet über die Auslegung der Charta bei Streitigkeiten der obersten Reichsorgane.",
                     "Prüft, ob Reichsrecht und Landesrecht mit der Charta vereinbar sind.",
                     "Entscheidet Streitigkeiten zwischen dem Imperium und den Teilstaaten sowie zwischen den Teilstaaten.",
                     "Entscheidet über Verfassungsbeschwerden, die von jedermann erhoben werden können.",
                     "Prüft die Begründung eines Vetos des Souveräns oder des Senats."],
        "abschnitte": [("bindung", "Bindungswirkung und Vollzug",
                        ["Die Entscheidungen binden die Staatsorgane des Imperiums und der Teilstaaten sowie alle Gerichte und Behörden.",
                         "Beschlüsse und Urteile sind bis zum Ablauf der vom Gericht gesetzten Frist auszuführen. Die Frist beträgt mindestens 48 Stunden."])],
        "charta": ["VII"], "weitere": [("Kaiserliche Großinquisition (Staatsanwaltschaft)", "/regierung/inquisition/"), ("Kaiserliche Polizeibehörde", "/regierung/polizei/")],
        "sitz": ("Kammergerichtsgebäude", "i6f65a8b46410acd8", "reichsgerichtshof",
                 ["Der Reichsgerichtshof hat seinen Sitz im Kammergerichtsgebäude in der Reichshauptstadt Groß-Berlin."]),
    },
    "stabschefs": {
        "raenge": True,
        "name": "Die gemeinsamen Stabschefs", "kurz": "Stabschefs", "gen": "der Stabschefs",
        "lead": "Das Gremium der führenden Generale und Admirale aus allen Gliederstaaten, von Seiner Majestät mit der Führung der kaiserlichen Streitkräfte betraut.",
        "mitglieder": ("oberkommando", "Das Oberkommando", "Das gegenwärtige Oberkommando"), "aufgaben_titel": "Aufgaben und Führung",
        "mitglieder_lead": "Der Souverän ist Oberbefehlshaber der Streitkräfte. In der Praxis nehmen die Stabschefs die Befehls- und Kommandogewalt wahr.",
        "leitung_titel": "Das Oberkommando", "start_gruppe": "*", "hierarchie": True,
        "aemter": [("Der Oberbefehlshaber", "Oberbefehlshaber der kaiserlichen Streitkräfte", ROLLE_OBERBEFEHL, 1, None),
                   ("Die Stabschefs", "Stabschef der kaiserlichen Armee", ROLLE_HEER, 1, None), ("Die Stabschefs", "Stabschef der kaiserlichen Marine", ROLLE_MARINE, 1, None),
                   ("Die Stabschefs", "Stabschef der kaiserlichen Luftwaffe", ROLLE_LUFT, 1, None),
                   ("Die Stabschefs", "Stabschef der kaiserlichen Nachrichtendienste", ROLLE_KRS, 1, None)],
        "redaktion": [ROLLE_OBERBEFEHL, ROLLE_HEER, ROLLE_MARINE, ROLLE_LUFT, ROLLE_KRS], "arten": {**ARTEN, "tagesbefehl": "Tagesbefehl"},
        "band": [("Oberbefehl", "Der Souverän", "Oberbefehlshaber der Streitkräfte"), ("Teilstreitkräfte", "Armee, Marine, Luftwaffe", "Jede unter ihrem Stabschef"),
                 ("Auswahl", "Kaiser und Senat", "Fähigste Stabsoffiziere im Generalsrang"), ("Sitz", "Bendlerblock", "Groß-Berlin")],
        "text": ["Die gemeinsamen Stabschefs sind ein administratives Führungsgremium welches direkt von seiner Majestät mit der gesamten Führung und Organisation aller militärischen Kräfte innerhalb des Reiches betraut ist.",
                 "Seine Majestät erwählt zusammen mit dem Senat die fähigsten Stabsoffiziere im Generalsrang unabhängig aus welchem Gliederstaat des Reiches sie kommen.",
                 "So wird gewährleistet, dass jeder Staat die Möglichkeit hat an der gesamten militärischen Führung des Reiches mitzuwirken."],
        "aufgaben": ["Führen und organisieren alle militärischen Kräfte des Reiches.", "Nehmen die Befehls- und Kommandogewalt im Auftrag des Souveräns wahr.",
                     "Führen Armee, Marine, Luftwaffe und Nachrichtendienste."],
        "abschnitte": [], "charta": [], "charta_einzeln": [("IV", "8"), ("V", "1")],
        "weitere": [("Kaiserliches Reichssicherheitsamt", "/regierung/krs/")],
        "sitz_titel": "Sitz und Symbole", "symbole": [("i2b32d4cb098dab2c", "Flagge der Streitkräfte seiner Majestät", False), ("stilstreitkraefte", "Siegel der Streitkräfte seiner Majestät", True)],
        "sitz": ("Bendlerblock", "i1761387adfe28b04", "",
                 ["Der Bendlerblock in der Reichshauptstadt Groß-Berlin ist Sitz des kaiserlichen Oberkommandos und operatives Verwaltungszentrum für alle militärischen Angelegenheiten des Imperium Germanicum."]),
    },
}
for _s, _o in ORGANE.items():
    _o.update(schl=_s, basis=f"/{_s}/")

CSS = """<style>
.or-einleitung{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:clamp(20px,4vw,48px);align-items:center;margin:0 0 40px}
.or-einleitung figure{margin:0}.or-einleitung img{display:block;width:100%;height:auto;border-radius:var(--r)}.or-einleitung figcaption{font-size:13px;color:var(--grau);margin-top:6px}
@media(max-width:760px){.or-einleitung{grid-template-columns:1fr}}
.rg-held .rg-held-bild img.or-emblem[src*=emblemreichstag]{height:auto;width:min(100%,300px);filter:none}
.rw-fuss img.or-fuss[src*=emblemreichstag]{height:96px}
.rg-held .rg-held-bild img.or-emblem[src*=emblemsenat]{height:auto;width:min(100%,380px)}
.rw-fuss img.or-fuss[src*=emblemsenat]{height:auto;width:min(100%,240px)}
.or-baum{--kl:#aeb6c2;margin:22px 0 30px}
.kb-karte.or-frei{background:transparent;border:0;overflow:visible}.kb-karte.or-frei:hover{box-shadow:none}
.kb-karte.or-frei .kb-bild{border-bottom:0}
.kb-rang{display:block;font-size:11.5px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--grau);margin:0 0 4px}
.kb-person .kb-rang{font-size:13px;margin:4px 0 -6px}
.kb-karte.or-frei .kb-text{background:#fff;border:1px solid var(--linie);border-radius:var(--r);transition:box-shadow .2s}
.kb-karte.or-frei:hover .kb-text{box-shadow:0 14px 30px -18px rgba(16,24,40,.45)}
.or-baum .or-spitze{display:flex;justify-content:center;gap:18px}.or-baum .or-spitze .kb-karte{width:min(100%,270px)}
.or-baum .or-stamm{width:2px;height:32px;margin:0 auto;background:var(--kl)}
.or-baum .or-reihe{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr))}
.or-baum .or-ast{position:relative;padding:32px 9px 0;display:flex}.or-baum .or-ast>.kb-karte{width:100%}
.or-baum .or-ast::before{content:"";position:absolute;top:0;left:0;right:0;height:2px;background:var(--kl)}
.or-baum .or-ast:first-child::before{left:calc(50% - 1px)}.or-baum .or-ast:last-child::before{right:calc(50% - 1px)}
.or-baum .or-ast::after{content:"";position:absolute;top:0;left:calc(50% - 1px);width:2px;height:32px;background:var(--kl)}
@media(max-width:760px){.or-baum .or-reihe{grid-template-columns:1fr;border-left:2px solid var(--kl);margin-left:4px;gap:16px;padding:16px 0 0}
 .or-baum .or-stamm{margin-left:4px;height:20px}.or-baum .or-spitze .kb-karte{width:100%}.or-baum .or-ast{padding:0 0 0 20px}
 .or-baum .or-ast::before,.or-baum .or-ast:first-child::before,.or-baum .or-ast:last-child::before{left:0;right:auto;top:50%;width:20px;height:2px}
 .or-baum .or-ast::after{display:none}}
.or-weg{list-style:none;counter-reset:w;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:14px}
.or-weg li{counter-increment:w;border:1px solid var(--linie);border-radius:var(--r);background:#fff;padding:16px 18px}
.or-weg b{display:block;font-size:16px;margin:0 0 4px}.or-weg b::before{content:counter(w) ". ";color:var(--grau);font-weight:500}.or-weg span{font-size:14px;color:#50555d}
.or-weg a{color:inherit}
.or-sitz{margin:0}.or-sitz img{display:block;width:100%;max-height:520px;object-fit:cover;border-radius:var(--r)}
.rg-held .rg-held-bild .or-emblem{height:clamp(170px,22vw,250px);width:auto;max-width:100%;padding:0;background:none;border-radius:0;box-shadow:none;filter:drop-shadow(0 10px 22px rgba(0,0,0,.35));object-fit:contain}
.rw-fuss img.or-fuss{filter:none;height:84px;opacity:1}
.rw-logo img.or-reichstag,.rw-logo img.or-senat{height:57px}.rw-logo img.or-reichsgerichtshof,.rw-logo img.or-stabschefs{height:76px}
.rw-logo img.or-gebaeude{height:104px;margin:8px 0}@media(max-width:860px){.rw-logo img.or-gebaeude{height:74px}}
@media(max-width:860px){.rw-logo img.or-reichstag,.rw-logo img.or-senat{height:43px}.rw-logo img.or-reichsgerichtshof,.rw-logo img.or-stabschefs{height:57px}}
@media(min-width:1000px){main .kb-raster{grid-template-columns:repeat(5,minmax(0,1fr))}}
@media(max-width:760px){.rw-nav a{padding:12px 10px 10px;font-size:14.5px}}
</style>"""


def organ(request):
    return ORGANE[request.match_info["organ"]]


def darf_schreiben(k, o):
    return R.darf_schreiben(k, o["schl"])


def arten(o):
    return o["arten"]


def portal(o, k):
    ms, mt, _ = o["mitglieder"]
    nav = [("Startseite", "", "o-start"), ("Aktuelles", "aktuelles/", "o-aktuelles"), (mt, ms + "/", "o-mitglieder"),
           (o["aufgaben_titel"], "aufgaben/", "o-aufgaben"), (o.get("sitz_titel", "Sitz"), "sitz/", "o-sitz"), ("Bildergalerie", "galerie/", "o-galerie")]
    if o.get("intern"):
        nav.append((o["intern"][0], o["intern"][1], "o-intern"))
    if darf_schreiben(k, o):
        nav.append(("Redaktion", "redaktion/", "o-redaktion"))
    logo = "gebaeude" + o["schl"]      # Gebäudelogo im Kopf (Nutzervorgabe 29.11.2026); Siegel/Emblem bleibt in Fußleiste und Aufmacher
    if not os.path.isfile(os.path.join(R.LOGO_ORDNER, logo + "-kopf.png")):
        logo = "organ" + o["schl"]
    return {"basis": o["basis"], "logo": logo, "logo_klasse": "or-gebaeude" if logo.startswith("gebaeude") else "or-" + o["schl"], "name": o["name"], "start": o["name"], "suche_url": o["basis"] + "suche/",
            "nav": [(t, u, [(s, t, u)]) for t, u, s in nav], "eigen": True, "wz": "reich" if o["schl"] in ("reichstag", "senat") else "", "icon": f'{R.PFAD}logo/icon{o["schl"]}.png?v={_icon_v(o)}', "fuss": _fuss(o)}


def _icon_v(o):
    try:
        return int(os.path.getmtime(os.path.join(R.LOGO_ORDNER, f'emblem{o["schl"]}.png')))
    except OSError:
        return 0


def _fuss(o):
    ms, mt, _ = o["mitglieder"]
    b = o["basis"]
    li = lambda xs: "".join(f'<li><a href="{esc(u)}">{esc(t)}</a></li>' for t, u in xs)
    andere = [(x["name"], x["basis"]) for x in ORGANE.values() if x is not o]
    return (f'<footer class="rw-fuss"><div class="rw-wrap rw-spalten"><div><img class="or-fuss" src="{R.PFAD}logo/emblem{o["schl"]}.png?v={_icon_v(o)}" alt="">'
            f'<p style="margin:0">{esc(o["lead"])}</p></div>'
            f'<div><h3>Die Organe des Reiches</h3><ul class="rw-min">{li([("Der Souverän", "/der-souveraen/"), ("Die Reichsregierung", R.PFAD)] + andere)}</ul></div>'
            f'<div><h3>Service</h3><ul>{li([("Aktuelles", b + "aktuelles/"), (mt, b + ms + "/"), ("Suche", b + "suche/"), ("Imperiale Charta", "/informationen/imperiale-charta/"), ("imperiumgermanicum.de", "/"), ("Kontakt", "/kontakt/")])}</ul></div></div>'
            f'<div class="rw-wrap rw-unten"><span>© Imperium Germanicum – {esc(o["name"])}</span><a href="/impressum/">Impressum</a><a href="/datenschutz/">Datenschutz</a></div></footer>')


def seite(request, k, o, titel, aktiv, inhalt, krumen=None, q=""):
    return R.rahmen(request, k, titel, aktiv, CSS + inhalt, portal=portal(o, k), krumen=krumen, q=q, cache="private, no-cache" if aktiv == "o-start" else "no-store")


# ---------------------------------------------------------------- Mitglieder

async def besetzung(request, o):
    """[(Gruppe, Amt, Sitze, [(Konto-ID, IC-Name)])] aus den Discord-Rollen."""
    try:
        alle = await request.app["discord"].mitglieder()
    except Exception:
        alle = []
    con = request.app["db"]
    if o.get("raenge"):
        try:
            ids = await request.app["discord"].rollen_der_gruppe(RANG_GRUPPE)
            namen = {r["id"]: r["name"] for r in await request.app["discord"]._rollen_roh()}
        except Exception:
            ids, namen = None, {}
        for m in alle if ids is not None else []:
            rs = [x for x in (re.match(r"OF-(\d+)\s+(.+)", namen.get(r, "")) for r in m["rollen"] if r in ids) if x]
            if rs and m["id"] != config.KAISER_ID:
                _RAENGE[m["id"]] = max(rs, key=lambda x: int(x.group(1))).group(2).strip()
            else:
                _RAENGE.pop(m["id"], None)
    out = []
    for gruppe, amt_, rolle, sitze, f in o["aemter"]:
        f = f or {}
        ms = [m for m in alle if rolle in m["rollen"] and m["id"] == f.get("nur", m["id"]) and m["id"] != f.get("ohne") and f.get("ohne_rolle") not in m["rollen"]]
        out.append((gruppe, amt_, sitze, sorted(((m["id"], ANZEIGENAMEN.get(m["id"]) or R.ic_name(con, m["id"], m["name"])) for m in ms), key=lambda x: x[1])))
    return out


def portraet(kid):
    iid = PORTRAETS.get(kid)
    if not iid:
        return R.SILHOUETTE
    return (f'<img src="/assets/img/{iid}-1280.webp" srcset="/assets/img/{iid}-640.webp 640w, /assets/img/{iid}-1280.webp 1280w" sizes="(min-width:760px) 300px, 100vw" '
            'alt="Porträtbild" loading="lazy" decoding="async">')


def rang(o, kid):
    return f'<span class="kb-rang">{esc(_RAENGE[kid])}</span>' if o.get("raenge") and kid in _RAENGE else ""


def karte(o, kid, name, amt_):
    url = f'{o["basis"]}{o["mitglieder"][0]}/{kid}/'
    frei = " or-frei" if PORTRAETS.get(kid) in FREIGESTELLT else ""
    return (f'<article class="kb-karte{frei}"><a class="kb-bild" href="{url}" aria-hidden="true" tabindex="-1">{portraet(kid)}</a><div class="kb-text">'
            f'{rang(o, kid)}<h3><a href="{url}">{esc(name)}</a></h3><span class="kb-amt">{esc(amt_)}</span>'
            + "".join(f'<span class="rg-datum">{esc(t)}</span>' for t in TITEL.get(kid, []))
            + f'<a class="kb-link" href="{url}#lebenslauf">{ic("arrow-right")}Lebenslauf</a></div></article>')


def leere_karte(amt_, n=1):
    text = "Zurzeit unbesetzt" if n == 1 else f"{n} Ämter zurzeit unbesetzt"
    return f'<article class="kb-karte"><span class="kb-bild">{R.SILHOUETTE}</span><div class="kb-text"><h3>{text}</h3><span class="kb-amt">{esc(amt_)}</span></div></article>'


def karten(o, bes, gruppe):
    out = ""
    for g, amt_, sitze, leute in bes:
        if g != gruppe:
            continue
        out += "".join(karte(o, i, n, amt_) for i, n in leute)
        frei = (sitze or 0) - len(leute)
        if frei > 0:
            out += leere_karte(amt_, frei)
    return f'<div class="kb-raster">{out}</div>' if out else '<p class="leer">Zurzeit unbesetzt.</p>'


def hierarchie(o, bes):
    """Befehlskette als Baum: erste Gruppe an der Spitze, alle übrigen Ämter darunter (Oberkommando)."""
    def liste(xs):
        return [x for _, a, sitze, leute in xs for x in [karte(o, i, n, a) for i, n in leute] + ([leere_karte(a, (sitze or 0) - len(leute))] if (sitze or 0) > len(leute) else [])]
    spitze = liste([b for b in bes if b[0] == bes[0][0]])
    reihe = liste([b for b in bes if b[0] != bes[0][0]])
    return (f'<div class="or-baum"><div class="or-spitze">{"".join(spitze)}</div><div class="or-stamm"></div>'
            f'<div class="or-reihe" style="--n:{len(reihe)}">' + "".join(f'<div class="or-ast">{x}</div>' for x in reihe) + "</div></div>")


async def mitglieder(request):
    k, o = await anmeldung.konto(request), organ(request)
    bes = await besetzung(request, o)
    teile = "".join(f'<section class="rg-abschnitt"><h2>{esc(g)}</h2>{karten(o, bes, g)}</section>' for g in dict.fromkeys(b[0] for b in bes))
    if o.get("hierarchie"):
        teile = hierarchie(o, bes)
    if o["schl"] == "reichstag":
        teile += ('<section class="rg-abschnitt rg-text"><h2>Die Reichsregierung im Reichstag</h2><p>Der Kanzler der Krone vertritt das Reich im Reichstag in seiner Funktion '
                  f'als Leiter der <a href="{R.PFAD}">Reichsregierung</a>.</p></section>')
    return seite(request, k, o, o["mitglieder"][1], "o-mitglieder", R.KAB_CSS + R.kopf(o["mitglieder"][2], esc(o["mitglieder_lead"])) + teile)


async def _person(request, o, kid):
    """(Name, [Ämter]) oder 404."""
    treffer = [(n, a) for _, a, _, leute in await besetzung(request, o) for i, n in leute if i == kid]
    if not treffer:
        raise web.HTTPNotFound(text="Kein Mitglied dieses Reichsorgans.")
    return treffer[0][0], [a for _, a in treffer]


async def person(request):
    k, o, kid = await anmeldung.konto(request), organ(request), request.match_info["id"]
    name, aemter = await _person(request, o, kid)
    ms, mt, _ = o["mitglieder"]
    lv = request.app["db"].execute("SELECT * FROM regierung_lebenslauf WHERE konto_id=?", (kid,)).fetchone()
    voll = bool(lv and lv["text"].strip())
    text = (R.absatz(lv["text"]) if voll else '<p class="leer">Der Lebenslauf wird noch ergänzt.</p>')
    stand = f'<p class="rg-datum">Stand: {R.datum(lv["aktualisiert"])}</p>' if voll else ""
    bearb = ""
    if R._darf_lebenslauf(k, kid):
        bearb = ('<p style="margin-top:18px">' + R.modal_knopf("lv-modal", "Lebenslauf bearbeiten") + "</p>" + R.modal(
            "lv-modal", "Lebenslauf bearbeiten", f'<form class="rg-form" method="post" action="{o["basis"]}{ms}/{kid}/lebenslauf">{R.csrf_feld(request)}'
            f'<label>Lebenslauf (Absätze mit Leerzeile trennen)<textarea name="text" style="min-height:300px" maxlength="12000">{esc(lv["text"] if lv else "")}</textarea></label>'
            f'<div class="rg-knoepfe"><button class="btn" type="submit">{ic("check")}Speichern</button><button class="btn zweit" type="button" data-modal-zu>Abbrechen</button></div></form>'))
    li = "".join(f"<li><span>{esc(a)}</span></li>" for a in aemter + TITEL.get(kid, []))
    extern = (f'<p><a class="btn zweit" href="{esc(LINKS[kid][0])}" rel="noopener" target="_blank">{ic("external-link")}{esc(LINKS[kid][1])} auf Instagram</a></p>' if kid in LINKS else "")
    inhalt = (R.KAB_CSS + f'<div class="kb-person"><div class="kb-bild">{portraet(kid)}</div><div>' + rang(o, kid) + R.kopf(name, " · ".join(esc(a) for a in aemter))
              + f'<h2>Ämter und Würden</h2><ul class="rg-liste">{li}</ul>{extern}<h2 id="lebenslauf">Lebenslauf</h2><div class="rg-text">{text}</div>{stand}{bearb}</div></div>')
    return seite(request, k, o, name, "o-mitglieder", inhalt, krumen=[(mt, f'{o["basis"]}{ms}/'), (name, None)])


async def lebenslauf(request):
    o, kid = organ(request), request.match_info["id"]
    k, form = await R.post_pruefen(request, lambda k: R._darf_lebenslauf(k, kid))
    await _person(request, o, kid)
    con = request.app["db"]
    con.execute("INSERT INTO regierung_lebenslauf (konto_id, text, aktualisiert, autor_name) VALUES (?,?,?,?) "
                "ON CONFLICT(konto_id) DO UPDATE SET text=excluded.text, aktualisiert=excluded.aktualisiert, autor_name=excluded.autor_name",
                (kid, (form.get("text") or "").strip()[:12000], int(time.time()), k["name"]))
    con.commit()
    R.weiter(f'{o["basis"]}{o["mitglieder"][0]}/{kid}/#lebenslauf', "Lebenslauf gespeichert.")


# ---------------------------------------------------------------- Startseite und Inhaltsseiten

def _mkarte(o, m):
    return (f'<a class="rg-karte" href="{o["basis"]}aktuelles/{m["id"]}/"><h3>{esc(m["titel"])}</h3><p>{esc(m["kurz"])}</p>'
            f'<span class="rg-datum">{R.datum(m["veroeffentlicht"])}</span></a>')


def _bild(iid, text):
    return (f'<figure><img src="/assets/img/{iid}-1280.webp" srcset="/assets/img/{iid}-640.webp 640w, /assets/img/{iid}-1280.webp 1280w" '
            f'sizes="(min-width:900px) 50vw, 100vw" alt="{esc(text)}" loading="lazy" decoding="async"><figcaption>{esc(text)}</figcaption></figure>')


async def start(request):
    k, o = await anmeldung.konto(request), organ(request)
    con, b = request.app["db"], o["basis"]
    ms, mt, _ = o["mitglieder"]
    dritter = (f'<a class="btn zweit" href="{o["intern"][1]}">{ic("log-in")}{esc(o["intern"][0])}</a>' if o.get("intern")
               else f'<a class="btn zweit" href="{b}aktuelles/">{ic("newspaper")}Aktuelles</a>')
    held = (f'<div class="rg-held"><div class="rg-held-text"><h2>{esc(o["name"])}</h2><p>{esc(o["lead"])}</p><div class="rg-knoepfe">'
            f'<a class="btn" href="{b}{ms}/">{ic("users")}{esc(mt)}</a><a class="btn zweit" href="{b}aufgaben/">{ic("landmark")}{esc(o["aufgaben_titel"])}</a>{dritter}</div></div>'
            f'<div class="rg-held-bild"><img class="or-emblem" src="{R.PFAD}logo/emblem{o["schl"]}.png?v={_icon_v(o)}" alt=""></div></div>')
    band = '<div class="kz-band">' + "".join(f"<div><small>{esc(a)}</small><b>{esc(t)}</b><span>{esc(z)}</span></div>" for a, t, z in o["band"]) + "</div>"
    einl = f'<div class="or-einleitung"><div class="rg-text">{R._absaetze(*map(esc, o["text"]))}</div>{_bild(o["sitz"][1], o["sitz"][0])}</div>'
    bes = await besetzung(request, o)
    baum = hierarchie(o, bes) if o.get("hierarchie") else ""
    if o["start_gruppe"] == "*":       # alle Ämter in einer Reihe
        bes = [("*",) + x[1:] for x in bes]
    leitung = (f'<section class="rg-abschnitt"><h2>{esc(o["leitung_titel"])} <a href="{b}{ms}/">Alle Mitglieder</a></h2>{baum or karten(o, bes, o["start_gruppe"])}</section>')
    auf = (f'<section class="rg-abschnitt"><h2>{esc(o["aufgaben_titel"])} <a href="{b}aufgaben/">Mehr erfahren</a></h2><ul class="rg-text">'
           + "".join(f"<li>{esc(a)}</li>" for a in o["aufgaben"]) + "</ul></section>")
    akt = R._meldungen_von(con, o["schl"])[:3]
    meld = (f'<section class="rg-abschnitt"><h2>Aktuelles <a href="{b}aktuelles/">Alle Meldungen</a></h2>'
            + (f'<div class="rg-karten">{"".join(_mkarte(o, m) for m in akt)}</div>' if akt else '<p class="leer">Noch keine Meldungen.</p>') + "</section>")
    intern_ = (f'<section class="rg-abschnitt"><h2>{esc(o["intern"][0])}</h2><div class="rg-text"><p>{esc(o["intern"][2])}</p></div>'
               f'<p><a class="btn" href="{o["intern"][1]}">{ic("log-in")}{esc(o["intern"][0])}</a></p></section>') if o.get("intern") else ""
    bilder = R.GALERIE(con, o["schl"]) if R.GALERIE else ""
    return seite(request, k, o, "Startseite", "o-start", R.KAB_CSS + R.KANZLEI_CSS + held + band + einl + leitung + auf + meld + intern_ + bilder)


WEG = [("Der Reichstag", "/reichstag/", "Berät den Antrag und beschließt ihn in erster Instanz."),
       ("Der Senat", "/senat/", "Erhält den Beschluss binnen 20 Tagen, stimmt erneut ab und kann ein Veto einlegen."),
       ("Der Souverän", "/der-souveraen/", "Setzt das Gesetz durch seine Unterschrift in Kraft und verkündet es im Reichsgesetzblatt."),
       ("Der Reichsgerichtshof", "/reichsgerichtshof/", "Urteilt endgültig, wenn weiter Unstimmigkeiten bestehen.")]


def _charta_paragraphen():
    """[(Abschnitt, Titel, [(§, Titel)])] aus _build/charta.txt der Website (nur Überschriften; der Text steht in der Charta)."""
    out = []
    try:
        with open(os.path.join(config.WEBSITE_DIR, "_build", "charta.txt"), encoding="utf-8") as fh:
            for z in fh:
                z = z.strip()
                if m := re.match(r"^([IVX]+)\.\s+(.+)$", z):
                    out.append((m[1], m[2], []))
                elif out and (m := re.match(r"^§\s*(\d+)(?:\s*·\s*(.+))?$", z)):
                    out[-1][2].append((m[1], m[2] or ""))
    except OSError:
        pass
    return out


def _rechtsgrundlage(o):
    einzeln = o.get("charta_einzeln", [])
    teile = ""
    for rom, titel, pars in _charta_paragraphen():
        ps = pars if rom in o["charta"] else [p for p in pars if (rom, p[0]) in einzeln]
        if ps:
            teile += f"<h3>{esc(rom)}. {esc(titel)}</h3><ul class=\"rg-liste\">" + "".join(
                f'<li><a href="/informationen/imperiale-charta/#abschnitt-{rom.lower()}-par-{n}">§ {n} {esc(t)}</a></li>' for n, t in ps) + "</ul>"
    return f'<section class="rg-abschnitt" id="rechtsgrundlage"><h2>Rechtsgrundlage in der Charta</h2>{teile}</section>' if teile else ""


async def aufgaben(request):
    k, o = await anmeldung.konto(request), organ(request)
    inhalt = (R.kopf(o["aufgaben_titel"], esc(o["lead"])) + f'<section class="rg-abschnitt rg-text">{R._absaetze(*map(esc, o["text"]))}</section>'
              + '<section class="rg-abschnitt"><h2>Aufgaben</h2><ul class="rg-text">' + "".join(f"<li>{esc(a)}</li>" for a in o["aufgaben"]) + "</ul></section>")
    for aid, titel, absaetze in o["abschnitte"]:
        html_ = ('<ol class="or-weg">' + "".join(f'<li><b><a href="{u}">{esc(t)}</a></b><span>{esc(x)}</span></li>' for t, u, x in WEG) + "</ol>"
                 if absaetze == ["@weg"] else f'<div class="rg-text">{R._absaetze(*map(esc, absaetze))}</div>')
        inhalt += f'<section class="rg-abschnitt" id="{aid}"><h2>{esc(titel)}</h2>{html_}</section>'
    inhalt += _rechtsgrundlage(o)
    if o.get("weitere"):
        inhalt += '<section class="rg-abschnitt"><h2>Weitere Stellen</h2><ul class="rg-liste">' + "".join(
            f'<li><a href="{esc(u)}">{esc(t)}</a></li>' for t, u in o["weitere"]) + "</ul></section>"
    return seite(request, k, o, o["aufgaben_titel"], "o-aufgaben", inhalt)


async def sitz(request):
    k, o = await anmeldung.konto(request), organ(request)
    name, iid, typ, text = o["sitz"]
    knopf = f'<p><a class="btn zweit" href="/karte/{"?typ=" + typ if typ else ""}">{ic("map-pin")}Zur Reichskarte</a></p>'
    inhalt = (R.kopf(name, f'Der Sitz {esc(o["gen"])} in der Reichshauptstadt Groß-Berlin.')
              + f'<div class="or-einleitung"><div class="rg-text">{R._absaetze(*map(esc, text))}{knopf}</div>{_bild(iid, name)}</div>')
    if o.get("symbole"):
        inhalt += ('<section class="rg-abschnitt" id="symbole"><h2>Flagge und Siegel</h2><div class="ka-bilder">'
                   + "".join(R._web_bild(i, t, kl) for i, t, kl in o["symbole"]) + "</div></section>")
    return seite(request, k, o, o.get("sitz_titel", "Sitz"), "o-sitz", R.KANZLER_AMT_CSS + inhalt)


async def galerie(request):
    import regierung_galerie as G
    k, o = await anmeldung.konto(request), organ(request)
    con = request.app["db"]
    zs = G.suchen(con, {"ressort": o["schl"]})
    pers = G._personen(con, [z["id"] for z in zs])
    knopf = f'<p><a class="btn" href="{G.PFAD}hochladen/">{ic("plus")}Bilder hochladen</a></p>' if darf_schreiben(k, o) else ""
    inhalt = (f'<div class="gl-raster">{"".join(G.kachel(z, pers[z["id"]]) for z in zs)}</div>' if zs else '<p class="leer">Noch keine Bilder.</p>')
    return seite(request, k, o, "Bildergalerie", "o-galerie", G.CSS + R.kopf("Bildergalerie", f'Bilder {esc(o["gen"])}.') + knopf + inhalt)


async def suche(request):
    k, o = await anmeldung.konto(request), organ(request)
    con, b = request.app["db"], o["basis"]
    q = (request.query.get("q") or "").strip()[:80]
    ql, t = q.lower(), []
    if len(q) >= 2:
        ms, mt, _ = o["mitglieder"]
        passt = lambda s: ql in s.lower()
        t += [(m["titel"], f'{b}aktuelles/{m["id"]}/') for m in R._meldungen_von(con, o["schl"]) if passt(m["titel"] + " " + m["kurz"] + " " + m["text"])]
        t += [(f"{n} – {a}", f"{b}{ms}/{i}/") for _, a, _, leute in await besetzung(request, o) for i, n in leute if passt(n + " " + a)]
        if passt(" ".join([o["aufgaben_titel"], o["lead"]] + o["text"] + o["aufgaben"] + [x for a in o["abschnitte"] for x in [a[1]] + a[2]])):
            t.append((o["aufgaben_titel"], b + "aufgaben/"))
        if passt(" ".join([o["sitz"][0]] + o["sitz"][3])):
            t.append((o["sitz"][0], b + "sitz/"))
        t += [(f"Charta, {rom}. {titel}: § {n} {pt}", f"/informationen/imperiale-charta/#abschnitt-{rom.lower()}-par-{n}")
              for rom, titel, pars in _charta_paragraphen() if rom in o["charta"] for n, pt in pars if passt(pt)]
    form = (f'<form class="rg-form" action="{b}suche/" style="grid-template-columns:1fr auto;align-items:end">'
            f'<label>Suchbegriff<input type="search" name="q" value="{esc(q)}" autofocus></label><button class="btn" type="submit">{ic("search")}Suchen</button></form>')
    erg = ""
    if q:
        erg = (f'<p>{len(t)} Treffer für „{esc(q)}“</p><ul class="rg-liste">' + "".join(f'<li><a href="{esc(u)}">{esc(x)}</a></li>' for x, u in t) + "</ul>"
               if t else f'<p class="leer">Keine Treffer für „{esc(q)}“.</p>')
    return seite(request, k, o, "Suche", "o-suche", R.kopf("Suche") + form + erg, q=q)


# ---------------------------------------------------------------- Meldungen und Redaktion

async def aktuelles(request):
    k, o = await anmeldung.konto(request), organ(request)
    ms, art = R._meldungen_von(request.app["db"], o["schl"]), request.query.get("art", "")
    if art in arten(o):
        ms = [m for m in ms if m["art"] == art]
    filt = (f'<div class="rg-schnell"><a href="{o["basis"]}aktuelles/" class="{"" if art else "aktiv"}">Alle</a>'
            + "".join(f'<a href="?art={a}" class="{"aktiv" if a == art else ""}">{esc(t)}</a>' for a, t in arten(o).items()) + "</div>")
    inhalt = f'<div class="rg-karten">{"".join(_mkarte(o, m) for m in ms)}</div>' if ms else '<p class="leer">Keine Meldungen.</p>'
    return seite(request, k, o, "Aktuelles", "o-aktuelles", R.kopf("Aktuelles", f'Meldungen {esc(o["gen"])}.') + filt + inhalt)


def _meldung(request, o):
    i = request.match_info.get("id")
    if not i:
        return None
    m = request.app["db"].execute("SELECT * FROM regierung_meldungen WHERE id=? AND ressort=?", (i, o["schl"])).fetchone()
    if not m:
        raise web.HTTPNotFound(text="Meldung nicht gefunden.")
    return m


async def meldung(request):
    k, o = await anmeldung.konto(request), organ(request)
    m = _meldung(request, o)
    if m["status"] != "veroeffentlicht" and not darf_schreiben(k, o):
        raise web.HTTPNotFound(text="Meldung nicht gefunden.")
    bearb = f'{o["basis"]}redaktion/{m["id"]}/' if darf_schreiben(k, o) else ""
    return seite(request, k, o, m["titel"], "o-aktuelles", R._meldung_html(m, k, bearb), krumen=[("Aktuelles", o["basis"] + "aktuelles/"), (m["titel"], None)])


async def _redakteur(request, o):
    k = await R.konto_oder_login(request)
    if not darf_schreiben(k, o):
        raise web.HTTPForbidden(text="Nur für die Leitung dieses Reichsorgans.")
    return k


async def redaktion(request):
    o = organ(request)
    k = await _redakteur(request, o)
    basis = o["basis"] + "redaktion/"
    return seite(request, k, o, "Redaktion", "o-redaktion", R.kopf("Redaktion", f'Meldungen {esc(o["gen"])}.')
                 + f'<p><a class="btn" href="{basis}neu/">{ic("file-plus")}Neue Meldung</a></p>'
                 + R._redaktion_liste(R._meldungen_von(request.app["db"], o["schl"], True), basis, arten(o)))


async def redaktion_meldung(request):
    o = organ(request)
    k = await _redakteur(request, o)
    m = _meldung(request, o)
    basis, titel = o["basis"] + "redaktion/", m["titel"] if m else "Neue Meldung"
    form = R._redaktion_form(request, m, f'{basis}{str(m["id"]) if m else "neu"}/', f'{basis}{m["id"] if m else ""}/loeschen', arten(o))
    return seite(request, k, o, titel, "o-redaktion", R.kopf(titel) + form, krumen=[("Redaktion", basis), (titel, None)])


async def redaktion_speichern(request):
    o = organ(request)
    k, form = await R.post_pruefen(request, lambda k: darf_schreiben(k, o))
    mid = R._speichern(request.app["db"], k, form, _meldung(request, o), o["schl"], arten(o))
    if mid is None:
        R.weiter(request.path, f="Titel fehlt.")
    R.weiter(f'{o["basis"]}redaktion/{mid}/', "Gespeichert.")


async def redaktion_loeschen(request):
    o = organ(request)
    await R.post_pruefen(request, lambda k: darf_schreiben(k, o))
    m, con = _meldung(request, o), request.app["db"]
    con.execute("DELETE FROM regierung_meldungen WHERE id=?", (m["id"],))
    con.commit()
    R.weiter(o["basis"] + "redaktion/", "Gelöscht.")


async def ohne_schraegstrich(request):
    R.umleiten(organ(request)["basis"])


def registrieren(app):
    """VOR regierung.registrieren aufrufen ist nicht nötig; die Adressen liegen außerhalb von /regierung/."""
    r = app.router
    for s, o in ORGANE.items():
        R.ORGANE[s] = {"name": o["name"], "basis": o["basis"], "rollen": o["redaktion"]}
        wahl = "{organ:" + s + "}"
        b, ms = f"/{wahl}/", o["mitglieder"][0]
        r.add_get(f"/{wahl}", ohne_schraegstrich)
        for pfad, fn in (("", start), ("aktuelles/", aktuelles), ("aktuelles/{id:\\d+}/", meldung), (ms + "/", mitglieder), (ms + "/{id:\\d+}/", person),
                         ("aufgaben/", aufgaben), ("sitz/", sitz), ("galerie/", galerie), ("suche/", suche), ("redaktion/", redaktion),
                         ("redaktion/neu/", redaktion_meldung), ("redaktion/{id:\\d+}/", redaktion_meldung)):
            r.add_get(b + pfad, fn)
        r.add_post(b + ms + "/{id:\\d+}/lebenslauf", lebenslauf)
        r.add_post(b + "redaktion/neu/", redaktion_speichern)
        r.add_post(b + "redaktion/{id:\\d+}/", redaktion_speichern)
        r.add_post(b + "redaktion/{id:\\d+}/loeschen", redaktion_loeschen)
