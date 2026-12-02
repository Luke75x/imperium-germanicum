"""Startinhalte des Imperium-Wikis (einmalig, wenn das Wiki noch leer ist): Bilder, Hauptseite, Staatsartikel, Teilstaaten, Reichsorgane,
Hilfe- und Projektseiten, Vorlagen und Kategorien. Alle Texte stützen sich auf die Imperiale Charta (Fassung 2.5), die Website und die Reichskarte;
Unbekanntes ist mit {{Lückenhaft}} markiert statt erfunden.

Erneut ausführen (nur leeres Wiki):  .venv/bin/python -c "import db, wiki, wiki_start; c = db.verbinden(); wiki.einrichten(c); wiki_start.anlegen(c)"
"""
import importlib.util
import io
import json
import logging
import os

import config
import wiki as W
import wiki_markup as M

log = logging.getLogger("wiki")
WEBROOT_IMG = os.path.join(config.WEBROOT, "assets", "img", "original")
WEBSITE_QUELLE = "Bildbestand der Website [/ imperiumgermanicum.de]"


# ---------------------------------------------------------------- Bilder

def _lesen(pfad):
    try:
        with open(pfad, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def _flagge():
    """Reichsflagge nach Charta Abschnitt II § 6: gold mit einem schwarzen, zweiköpfigen Adler (Seitenverhältnis 3:5)."""
    from PIL import Image
    adler_pfad = os.path.join(WEBROOT_IMG, "i05f85b1d8736e0f0.png")
    flagge = Image.new("RGBA", (1000, 600), (255, 204, 33, 255))
    with Image.open(adler_pfad) as adler:
        adler = adler.convert("RGBA")
        h = 470
        w = round(adler.width * h / adler.height)
        adler = adler.resize((w, h), Image.LANCZOS)
        flagge.alpha_composite(adler, ((1000 - w) // 2, (600 - h) // 2))
    out = io.BytesIO()
    flagge.convert("RGB").save(out, "PNG", optimize=True)
    return out.getvalue()


def _datei(con, name, daten, beschreibung, quelle, kategorien=()):
    if not daten or W.datei_info(con, name):
        return
    try:
        W.datei_speichern(con, name, daten, W.SYSTEM_ID, W.SYSTEM_NAME, "Startbestand")
    except Exception as e:
        log.warning("Wiki-Startbild %s: %s", name, e)
        return
    text = f"== Beschreibung ==\n{beschreibung}\n\n== Quelle ==\n{quelle}\n" + "".join(f"\n[[Kategorie:{k}]]" for k in kategorien) + "\n"
    W.speichern(con, "Datei", name, text, W.SYSTEM_ID, W.SYSTEM_NAME, "Startbestand des Imperium-Wikis")


def bilder(con, staaten):
    _datei(con, "Reichswappen.png", _lesen(os.path.join(WEBROOT_IMG, "ibeaf46b6d63d94cd.png")),
           "Das Wappen des [[Imperium Germanicum]] (Greifen, Navy).", WEBSITE_QUELLE, ["Wappen", "Staatssymbol"])
    try:
        _datei(con, "Reichsflagge.png", _flagge(),
               "Die Reichsflagge des [[Imperium Germanicum]]: gold mit einem schwarzen, zweiköpfigen Adler, wie es die [[Imperiale Charta]] "
               "in Abschnitt II § 6 festlegt. Darstellung im Seitenverhältnis 3:5.",
               "Für das Imperium-Wiki aus dem Doppeladler des Bildbestands der Website zusammengesetzt.", ["Flagge", "Staatssymbol"])
    except Exception as e:
        log.warning("Reichsflagge: %s", e)
    _datei(con, "Reichskarte.png", _lesen(os.path.join(config.HIER, "daten", "bilder", "karte.png")),
           "Die Reichskarte mit den Teilstaaten des [[Imperium Germanicum]] (Stand beim Anlegen des Wikis). Die aktuelle Karte steht unter [/karte/ Reichskarte].",
           "Erzeugt aus der [/karte/ Reichskarte] des Reiches; Geodaten © EuroGeographics (GISCO) und Natural Earth.", ["Karte"])
    _datei(con, "Alexander IX.jpg", _lesen(os.path.join(WEBROOT_IMG, "iceaef15058c1dbef.jpg")),
           "Seine kaiserliche und königliche Majestät [[Alexander IX.]]", WEBSITE_QUELLE, ["Porträt"])
    _datei(con, "Standarte des Kaisers.jpg", _lesen(os.path.join(WEBROOT_IMG, "if0978cec8f01efe8.jpg")),
           "Die Standarte Seiner Majestät des Kaisers.", WEBSITE_QUELLE, ["Standarte", "Staatssymbol"])
    _datei(con, "Standarte des Kronkanzlers.jpg", _lesen(os.path.join(WEBROOT_IMG, "i5a9f8040f8005417.jpg")),
           "Die Standarte des [[Kronkanzler]]s.", WEBSITE_QUELLE, ["Standarte"])
    _datei(con, "Reichstagsgebäude.jpg", _lesen(os.path.join(WEBROOT_IMG, "i1230b12d712ff174.jpg")),
           "Das Reichstagsgebäude in [[Reichshauptstadt Groß-Berlin|Groß-Berlin]], Sitz des [[Reichstag]]s.", WEBSITE_QUELLE, ["Gebäude"])
    _datei(con, "Herrenhausgebäude.jpg", _lesen(os.path.join(WEBROOT_IMG, "ifaa30c71d018e2fa.jpg")),
           "Das Herrenhausgebäude in [[Reichshauptstadt Groß-Berlin|Groß-Berlin]], Sitz des [[Kaiserlicher Senat|kaiserlichen Senats]].", WEBSITE_QUELLE, ["Gebäude"])
    for datei, was, wer in [("stilreichsgerichtshof", "Reichsgerichtshof", "[[Reichsgerichtshof]]s"), ("stilhand", "Hand des Kaisers", "Amtes der [[Hand des Kaisers]]"),
                            ("stilsenat", "Kaiserlicher Senat", "[[Kaiserlicher Senat|kaiserlichen Senats]]"), ("stilreichstag", "Reichstag", "[[Reichstag]]s"),
                            ("stilsouveraen", "Souverän", "[[Souverän]]s"), ("stilregierung", "Reichsregierung", "der [[Reichsregierung]]"),
                            ("stilteilstaaten", "Teilstaaten", "der [[Teilstaaten des Imperium Germanicum|Teilstaaten]]"),
                            ("stilstreitkraefte", "Streitkräfte", "der Streitkräfte")]:
        _datei(con, f"Emblem {was}.png", _lesen(os.path.join(WEBROOT_IMG, datei + ".png")), f"Stilisiertes Emblem {'des ' if not wer.startswith('der') else ''}{wer}.",
               WEBSITE_QUELLE, ["Emblem"])
    for t in staaten:
        pfad = os.path.join(config.HIER, "wappen_staaten", f"{t['id']}.png")
        _datei(con, f"Wappen {t['name']}.png", _lesen(pfad), f"Wappen des Teilstaats [[{t['name']}]].",
               "Wappen des Teilstaats aus dem Schatzamt des Reiches.", ["Wappen"])


# ---------------------------------------------------------------- Teilstaaten

ARTEN = [("Erzherzogtum", "das", "Erzherzogtum"), ("Großherzogtum", "das", "Großherzogtum"), ("Herzogtum", "das", "Herzogtum"),
         ("Fürstentum", "das", "Fürstentum"), ("Königreich", "das", "Königreich"), ("Landgrafschaft", "die", "Landgrafschaft"),
         ("Markgrafschaft", "die", "Markgrafschaft"), ("Freistaat", "der", "Freistaat"), ("Generalgouvernement", "das", "Generalgouvernement"),
         ("Freier Hansebund", "der", "Städtebund"), ("Heiliger Stuhl", "der", "Geistliches Territorium"), ("St. Longinus Orden", "der", "Ordensstaat"),
         ("Westerwälder Union", "die", "Königreich"), ("Reichsunmittelbare Territorien", "die", "Reichsunmittelbares Gebiet"),
         ("Reichshauptstadt", "die", "Reichshauptstadt")]

ZUSATZ = {
    "s19": ("Die '''Westerwälder Union''' ist ein Königreich und eines der Kurfürstentümer des Reiches. Seit dem 16. Januar 2024 ist [[Alexander IX.]] "
            "König der Westerwälder Union; am 14. Mai 2026 wählte ihn der [[Kaiserlicher Senat|Senat]] zum Kaiser. Hauptstadt ist Hachenburg, "
            "die Geburtsstadt des Kaisers.<ref name=\"souveraen\">[/der-souveraen/ Der Souverän] auf der Website des Reiches</ref>",
            {"oberhaupt": "[[Alexander IX.]]", "titel": "König der Westerwälder Union", "kurwuerde": "ja"}),
    "s13": ("Das '''Königreich Hannover''' ist ein Kurfürstentum des Reiches. König und Kurfürst von Hannover und Braunschweig-Lüneburg ist "
            "Ernst August VI., der zugleich als [[Reichstag#Präsidium|Präsident des Reichstags]] amtiert.<ref>[/reichstag/ Der Reichstag] auf der Website des Reiches</ref>",
            {"oberhaupt": "Ernst August VI.", "titel": "König und Kurfürst von Hannover und Braunschweig-Lüneburg", "kurwuerde": "ja"}),
    "s1": ("Aus dem Kurfürstentum der Pfalz ging am 15. Oktober 2026 das '''Erzherzogtum Kurpfalz''' hervor. Mit ihm verbunden ist "
           "Karl V., die amtierende [[Hand des Kaisers]].<ref>[/senat/ Der kaiserliche Senat] auf der Website des Reiches</ref>", {}),
    "s11": ("Der Souverän ist von Amts wegen zugleich König von Apulien. Das Königreich ist de jure ein selbständiger Staat, de facto aber durch "
            "Verwaltung und Militär an das Reich gebunden.<ref name=\"souveraen\">[/der-souveraen/ Der Souverän] auf der Website des Reiches</ref>",
            {"oberhaupt": "Der [[Souverän]] (in Personalunion)", "titel": "König von Apulien"}),
    "s2": ("Die '''Reichsunmittelbaren Territorien''' unterstehen keinem Landesherrn, sondern unmittelbar dem Reich. Ihre Verwaltung liegt beim "
           "[/regierung/kronstatthalterschaft/ Reichsamt für die Kronstatthalterschaft]. Der Souverän ist von Amts wegen Erzherzog von Österreich; "
           "Österreich gehört dem Reich voll an.<ref name=\"souveraen\">[/der-souveraen/ Der Souverän] auf der Website des Reiches</ref>", {"oberhaupt": "Der [[Souverän]]"}),
    "s5": ("Am 2. Dezember 2026 ging das Gebiet von Würzburg im '''Fürstentum Franken''' auf.", {}),
    "s17": ("Die '''Reichshauptstadt Groß-Berlin''' ist nach der [[Imperiale Charta|Imperialen Charta]] die Hauptstadt des Imperium Germanicum; die "
            "Repräsentation des Gesamtstaates in der Hauptstadt ist Aufgabe des [[Souverän]]s.<ref>{{Charta|II|5}}</ref> In Groß-Berlin haben der "
            "[[Reichstag]] (Reichstagsgebäude), der [[Kaiserlicher Senat|kaiserliche Senat]] (Herrenhausgebäude), der [[Reichsgerichtshof]] "
            "(Kammergerichtsgebäude) und das Kronkanzleramt ihren Sitz.\n\n[[Datei:Reichstagsgebäude.jpg|mini|Das Reichstagsgebäude]]", {}),
    "s9": ("Der '''Heilige Stuhl''' mit Sitz in Rom ist das geistliche Territorium im Reich.", {}),
    "s18": ("Der '''St. Longinus Orden''' verwaltet das Gebiet um Königsberg an der Ostsee, den östlichsten Teil des Reiches.", {}),
    "s7": ("Das '''Generalgouvernement Venedig''' wird nicht von einem Landesherrn regiert, sondern als Generalgouvernement verwaltet.", {}),
}


def _art(name):
    for vor, artikel, art in ARTEN:
        if name.startswith(vor):
            return artikel, art
    return "", "Teilstaat"


def teilstaat_text(t, wappen_da):
    artikel, art = _art(t["name"])
    zus, felder = ZUSATZ.get(t["id"], ("", {}))
    hs = (t.get("hauptstadt") or {}).get("name", "")
    if t["id"] == "s17":
        hs = "Groß-Berlin"
    reichsunmittelbar = not t.get("fraktion")
    info = {"name": t["name"], "art": art, "wappen": f"Wappen {t['name']}.png" if wappen_da else "", "hauptstadt": hs,
            "staatsform": art, "einwohner": "{{Teilstaat|" + t["id"] + "|einwohner}}",
            "reichstag": "Landesherr mit Delegation" if not reichsunmittelbar else ""}
    info.update(felder)
    zeilen = "\n".join(f"| {k} = {v}" for k, v in info.items() if v)
    subj = (artikel[:1].upper() + artikel[1:] + " " if artikel else "") + f"'''{t['name']}'''"
    ist = "sind" if t["name"].endswith("Territorien") else "ist"
    einleitung = (f"{subj} {ist} {'ein Gebiet' if reichsunmittelbar and t['id'] != 's17' else 'ein'} "
                  f"{'' if reichsunmittelbar and t['id'] != 's17' else '[[Teilstaaten des Imperium Germanicum|Teilstaat]] '}des [[Imperium Germanicum]]"
                  f"{' unter unmittelbarer Reichsverwaltung' if reichsunmittelbar and t['id'] not in ('s17',) else ''}. ")
    if hs and t["id"] != "s17":
        einleitung += f"Hauptstadt ist {hs}. "
    einleitung += ("Nach dem Gebietsstand der [[Reichskarte]] umfasst "
                   + ("es" if artikel == "das" else "sie" if artikel == "die" else "er" if artikel == "der" else "es")
                   + " {{Teilstaat|" + t["id"] + "|kreise}} Kreise mit zusammen {{Teilstaat|" + t["id"] + "|einwohner}} Einwohnern.")
    politik = ("Das Oberhaupt des Teilstaats gehört mit seiner Delegation dem [[Reichstag]] an.<ref>{{Charta|III|1}}</ref> "
               "Soweit die Charta nichts anderes bestimmt, ist die Ausübung der staatlichen Befugnisse Sache der Teilstaaten; Reichsrecht bricht jedoch Landesrecht.<ref>{{Charta|II|12}}, § 13</ref>"
               if not reichsunmittelbar else
               "Das Gebiet hat keinen eigenen Landesherrn im [[Reichstag]]; es wird vom Reich verwaltet.")
    return f"""{{{{Infobox Teilstaat
{zeilen}
}}}}
{einleitung}

{zus}

== Geschichte ==
{{{{Lückenhaft|Hier fehlen noch Angaben zur Geschichte des Teilstaats.}}}}

== Politik ==
{politik}

== Siehe auch ==
* [[Teilstaaten des Imperium Germanicum]]
* [/karte/ Reichskarte]

== Einzelnachweise ==
<references />

{{{{Teilstaaten}}}}
[[Kategorie:Teilstaat]]
"""


# ---------------------------------------------------------------- Reichsbehörden

def behoerden():
    pfad = os.path.join(config.WEBSITE_DIR, "_build", "reichsbehoerden.py")
    try:
        spec = importlib.util.spec_from_file_location("reichsbehoerden_daten", pfad)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.alle(), getattr(mod, "GRUPPEN", {})
    except Exception:
        return [], {}


def behoerden_tabelle():
    alle, gruppen = behoerden()
    if not alle:
        return ""
    zeilen = []
    for b in alle:
        zeilen.append(f"|-\n| [/regierung/{b['schl']}/ {b['name']}] || {gruppen.get(b.get('gruppe'), '')} || {b.get('leitung') or ''}")
    return '{| class="wikitable sortable"\n|+ Behörden der Reichsregierung\n! Behörde !! Bereich !! Leitung\n' + "\n".join(zeilen) + "\n|}"


# ---------------------------------------------------------------- Artikel

HAUPTSEITE = """__NOTOC__
{{Hauptseite Willkommen}}
{{Spalten
|{{Kasten|titel=Artikel des Tages|farbe=navy|inhalt={{Artikel des Tages}}}}
{{Kasten|titel=Das Reich auf einen Blick|inhalt=
* '''Staatsform:''' konstitutionelle Monarchie, Bundesstaat
* '''Staatsoberhaupt:''' Kaiser [[Alexander IX.]]
* '''Regierungschef:''' der [[Kronkanzler]]
* '''Hauptstadt:''' [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
* '''Teilstaaten:''' {{Reich|teilstaaten}} ([[Teilstaaten des Imperium Germanicum|Übersicht]])
* '''Einwohner:''' {{Reich|einwohner}}
* '''Währung:''' [[Krone (Währung)|Krone]]
}}
{{Kasten|titel=Kürzlich bearbeitet|inhalt={{Kürzlich bearbeitet}}}}
|{{Kasten|titel=Aus der Reichsregierung|farbe=navy|inhalt={{Aktuelle Meldungen}}}}
{{Kasten|titel=Neue Artikel|inhalt={{Neue Artikel|6}}}}
{{Kasten|titel=Mitmachen|inhalt=Das Imperium-Wiki lebt von seinen Autoren. Jedes Mitglied unseres Discord-Servers kann nach der Anmeldung Artikel anlegen und verbessern.
* [[Wiki:Mitmachen|Erste Schritte]] · [[Hilfe:Bearbeiten|Formatierungshilfe]] · [[Wiki:Richtlinien|Richtlinien]]
* [[Spezial:Gewünschte Seiten|Gewünschte Artikel]] – rote Links, die noch fehlen
* [[Spezial:Neue Seite|Neuen Artikel anlegen]]
}}
}}
{{Kasten|titel=Themen|inhalt={{Themen
|Imperium Germanicum=Reichswappen.png
|Teilstaaten des Imperium Germanicum=Reichskarte.png
|Souverän=Standarte des Kaisers.jpg
|Reichstag=Reichstagsgebäude.jpg
|Kaiserlicher Senat=Herrenhausgebäude.jpg
|Reichsregierung=Standarte des Kronkanzlers.jpg
|Reichsgerichtshof=Emblem Reichsgerichtshof.png
|Imperiale Charta=Reichsflagge.png
}}}}
"""

IMPERIUM = """{{Dieser Artikel|Dieser Artikel behandelt den Staat. Zur Verfassung siehe [[Imperiale Charta]].}}
{{Infobox Staat
| amtlicher_name = Imperium Germanicum
| flagge = Reichsflagge.png
| wappen = Reichswappen.png
| amtssprache = Deutsch
| hauptstadt = [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| staatsform = Konstitutionelle Monarchie
| regierungssystem = Bundesstaat aus [[Teilstaaten des Imperium Germanicum|Teilstaaten]]
| verfassung = [[Imperiale Charta]] (Fassung 2.5)
| staatsoberhaupt = [[Souverän]]:<br>Kaiser [[Alexander IX.]]
| regierungschef = [[Kronkanzler]]:<br>Alexander Falkenheim
| legislative = [[Reichstag]] und [[Kaiserlicher Senat]]
| judikative = [[Reichsgerichtshof]]
| flaeche = 1.205.000 km²<ref name="website">Angabe der [/ Website des Imperium Germanicum]</ref>
| einwohner = {{Reich|einwohner}}<ref name="karte">Summe der Kreise nach dem Gebietsstand der [/karte/ Reichskarte]</ref>
| waehrung = [[Krone (Währung)|Krone]] (Kr) = 100 Heller
| teilstaaten = {{Reich|teilstaaten}} [[Teilstaaten des Imperium Germanicum|Teilstaaten]]
| karte = Reichskarte.png
| karte_text = Das Reichsgebiet mit seinen Teilstaaten
}}
Das '''Imperium Germanicum''' (lateinisch für „Germanisches Reich“; kurz ''das Reich'' oder ''das Imperium'') ist eine konstitutionelle Monarchie in Mittel- und Südeuropa, die als Bundesstaat organisiert ist.<ref name="ii">{{Charta|II|1}}</ref> Es gliedert sich in {{Reich|teilstaaten}} [[Teilstaaten des Imperium Germanicum|Teilstaaten]] und Gebiete, die von der Nord- und Ostsee bis nach Süditalien reichen.

Staatsoberhaupt ist der [[Souverän]], der den Titel Kaiser trägt. Ihn wählt der [[Kaiserlicher Senat|kaiserliche Senat]] aus den Reihen der [[Kurfürst]]en für jeweils ein Jahr.<ref>{{Charta|V|1}}–2</ref> Seit dem 14. Mai 2026 ist dies Seine kaiserliche und königliche Majestät [[Alexander IX.]]<ref name="souveraen">[/der-souveraen/ Der Souverän] auf der Website des Reiches</ref> Die Gesetzgebung liegt beim [[Reichstag]] und beim Senat, die Regierungsgeschäfte führt die [[Reichsregierung]] unter dem [[Kronkanzler]], oberstes Gericht ist der [[Reichsgerichtshof]]. Reichshauptstadt ist [[Reichshauptstadt Groß-Berlin|Groß-Berlin]].<ref>{{Charta|II|5}}</ref>

== Name ==
''Imperium Germanicum'' ist lateinisch und bedeutet „Germanisches Reich“. Im amtlichen Sprachgebrauch heißt der Staat meist kurz ''das Reich'' oder ''das Imperium''; davon abgeleitet sind Bezeichnungen wie [[Reichstag]], Reichsgerichtshof, Reichsregierung und Reichsrecht. Seinen Herrscher redet man als „Eure kaiserliche und königliche Majestät“ an, im Brief abgekürzt SKKM.<ref>{{Charta|V|15}}</ref>

== Geographie ==
Das Reichsgebiet umfasst nach der [/karte/ Reichskarte] weite Teile Mitteleuropas: von Schleswig-Holstein und dem Hansebund an Nord- und Ostsee über die deutschen Länder, Böhmen und Mähren bis in die Alpen und nach Italien mit Venedig, Rom und Neapel. Im Osten gehört das Gebiet um Königsberg dazu. Das Hoheitsgebiet ist rund 1.205.000 km² groß.<ref name="website" />

=== Gliederung ===
{{Hauptartikel|Teilstaaten des Imperium Germanicum}}
Das Reich ist in Teilstaaten gegliedert, die von Landesherren regiert werden, dazu kommen Gebiete unter unmittelbarer Reichsverwaltung und die Reichshauptstadt. Die Ausübung der staatlichen Befugnisse ist grundsätzlich Sache der Teilstaaten; Reichsrecht bricht aber Landesrecht.<ref>{{Charta|II|12}} und § 13</ref> Das Reichsgebiet kann neu gegliedert werden; darüber entscheidet der Souverän auf Antrag von Reichstag und Senat.<ref>{{Charta|II|11}}</ref>

{{Teilstaatentabelle}}

== Geschichte ==
{{Lückenhaft|Die Geschichte des Reiches vor 2026 fehlt noch.}}
* '''16. Januar 2024:''' Alexander wird König der [[Westerwälder Union]].<ref name="souveraen" />
* '''14. Mai 2026:''' Der Senat wählt [[Alexander IX.]] für ein Jahr zum Kaiser und Oberbefehlshaber der Streitkräfte.<ref name="souveraen" />
* '''15. Oktober 2026:''' Das Kurfürstentum der Pfalz besteht als Erzherzogtum Kurpfalz fort.
* '''2. Dezember 2026:''' Würzburg geht im [[Fürstentum Franken]] auf.

== Politik ==
=== Staatsform und Verfassung ===
{{Hauptartikel|Imperiale Charta}}
Nach der [[Imperiale Charta|Imperialen Charta]] ist das Imperium Germanicum eine konstitutionelle Monarchie und als Bundesstaat organisiert.<ref name="ii" /> Alle Staatsgewalt geht vom Souverän aus; sie wird vom Reichstag in Abstimmungen und durch besondere Organe der Gesetzgebung, der vollziehenden Gewalt und der Rechtsprechung ausgeübt. Gesetzgebung, Verwaltung und Rechtsprechung sind an Recht und Gesetz gebunden.<ref>{{Charta|II|2}} und § 3</ref>

Die Charta beginnt mit den Grundrechten, darunter die Unantastbarkeit der Würde des Menschen, die Gleichberechtigung von Männern und Frauen sowie Glaubens-, Kunst- und Versammlungsfreiheit. Die Grundrechte können nur einstimmig von Reichstag, Senat und Souverän geändert werden.<ref>{{Charta|I|19}}</ref> Die übrigen Artikel ändert der Reichstag mit Dreiviertelmehrheit, wenn der Senat mit derselben Mehrheit und der Souverän zustimmen.<ref>{{Charta|III|9}}</ref> Die Todesstrafe ist abgeschafft.<ref>{{Charta|VII|16}}</ref>

=== Der Souverän ===
{{Hauptartikel|Souverän}}
[[Datei:Alexander IX.jpg|mini|hochkant|Kaiser [[Alexander IX.]]]]
Der Souverän ist Staatsoberhaupt und Oberbefehlshaber der Streitkräfte. Er vertritt das Reich völkerrechtlich, schließt Verträge mit auswärtigen Staaten und setzt Verträge und Gesetze durch seine Unterschrift in Kraft.<ref>{{Charta|V|8}}</ref> Er ernennt Reichsrichter, Reichsbeamte und Offiziere, übt das Begnadigungsrecht aus und kann befristete Dekrete erlassen, die der Senat binnen eines Monats bestätigen muss.<ref>{{Charta|V|10}}, § 11 und § 18</ref> Gegen Beschlüsse des Senats hat er ein Vetorecht, das er innerhalb von 48 Stunden einlegen und innerhalb von 72 Stunden mit Artikeln der Charta begründen muss.<ref>{{Charta|V|17}}</ref>

=== Gesetzgebung: Reichstag und Senat ===
{{Siehe auch|Reichstag|Kaiserlicher Senat}}
Im [[Reichstag]] sitzen die Oberhäupter der Teilstaaten mit ihren Delegationen; der Kronkanzler vertritt dort das Reich. Die Sitzungsperiode dauert ein halbes Jahr und beginnt mit der Thronrede des Souveräns.<ref>{{Charta|III|1}}–3</ref> Im [[Kaiserlicher Senat|kaiserlichen Senat]] wirken die neun Kurfürstentümer bei Gesetzgebung und Verwaltung mit; den Vorsitz führt der Reichsombudsmann als [[Hand des Kaisers]].<ref>{{Charta|IV|1}}–3</ref>

Reichsgesetze durchlaufen zuerst den Reichstag, danach den Senat und schließlich den Souverän. Bei weiteren Unstimmigkeiten entscheidet der Reichsgerichtshof endgültig. Der Souverän verkündet Gesetze, Dekrete und Erlasse im Reichsgesetzblatt.<ref>{{Charta|V|16}}</ref> So wie der Souverän gegen den Senat hat auch der Senat ein Vetorecht gegen Entscheidungen des Reichstags.<ref>{{Charta|V|17}}</ref>

=== Reichsregierung ===
{{Hauptartikel|Reichsregierung}}
Die Reichsregierung besteht aus dem [[Kronkanzler]] und den Leitern der Behörden. Den Kronkanzler wählt der Reichstag auf Vorschlag des Souveräns für ein halbes Jahr; die Behördenleiter ernennt der Souverän auf Vorschlag des Kronkanzlers.<ref>{{Charta|VI|1}}–3, § 7</ref> Der Kronkanzler bestimmt nach Rücksprache mit dem Souverän die Richtlinien der Politik.<ref>{{Charta|VI|4}}</ref>

=== Rechtsprechung ===
{{Hauptartikel|Reichsgerichtshof}}
Die rechtsprechende Gewalt üben der [[Reichsgerichtshof]] und die Gerichte der Teilstaaten aus. Der Reichsgerichtshof besteht aus fünf Reichsrichtern, ist allen anderen Reichsorganen gegenüber selbständig und nur dem Souverän verpflichtet; seine Entscheidungen kann nur er selbst aufheben.<ref>{{Charta|VII|1}}–3, § 6</ref>

=== Kriegsrecht ===
Wird das Reichsgebiet mit Waffengewalt angegriffen oder droht ein solcher Angriff, stellt der Monarch mit Zustimmung des Senats das Kriegsrecht fest. Damit gehen besondere Befehls- und Kommandogewalten über die Streitkräfte aller Teilstaaten auf den Souverän über. Der Senat stimmt spätestens alle vier Wochen darüber ab, ob der Zustand fortbesteht.<ref>{{Charta|VIII}}</ref>

== Verwaltung ==
Die Behörden des Reiches unterstehen der [[Reichsregierung]]. Sie leisten einander und den Behörden der Teilstaaten Rechts- und Amtshilfe.<ref>{{Charta|II|17}}</ref>

{{Behördentabelle}}

== Streitkräfte ==
Die Befehls- und Kommandogewalt über die Streitkräfte hat der Souverän; in der Praxis nehmen die Stabschefs von Heer, Marine und Luftwaffe diese Aufgabe wahr.<ref>{{Charta|IV|8}}</ref> Männer können vom vollendeten 18. Lebensjahr an zum Dienst in den Streitkräften, in der Zollverwaltung oder im Katastrophenschutz verpflichtet werden; wer den Dienst an der Waffe aus Gewissensgründen verweigert, kann einen Ersatzdienst leisten.<ref>{{Charta|I|13}}</ref> Angriffskriege sind verfassungswidrig.<ref>{{Charta|II|20}}</ref> Siehe auch: [/stabschefs/ Die Gemeinsamen Stabschefs].

== Wirtschaft und Finanzen ==
{{Hauptartikel|Krone (Währung)}}
Währung ist die [[Krone (Währung)|Krone]] (Kr), die in 100 Heller unterteilt ist. Das Währungs-, Geld- und Münzwesen ist ausschließlich Sache des Reiches.<ref>{{Charta|II|21}}</ref> Haushalt, Steuern und Konten verwaltet das [/schatzamt/ Kaiserliche Schatz- und Währungsamt]. Alle Staatsbürger zahlen eine Steuer als Mitgliedsbeitrag zur Finanzierung des Staates.<ref>{{Charta|I|10}}</ref> Alle kaiserlich-königlichen Kauffahrteischiffe bilden eine einheitliche Handelsflotte.<ref>{{Charta|II|10}}</ref>

== Staatsbürgerschaft ==
Staatsbürger kann grundsätzlich jeder werden, den die Zollverwaltung genehmigt hat und der einen Antrag auf Mitgliedschaft unterzeichnet. Jeder Staatsbürger kann das Reich jederzeit ohne Frist wieder verlassen.<ref>{{Charta|I|9}} und § 11</ref>

== Staatssymbole ==
<gallery>
Datei:Reichsflagge.png|Reichsflagge: gold mit schwarzem, zweiköpfigem Adler
Datei:Reichswappen.png|Reichswappen
Datei:Standarte des Kaisers.jpg|Standarte des Kaisers
</gallery>
Die Reichsflagge ist gold mit einem schwarzen, zweiköpfigen Adler.<ref>{{Charta|II|6}}</ref> Alle Hoheits- und Ehrenzeichen mit den Symbolen des Reiches oder eines Teilstaats sind Eigentum des Imperium Germanicum und werden den Staatsbürgern nur als Leihgabe überlassen.<ref>{{Charta|II|9}}</ref>

== Siehe auch ==
* [[Teilstaaten des Imperium Germanicum]]
* [[Imperiale Charta]]
* [[Souverän]]

== Weblinks ==
* [/ Website des Imperium Germanicum]
* [/regierung/ Die Reichsregierung]
* [/informationen/imperiale-charta/ Die Imperiale Charta]
* [/karte/ Die Reichskarte]

== Einzelnachweise ==
<references />

{{Reichsorgane}}
{{Teilstaaten}}
[[Kategorie:Imperium Germanicum| ]]
[[Kategorie:Staat]]
[[Kategorie:Lesenswert]]
"""

TEILSTAATEN = """{{Hauptartikel|Imperium Germanicum}}
Die '''Teilstaaten des Imperium Germanicum''' (auch ''Gliederstaaten'') sind die Länder, aus denen das [[Imperium Germanicum]] als Bundesstaat besteht. Nach der [/karte/ Reichskarte] gibt es derzeit {{Reich|teilstaaten}} Teilstaaten und Gebiete mit zusammen {{Reich|einwohner}} Einwohnern in {{Reich|kreise}} Kreisen.

== Stellung im Reich ==
Die Ausübung der staatlichen Befugnisse und die Erfüllung der staatlichen Aufgaben ist Sache der Teilstaaten, soweit die Charta nichts anderes bestimmt.<ref>{{Charta|II|12}}</ref> Reichsrecht bricht Landesrecht.<ref>{{Charta|II|13}}</ref> Die Oberhäupter der Teilstaaten bilden mit ihren Delegationen den [[Reichstag]].<ref>{{Charta|III|1}}</ref> Neun Teilstaaten sind Kurfürstentümer; ihre Oberhäupter, die [[Kurfürst]]en, bilden den [[Kaiserlicher Senat|kaiserlichen Senat]] und wählen aus ihrer Mitte den [[Souverän]].<ref>{{Charta|IV|2}}</ref>

Soweit sie für die Gesetzgebung zuständig sind, können Teilstaaten mit Zustimmung des Senats Verträge mit auswärtigen Staaten schließen; nötig ist stets die Unterschrift des Souveräns.<ref>{{Charta|II|16}}</ref> Erfüllt ein Teilstaat seine Reichspflichten nicht oder droht er militärisch gegen das Reich vorzugehen, kann der Souverän mit Zustimmung des Senats die Reichsexekution anordnen.<ref>{{Charta|II|18}}</ref>

== Liste ==
{{Teilstaatentabelle}}

== Neugliederung ==
Das Reichsgebiet kann neu gegliedert werden, damit die Teilstaaten nach Größe und Leistungsfähigkeit ihre Aufgaben wirksam erfüllen können. Darüber entscheidet der Souverän auf Antrag des Reichstags und des Senats.<ref>{{Charta|II|11}}</ref> Zuletzt ging am 2. Dezember 2026 Würzburg im [[Fürstentum Franken]] auf.

== Einzelnachweise ==
<references />

{{Teilstaaten}}
[[Kategorie:Teilstaat| ]]
[[Kategorie:Imperium Germanicum]]
"""

SOUVERAEN = """{{Infobox Organisation
| name = Der Souverän
| logo = Standarte des Kaisers.jpg
| logotext = Standarte des Kaisers
| art = Staatsoberhaupt
| leitung = Kaiser [[Alexander IX.]] (seit 14. Mai 2026)
| amtszeit = ein Jahr, Wiederwahl unbegrenzt
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt V
| sitz = [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
}}
Der '''Souverän''' ist das Staatsoberhaupt und der Oberbefehlshaber der Streitkräfte des [[Imperium Germanicum]]. Er trägt den Titel Kaiser und wird vom [[Kaiserlicher Senat|kaiserlichen Senat]] ohne Aussprache gewählt; wählbar ist jeder wahlberechtigte [[Kurfürst]].<ref name="v1">{{Charta|V|1}}</ref> Amtierender Souverän ist seit dem 14. Mai 2026 [[Alexander IX.]]

== Wahl und Amtszeit ==
Das Amt dauert ein Jahr; eine anschließende Wiederwahl ist unbegrenzt zulässig.<ref>{{Charta|V|2}}</ref> Der Senat tritt spätestens dreißig Tage nach Ablauf der Amtszeit zur Wahl zusammen, die der Reichsombudsmann einberuft. Gewählt ist, wer die Stimmen der Mehrheit der Senatsmitglieder erhält; nach zehn erfolglosen Wahlgängen entscheidet eine Stichwahl. Während einer Thronvakanz führt der Reichsombudsmann ([[Hand des Kaisers]]) das Reich.<ref>{{Charta|V|4}} und § 5</ref> Eine Krönung findet nur bei der ersten Wahl statt.<ref>{{Charta|V|3}}</ref>

== Aufgaben und Befugnisse ==
* vertritt das Reich völkerrechtlich, schließt Verträge und setzt Gesetze durch seine Unterschrift in Kraft<ref>{{Charta|V|8}}</ref>
* ernennt und entlässt Reichsrichter, Reichsbeamte und Offiziere<ref>{{Charta|V|10}}</ref>
* übt das Begnadigungsrecht aus<ref>{{Charta|V|11}}</ref>
* verkündet Gesetze, Dekrete und Erlasse im Reichsgesetzblatt<ref>{{Charta|V|16}}</ref>
* hat ein Vetorecht gegen Beschlüsse des Senats<ref>{{Charta|V|17}}</ref>
* kann befristete Dekrete ohne den Reichstag erlassen<ref>{{Charta|V|18}}</ref>
* bestimmt den Präsidenten des Reichstags<ref>{{Charta|III|5}}</ref>
* stellt mit Zustimmung des Senats das Kriegsrecht fest<ref>{{Charta|VIII|1}}</ref>

== Titel und Anrede ==
Mit dem Amtsantritt erhält der Souverän den Titel „Seine kaiserliche und königliche Majestät, von Gottes Gnaden Kaiser des Imperium Germanicum, König von Apulien und Erzherzog von Österreich“, ergänzt um seine eigenen Titel.<ref>{{Charta|V|14}}</ref> Die Anrede lautet „Eure kaiserliche und königliche Majestät“, kurz „Majestät“, im Brief SKKM oder SM.<ref>{{Charta|V|15}}</ref>

== Amtseid ==
{{Zitat|Ich schwöre, dass ich meine Kraft dem Wohle des Volkes und Imperiums widmen, seinen Nutzen mehren, Schaden von ihm wenden, die Charta und die Gesetze des Imperiums wahren und verteidigen, meine Pflichten gewissenhaft erfüllen und Gerechtigkeit gegen jedermann üben werde. So wahr mir Gott helfe.|Amtseid des Souveräns|Imperiale Charta, Abschnitt V § 6}}

== Anklage ==
Der Senat kann den Souverän wegen vorsätzlicher Verletzung der Charta vor dem [[Reichsgerichtshof]] anklagen; stellt das Gericht die Schuld fest, kann es ihn des Amtes für verlustig erklären.<ref>{{Charta|V|12}} und § 13</ref>

== Weblinks ==
* [/der-souveraen/ Der Souverän] auf der Website des Reiches

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Reichsorgan]]
[[Kategorie:Staatsamt]]
"""

ALEXANDER = """{{Infobox Person
| name = Alexander IX.
| bild = Alexander IX.jpg
| bildtext = Seine Majestät Alexander IX.
| titel = Kaiser des Imperium Germanicum, König der [[Westerwälder Union]], König von Apulien, Erzherzog von Österreich, Fürst von Sayn-Wittgenstein-Sayn
| amt = [[Souverän]] des [[Imperium Germanicum]]
| amtszeit = seit 14. Mai 2026
| geboren = 10. Mai 2004 in Hachenburg
| teilstaat = [[Westerwälder Union]]
| fraktion = Westerwälder Union
}}
'''Alexander IX.''' (* 10. Mai 2004 in Hachenburg) ist seit dem 14. Mai 2026 Kaiser und damit [[Souverän]] des [[Imperium Germanicum]]. Sein voller Titel lautet: ''Seine kaiserliche und königliche Majestät Alexander IX. von Gottes Gnaden, Kaiser des Imperium Germanicum, König der Westerwälder Union, König von Apulien, Erzherzog von Österreich und Fürst von Sayn-Wittgenstein-Sayn.''<ref name="s">[/der-souveraen/ Der Souverän] auf der Website des Reiches</ref>

== Leben ==
Alexander wurde in Hachenburg geboren, der Hauptstadt der [[Westerwälder Union]]. Seit dem 16. Januar 2024 ist er König der Westerwälder Union. Am 14. Mai 2026 wählte ihn der [[Kaiserlicher Senat|Senat]] für ein Jahr zum Kaiser und Oberbefehlshaber der Streitkräfte. Er ist selbst einer der neun [[Kurfürst]]en des Reiches und gehört der Fraktion der Westerwälder Union an.<ref name="s" />

== Persönlichkeit ==
Seine Majestät gilt als ruhig und besonnen, pflegt aber auch exzentrische Marotten: Kaltgetränke müssen stets mit Eis serviert werden, vorzugsweise mit Eiskugeln. Großen Wert legt er auf die strikte Einhaltung der protokollarischen Etikette. Er spricht Deutsch und etwas gebrochen Englisch und lernt derzeit Italienisch.<ref name="s" />

== Ex officio ==
Als Souverän ist Alexander IX. von Amts wegen auch König von Apulien und Erzherzog von Österreich. Aus der Verbindung von Kaiserthron, Königsthron und erzherzoglicher Würde ergibt sich der Titel „kaiserliche und königliche Majestät“.<ref name="s" />

== Einzelnachweise ==
<references />

[[Kategorie:Person]]
[[Kategorie:Souverän]]
"""

REICHSTAG = """{{Infobox Organisation
| name = Der Reichstag
| bild = Reichstagsgebäude.jpg
| bildtext = Das Reichstagsgebäude in Groß-Berlin
| art = Gesetzgebende Versammlung
| gewalt = Legislative
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt III
| sitz = Reichstagsgebäude, [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| leitung = Präsident des Reichstags: Ernst August VI.
| mitglieder = Oberhäupter der [[Teilstaaten des Imperium Germanicum|Teilstaaten]] und ihre Delegationen
| amtszeit = Sitzungsperiode von einem halben Jahr
| website = [/reichstag/ reichstag]
}}
Der '''Reichstag''' ist die gesetzgebende Versammlung des [[Imperium Germanicum]]. In ihm sitzen die Oberhäupter der [[Teilstaaten des Imperium Germanicum|Teilstaaten]] mit ihren Delegationen. Sie vertreten ihren Gliederstaat, sind an Aufträge und Weisungen nicht gebunden und nur ihrem Gewissen und der Loyalität zum Souverän unterworfen. Der [[Kronkanzler]] vertritt das Reich als Leiter der Reichsregierung.<ref>{{Charta|III|1}}</ref>

== Sitzungsperiode ==
Der Reichstag ist für ein halbes Jahr bevollmächtigt; die Sitzungsperiode endet mit dem Zusammentritt eines neuen Reichstags. Er tritt mit der Thronrede des [[Souverän]]s zum ersten Mal zusammen.<ref>{{Charta|III|2}} und § 3</ref> Der Präsident kann ihn früher einberufen und muss es tun, wenn ein Drittel der Mitglieder, der Souverän oder der Senat es verlangen.<ref>{{Charta|III|4}}</ref>

== Präsidium ==
Der Souverän bestimmt den Präsidenten des Reichstags, seinen Stellvertreter und die Schriftführer. Die Amtszeit des Präsidenten dauert eine Sitzungsperiode; eine Wiederernennung ist möglich.<ref>{{Charta|III|5}}</ref> Der Präsident übt das Hausrecht im Reichstagsgebäude aus.<ref>{{Charta|III|6}}</ref>

== Aufgaben ==
* berät und beschließt die Reichsgesetze in erster Instanz; die Beschlüsse gehen binnen 20 Tagen an den Senat<ref>{{Charta|III|10}}</ref>
* wählt den [[Kronkanzler]] auf Vorschlag des Souveräns<ref>{{Charta|VI|2}}</ref>
* kann dem Kronkanzler mit Dreiviertelmehrheit das Misstrauen aussprechen, indem er einen Nachfolger wählt<ref>{{Charta|VI|6}}</ref>
* kann die Charta mit Dreiviertelmehrheit ändern, ausgenommen die Grundrechte<ref>{{Charta|III|9}}</ref>

Gegen Entscheidungen des Reichstags ist die Beschwerde an den [[Reichsgerichtshof]] zulässig.<ref>{{Charta|III|7}}</ref> Der [[Kaiserlicher Senat|Senat]] hat ein Vetorecht gegen seine Entscheidungen.<ref>{{Charta|V|17}}</ref>

== Weblinks ==
* [/reichstag/ Der Reichstag] – Website mit Mitgliedern und Meldungen

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Reichsorgan]]
"""

SENAT = """{{Infobox Organisation
| name = Der kaiserliche Senat
| bild = Herrenhausgebäude.jpg
| bildtext = Das Herrenhausgebäude in Groß-Berlin
| art = Versammlung der Kurfürsten
| gewalt = Exekutive und Legislative
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt IV
| sitz = Herrenhausgebäude, [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| leitung = Reichsombudsmann als [[Hand des Kaisers]]
| mitglieder = 9 [[Kurfürst]]en
| website = [/senat/ senat]
}}
Der '''kaiserliche Senat''' ist die Versammlung der neun [[Kurfürst]]en des [[Imperium Germanicum]]. Durch ihn wirken die neun Kurfürstentümer bei der Gesetzgebung und Verwaltung des Reiches mit.<ref>{{Charta|IV|1}}</ref> Er berät ähnlich einer gesetzgebenden Kammer über Gesetze, ist aber auch für ihre Ausführung verantwortlich und stimmt erneut über die im [[Reichstag]] beschlossenen Gesetze ab.<ref name="w">[/senat/ Der kaiserliche Senat] auf der Website des Reiches</ref>

== Zusammensetzung ==
Der Senat besteht aus den neun Oberhäuptern der neun Kurfürstentümer, die mit ihrem Amtsantritt bestellt werden; sie können sich durch Mitglieder ihres Hofes vertreten lassen.<ref>{{Charta|IV|2}}</ref> Die Kurfürsten ernennt der Souverän auf Vorschlag der Hand des Kaisers.<ref>{{Charta|IV|5}}</ref>

== Vorsitz ==
Den Vorsitz führt der Reichsombudsmann, der als [[Hand des Kaisers]] und ''primus inter pares'' das Bindeglied zwischen Senat und Souverän ist. In Abwesenheit des Souveräns übernimmt er dessen Aufgaben.<ref>{{Charta|IV|3}}</ref>

== Aufgaben ==
* wählt den [[Souverän]] aus den Reihen der Kurfürsten<ref>{{Charta|V|1}}</ref>
* hat ein Vetorecht gegen Entscheidungen des Reichstags<ref>{{Charta|V|17}}</ref>
* stimmt Verträgen zu, welche die politischen Beziehungen des Reiches regeln<ref>{{Charta|V|9}}</ref>
* bestätigt Dekrete des Souveräns binnen eines Monats<ref>{{Charta|V|18}}</ref>
* stimmt der Feststellung des Kriegsrechts zu<ref>{{Charta|VIII|1}}</ref>

== Weblinks ==
* [/senat/ Der kaiserliche Senat] – Website mit den Kurfürsten

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Reichsorgan]]
"""

RGH = """{{Infobox Organisation
| name = Der Reichsgerichtshof
| logo = Emblem Reichsgerichtshof.png
| art = Oberstes Gericht
| gewalt = Judikative
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt VII
| sitz = Kammergerichtsgebäude, [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| leitung = Oberster Reichsrichter
| mitglieder = 5 Reichsrichter
| amtszeit = ein Jahr, Neuernennung unbegrenzt möglich
| website = [/reichsgerichtshof/ reichsgerichtshof]
}}
Der '''Reichsgerichtshof''' ist das oberste Gericht des [[Imperium Germanicum]]. Er ist allen anderen Reichsorganen gegenüber selbständig und nur dem [[Souverän]] verpflichtet.<ref>{{Charta|VII|2}}</ref> Er entscheidet über die Auslegung der [[Imperiale Charta|Imperialen Charta]] und über Angelegenheiten der ordentlichen Gerichtsbarkeit.

== Zusammensetzung ==
Der Gerichtshof besteht aus fünf Reichsrichtern, von denen einer als Oberster Reichsrichter den Vorsitz führt.<ref>{{Charta|VII|3}}</ref> Die Amtszeit dauert ein Jahr; die Richter führen ihre Geschäfte bis zur Ernennung eines Nachfolgers fort. Ernannt werden sie vom Souverän.<ref>{{Charta|VII|11}}</ref> Die Richter sind nur dem Gesetz und dem Souverän unterworfen.<ref>{{Charta|VII|7}}</ref>

== Zuständigkeit ==
* Auslegung der Charta bei Streitigkeiten der obersten Reichsorgane
* Vereinbarkeit von Reichs- und Landesrecht mit der Charta
* Streitigkeiten zwischen dem Reich und den Teilstaaten sowie zwischen Teilstaaten
* Verfassungsbeschwerden, die jedermann erheben kann
* Prüfung der Begründung eines Vetos des Souveräns oder des Senats<ref>{{Charta|VII|12}}; {{Charta|V|17}}</ref>

== Bindungswirkung ==
Die Entscheidungen binden alle Staatsorgane, Gerichte und Behörden des Reiches und der Teilstaaten und können nur vom Gerichtshof selbst aufgehoben werden. Beschlüsse und Urteile sind binnen der gesetzten Frist auszuführen, die mindestens 48 Stunden beträgt.<ref>{{Charta|VII|5}}, § 6 und § 13</ref>

== Weblinks ==
* [/reichsgerichtshof/ Der Reichsgerichtshof]

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Reichsorgan]]
[[Kategorie:Recht]]
"""

REGIERUNG = """{{Infobox Organisation
| name = Die Reichsregierung
| logo = Standarte des Kronkanzlers.jpg
| logotext = Standarte des Kronkanzlers
| art = Regierung des Reiches
| gewalt = Exekutive
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt VI
| sitz = Kronkanzleramt, [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| leitung = [[Kronkanzler]] Alexander Falkenheim
| mitglieder = Kronkanzler und die Leiter der Behörden
| website = [/regierung/ regierung]
}}
Die '''Reichsregierung''' ist die Regierung des [[Imperium Germanicum]]. Sie besteht aus dem [[Kronkanzler]] und den Leitern der Behörden.<ref>{{Charta|VI|1}}</ref>

== Bildung ==
Der Kronkanzler wird vom [[Reichstag]] auf Vorschlag des [[Souverän]]s gewählt und vom Souverän ernannt.<ref>{{Charta|VI|2}}</ref> Die Leiter der Behörden ernennt und entlässt der Souverän auf Vorschlag des Kronkanzlers; alle Beamten außer den Reichsrichtern leisten einen Amtseid auf den Souverän.<ref>{{Charta|VI|3}}</ref> Kronkanzler und Behördenchefs dürfen weder Landesherren noch Kurfürsten sein.<ref>{{Charta|VI|5}}</ref>

== Arbeitsweise ==
Der Kronkanzler bestimmt nach Rücksprache mit dem Souverän die Richtlinien der Politik. Innerhalb dieser Richtlinien leitet jeder Behördenchef seinen Geschäftsbereich selbständig; über Meinungsverschiedenheiten entscheidet die Reichsregierung.<ref>{{Charta|VI|4}}</ref> Ihre Beschlüsse sind binnen sieben Tagen von den Behörden des Reiches und der Teilstaaten umzusetzen.<ref>{{Charta|VI|8}}</ref>

== Behörden ==
{{Behördentabelle}}

== Weblinks ==
* [/regierung/ Die Reichsregierung]
* [/regierung/reichsregierung/ Das Reichskabinett]

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Reichsorgan]]
"""

KRONKANZLER = """{{Infobox Organisation
| name = Der Kronkanzler
| logo = Standarte des Kronkanzlers.jpg
| logotext = Standarte des Kronkanzlers
| art = Regierungschef
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt VI
| sitz = Kronkanzleramt, [[Reichshauptstadt Groß-Berlin|Groß-Berlin]]
| leitung = Alexander Falkenheim
| amtszeit = ein halbes Jahr
| website = [/regierung/kanzlei/ Kronkanzleramt]
}}
Der '''Kronkanzler''' (in der Charta ''Kanzler der Krone'') leitet die [[Reichsregierung]] des [[Imperium Germanicum]]. Sein Amtssitz ist das Kronkanzleramt in Groß-Berlin.

== Wahl und Amtszeit ==
Der [[Reichstag]] wählt den Kronkanzler auf Vorschlag des [[Souverän]]s mit der Mehrheit seiner Mitglieder; der Gewählte wird vom Souverän ernannt. Wird der Vorgeschlagene nicht gewählt, kann der Reichstag binnen fünf Tagen einen Gegenkandidaten vorschlagen; kommt keine Wahl zustande, bestimmt der Souverän einen Kandidaten.<ref>{{Charta|VI|2}}</ref> Die Amtszeit dauert ein halbes Jahr und endet in jedem Fall mit dem Zusammentritt eines neuen Reichstags.<ref>{{Charta|VI|7}}</ref>

== Befugnisse ==
Der Kronkanzler bestimmt nach Rücksprache mit dem Souverän die Richtlinien der Politik und schlägt dem Souverän die Leiter der Behörden vor.<ref>{{Charta|VI|3}} und § 4</ref> Im Reichstag vertritt er das Reich.<ref>{{Charta|III|1}}</ref> Er ernennt einen Behördenchef zu seinem Stellvertreter, dem Vizekronkanzler.<ref>{{Charta|VI|7}}</ref>

== Misstrauensvotum ==
Der Reichstag kann dem Kronkanzler das Misstrauen nur aussprechen, indem er mit Dreiviertelmehrheit einen Nachfolger wählt und den Souverän ersucht, den Kronkanzler zu entlassen. Zwischen Antrag und Wahl müssen 48 Stunden liegen.<ref>{{Charta|VI|6}}</ref>

== Im Wiki ==
Der Kronkanzler ist neben dem Kaiser einer der beiden [[Wiki:Administratoren|Administratoren]] dieses Wikis.

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Staatsamt]]
"""

HAND = """{{Infobox Organisation
| name = Die Hand des Kaisers
| logo = Emblem Hand des Kaisers.png
| art = Reichsombudsmann, Vorsitz im Senat
| rechtsgrundlage = [[Imperiale Charta]], Abschnitt IV
| leitung = Karl V.
| amtszeit = an die Amtszeit des Souveräns gebunden
}}
Die '''Hand des Kaisers''' ist der Titel des Reichsombudsmanns im [[Imperium Germanicum]]. Sie führt als ''primus inter pares'' den Vorsitz im [[Kaiserlicher Senat|kaiserlichen Senat]] und ist das Bindeglied zwischen Senat und [[Souverän]].<ref>{{Charta|IV|3}}</ref>

== Aufgaben ==
* beruft den Senat ein, auch auf Verlangen von zwei Kurfürstentümern oder des Souveräns<ref>{{Charta|IV|4}}</ref>
* schlägt dem Souverän die [[Kurfürst]]en vor<ref>{{Charta|IV|5}}</ref>
* bestimmt mit Rücksprache beim Souverän die Richtlinien des Senats und leitet die Senatsverwaltung<ref>{{Charta|IV|7}}</ref>
* übernimmt in Abwesenheit des Souveräns geschäftsführend dessen Aufgaben und führt während einer Thronvakanz das Reich<ref>{{Charta|IV|3}}; {{Charta|V|5}}</ref>
* beruft die Wahl des Souveräns ein<ref>{{Charta|V|4}}</ref>

== Ernennung ==
Der Souverän ernennt den Reichsombudsmann formell als seine Hand. Die Amtszeit ist an die des Souveräns gebunden, üblicherweise ein Jahr.<ref>{{Charta|IV|6}}</ref> Amtierende Hand des Kaisers ist Karl V.

== Weblinks ==
* [/informationen/hand-des-kaisers/ Die Hand des Kaisers] auf der Website des Reiches

== Einzelnachweise ==
<references />

{{Reichsorgane}}
[[Kategorie:Staatsamt]]
"""

KURFUERST = """Ein '''Kurfürst''' ist das Oberhaupt eines der neun Kurfürstentümer des [[Imperium Germanicum]]. Die Kurfürsten bilden den [[Kaiserlicher Senat|kaiserlichen Senat]] und wählen aus ihrer Mitte den [[Souverän]].<ref>{{Charta|IV|2}}; {{Charta|V|1}}</ref>

== Ernennung und Amtszeit ==
Die neun Kurfürsten ernennt der Souverän auf Vorschlag der [[Hand des Kaisers]]; mit einer Dreiviertelmehrheit des Senats können sie vom Souverän entlassen werden.<ref>{{Charta|IV|5}}</ref> Ihre Amtszeit ist an ihre Regierungszeit gebunden, üblicherweise ein Leben lang. Sie endet mit dem Tod oder durch Aberkennung der Kurwürde durch den Senat. Der Titel ist nicht vererbbar.<ref>{{Charta|IV|11}}</ref>

== Kurfürsten ==
{{Lückenhaft|Bitte die übrigen Kurfürstentümer ergänzen.}}
* [[Alexander IX.]] – König der [[Westerwälder Union]] (zugleich Souverän)
* Ernst August VI. – König und Kurfürst von Hannover ([[Königreich Hannover]])

== Einzelnachweise ==
<references />

[[Kategorie:Staatsamt]]
"""

CHARTA = """{{Infobox
| titel = Imperiale Charta
| bild = Reichswappen.png
| Art = Verfassung des [[Imperium Germanicum]]
| Fassung = Überarbeitete Fassung 2.5
| Abschnitte = I. Grundrechte · II. Das Reich und die Gliederstaaten · III. Der Reichstag · IV. Der kaiserliche Senat · V. Der Souverän · VI. Die Reichsregierung · VII. Die Rechtsprechung · VIII. Kriegsrecht
| Volltext = [/informationen/imperiale-charta/ Website des Reiches]
}}
Die '''Imperiale Charta''' ist die Verfassung des [[Imperium Germanicum]]. Sie regelt die Grundrechte, das Verhältnis von Reich und [[Teilstaaten des Imperium Germanicum|Teilstaaten]], die Reichsorgane und das Kriegsrecht. Der Volltext steht auf der [/informationen/imperiale-charta/ Website des Reiches].

== Präambel ==
{{Zitat|Im Bewußtsein seiner Verantwortung vor Gott, den Menschen und dem Souverän, von dem Willen beseelt, als gleichberechtigtes Glied in einem vereinten Imperium dem Frieden der Welt zu dienen, hat sich das Volk kraft seiner Gewalt diese Charta gegeben.|Präambel der Imperialen Charta}}

== Aufbau ==
{| class="wikitable"
! Abschnitt !! Titel !! Inhalt (Auswahl)
|-
| I || Die Grundrechte || Würde des Menschen, Gleichberechtigung, Glaubens-, Kunst- und Versammlungsfreiheit, Staatsbürgerschaft, Steuer als Mitgliedsbeitrag
|-
| II || Das Reich und die Gliederstaaten || Staatsform, Reichshauptstadt, Reichsflagge, Neugliederung, Zuständigkeiten, Reichsexekution
|-
| III || [[Reichstag|Der Reichstag]] || Zusammensetzung, Sitzungsperiode, Präsidium, Änderung der Charta
|-
| IV || [[Kaiserlicher Senat|Der kaiserliche Senat]] || Kurfürsten, Hand des Kaisers, Amtseid der Beamten
|-
| V || [[Souverän|Der Souverän]] || Wahl, Amtszeit, Befugnisse, Titel, Gesetzgebungsverfahren, Veto, Dekrete
|-
| VI || [[Reichsregierung|Die Reichsregierung]] || Kronkanzler, Behördenleiter, Misstrauensvotum
|-
| VII || [[Reichsgerichtshof|Die Rechtsprechung]] || Reichsgerichtshof, Richtereid, Rechte vor Gericht, Abschaffung der Todesstrafe
|-
| VIII || Kriegsrecht || Feststellung, Übergang der Befehlsgewalt, Sondervollmachten
|}

== Änderung ==
Die Grundrechte dürfen nur einstimmig vom Reichstag, vom Senat und vom Souverän geändert werden.<ref>{{Charta|I|19}}</ref> Alle anderen Artikel ändert der Reichstag mit Dreiviertelmehrheit der abgegebenen Stimmen; nötig sind außerdem eine Dreiviertelmehrheit im Senat und die Zustimmung des Souveräns.<ref>{{Charta|III|9}}</ref>

== Einzelnachweise ==
<references />

[[Kategorie:Recht]]
[[Kategorie:Imperium Germanicum]]
"""

KRONE = """{{Infobox Währung
| name = Krone
| land = [[Imperium Germanicum]]
| unterteilung = 1 Krone = 100 Heller
| kuerzel = Kr
| ausgabe = Kaiserliches Schatz- und Währungsamt
}}
Die '''Krone''' (Kürzel ''Kr'') ist die Währung des [[Imperium Germanicum]]. Eine Krone ist in 100 Heller unterteilt. Das Währungs-, Geld- und Münzwesen gehört zur ausschließlichen Gesetzgebung des Reiches.<ref>{{Charta|II|21}}</ref>

== Verwaltung ==
Konten, Haushalt und Steuern führt das [/schatzamt/ Kaiserliche Schatz- und Währungsamt]. Kontonummern sind nach dem Vorbild der IBAN aufgebaut und beginnen mit „IG“.

{{Lückenhaft|Geschichte und Münzen der Krone fehlen noch.}}

== Einzelnachweise ==
<references />

[[Kategorie:Wirtschaft]]
"""

REICHSKARTE = """Die '''Reichskarte''' zeigt das Gebiet des [[Imperium Germanicum]] mit seinen [[Teilstaaten des Imperium Germanicum|Teilstaaten]], Hauptstädten und Behördengebäuden. Sie ist auf der Website des Reiches unter [/karte/ Reichskarte] abrufbar und wird von der Reichsverwaltung gepflegt.

[[Datei:Reichskarte.png|mini|zentriert|500px|Die Reichskarte (Stand beim Anlegen dieses Artikels)]]

Grundlage sind die europäischen Verwaltungsgebiete (Kreise); jedes Gebiet ist einem Teilstaat zugeordnet. Die Zahlen in den Artikeln dieses Wikis (Einwohner, Kreise) werden live aus der Karte berechnet.

[[Kategorie:Imperium Germanicum]]
"""

PORTAL = """__NOTOC__
{{Kasten|titel=Portal: Imperium Germanicum|farbe=navy|inhalt=Willkommen im Themenportal zum [[Imperium Germanicum]]. Hier findest du die wichtigsten Artikel über Staat, Verfassung und Teilstaaten des Reiches.}}
{{Spalten
|{{Kasten|titel=Staat und Verfassung|inhalt=
* [[Imperium Germanicum]]
* [[Imperiale Charta]]
* [[Souverän]] · [[Alexander IX.]]
* [[Reichstag]] · [[Kaiserlicher Senat]]
* [[Reichsregierung]] · [[Kronkanzler]]
* [[Reichsgerichtshof]]
* [[Hand des Kaisers]] · [[Kurfürst]]
}}
|{{Kasten|titel=Land und Leute|inhalt=
* [[Teilstaaten des Imperium Germanicum]]
* [[Reichshauptstadt Groß-Berlin]]
* [[Reichskarte]]
* [[Krone (Währung)]]
}}
}}
{{Kasten|titel=Kategorien|inhalt=[[:Kategorie:Imperium Germanicum]] · [[:Kategorie:Teilstaat]] · [[:Kategorie:Reichsorgan]] · [[:Kategorie:Staatsamt]] · [[:Kategorie:Person]] · [[:Kategorie:Recht]]}}
[[Kategorie:Imperium Germanicum]]
"""

HILFE_UEBERSICHT = """Willkommen in der Hilfe des Imperium-Wikis. Hier erfährst du, wie du Artikel liest, findest und selbst schreibst.

== Lesen und Finden ==
* Die '''Suche''' oben findet Artikel nach Titel; mit Eingabe öffnet sich der Artikel direkt, „Volltextsuche“ durchsucht alle Texte.
* Fährst du mit der Maus über einen Link, erscheint eine '''Vorschau''' des Artikels.
* '''Rote Links''' führen zu Artikeln, die es noch nicht gibt – du kannst sie anlegen.
* Unter '''Darstellung''' stellst du Textgröße, Breite und den Dunkelmodus ein.

== Mitschreiben ==
* [[Hilfe:Bearbeiten]] – Formatierung: Überschriften, Links, Listen, Tabellen, Bilder, Einzelnachweise
* [[Hilfe:Vorlagen]] – Infoboxen, Hinweise und Navigationsleisten
* [[Hilfe:Bilder]] – Dateien hochladen und einbinden
* [[Wiki:Richtlinien]] – was in einen Artikel gehört
* [[Wiki:Mitmachen]] – erste Schritte

== Werkzeuge ==
* '''Versionsgeschichte''': jede Änderung bleibt erhalten und kann verglichen oder wiederhergestellt werden.
* '''Diskussion''': zu jeder Seite gibt es eine Diskussionsseite; unterschreibe dort mit <code><nowiki>~~~~</nowiki></code>.
* '''Beobachten''' (Stern): Änderungen an der Seite erscheinen in deiner [[Spezial:Beobachtungsliste|Beobachtungsliste]].
* [[Spezial:Letzte Änderungen]], [[Spezial:Spezialseiten]]

[[Kategorie:Hilfe]]
"""

HILFE_BEARBEITEN = """Diese Seite zeigt die wichtigsten Formatierungen. Klicke auf „Bearbeiten“, um einen Artikel zu ändern. Die Werkzeugleiste über dem Eingabefeld fügt die meisten Formatierungen per Klick ein; mit „Vorschau zeigen“ siehst du das Ergebnis, bevor du speicherst.

== Text ==
{| class="wikitable"
! Du schreibst !! Du erhältst
|-
| <code><nowiki>''kursiv''</nowiki></code> || ''kursiv''
|-
| <code><nowiki>'''fett'''</nowiki></code> || '''fett'''
|-
| <code><nowiki>'''''fett und kursiv'''''</nowiki></code> || '''''fett und kursiv'''''
|-
| <code><nowiki><small>klein</small>, H<sub>2</sub>O, 10<sup>3</sup></nowiki></code> || <small>klein</small>, H<sub>2</sub>O, 10<sup>3</sup>
|-
| <code><nowiki>Zeile<br>Umbruch</nowiki></code> || Zeile<br>Umbruch
|}
Ein neuer Absatz beginnt nach einer Leerzeile.

== Überschriften ==
<pre>
== Abschnitt ==
=== Unterabschnitt ===
==== Unter-Unterabschnitt ====
</pre>
Ab drei Überschriften entsteht automatisch ein Inhaltsverzeichnis. Mit <code><nowiki>__NOTOC__</nowiki></code> wird es unterdrückt.

== Links ==
{| class="wikitable"
! Du schreibst !! Du erhältst
|-
| <code><nowiki>[[Reichstag]]</nowiki></code> || [[Reichstag]]
|-
| <code><nowiki>[[Kaiserlicher Senat|Senat]]</nowiki></code> || [[Kaiserlicher Senat|Senat]]
|-
| <code><nowiki>[[Kurfürst]]en</nowiki></code> || [[Kurfürst]]en
|-
| <code><nowiki>[[Imperium Germanicum#Geschichte]]</nowiki></code> || [[Imperium Germanicum#Geschichte]]
|-
| <code><nowiki>[https://discord.com Discord]</nowiki></code> || [https://discord.com Discord]
|-
| <code><nowiki>[/regierung/ Die Reichsregierung]</nowiki></code> || [/regierung/ Die Reichsregierung]
|}
Links auf Seiten, die es noch nicht gibt, erscheinen rot.

== Listen ==
<pre>
* Aufzählung
** Unterpunkt
# Nummerierte Liste
# Zweiter Eintrag
; Begriff : Erklärung
</pre>

== Einzelnachweise ==
Belege stehen in <code><nowiki><ref>…</ref></nowiki></code> direkt hinter der Aussage. Am Ende des Artikels sammelt <code><nowiki><references /></nowiki></code> sie unter „Einzelnachweise“. Mehrfach genutzte Belege bekommen einen Namen: <code><nowiki><ref name="charta">…</ref></nowiki></code>, danach reicht <code><nowiki><ref name="charta" /></nowiki></code>. Für die Charta gibt es die Vorlage <code><nowiki>{{Charta|V|17}}</nowiki></code> → {{Charta|V|17}}.

== Tabellen ==
<pre>
{| class="wikitable sortable"
|+ Überschrift
! Spalte 1 !! Spalte 2
|-
| Zelle || Zelle
|}
</pre>
Mit <code>sortable</code> lässt sich die Tabelle per Klick auf die Kopfzeile sortieren.

== Bilder ==
<code><nowiki>[[Datei:Reichswappen.png|mini|Das Reichswappen]]</nowiki></code> – siehe [[Hilfe:Bilder]].

== Kategorien und Weiterleitungen ==
* <code><nowiki>[[Kategorie:Teilstaat]]</nowiki></code> am Ende des Artikels ordnet ihn einer Kategorie zu.
* <code><nowiki>#WEITERLEITUNG [[Zielartikel]]</nowiki></code> als einziger Inhalt macht aus einer Seite eine Weiterleitung.

== Diskussionen ==
Auf Diskussionsseiten unterschreibst du mit <code><nowiki>~~~~</nowiki></code>; daraus wird beim Speichern dein Name mit Datum. Antworten rückst du mit <code>:</code> ein.

[[Kategorie:Hilfe]]
"""

HILFE_VORLAGEN = """Vorlagen sind Bausteine, die mit doppelten geschweiften Klammern eingebunden werden: <code><nowiki>{{Name|Wert|feld=Wert}}</nowiki></code>. Über „Vorlage einfügen“ in der Werkzeugleiste fügst du sie mit allen Feldern ein.

== Infoboxen ==
Die Infobox steht ganz am Anfang eines Artikels, rechts neben der Einleitung.
{| class="wikitable"
! Vorlage !! Für
|-
| [[Vorlage:Infobox Staat|Infobox Staat]] || Staaten (Beispiel: [[Imperium Germanicum]])
|-
| [[Vorlage:Infobox Teilstaat|Infobox Teilstaat]] || Teilstaaten und Gebiete
|-
| [[Vorlage:Infobox Person|Infobox Person]] || Personen, Herrscher
|-
| [[Vorlage:Infobox Organisation|Infobox Organisation]] || Reichsorgane, Behörden, Institutionen
|-
| [[Vorlage:Infobox Ort|Infobox Ort]] || Städte und Orte
|-
| [[Vorlage:Infobox Gebäude|Infobox Gebäude]] || Bauwerke
|-
| [[Vorlage:Infobox Einheit|Infobox Einheit]] || militärische Verbände
|-
| [[Vorlage:Infobox Ereignis|Infobox Ereignis]] || Ereignisse
|-
| [[Vorlage:Infobox Währung|Infobox Währung]] || Währungen
|-
| [[Vorlage:Infobox|Infobox]] || alles andere: beliebige Felder, z. B. <code><nowiki>{{Infobox|titel=…|bild=…|Gegründet=1871}}</nowiki></code>
|}
Jede Infobox nimmt zusätzlich beliebige eigene Felder an; sie erscheinen als weitere Zeilen.

== Hinweise und Bausteine ==
* <code><nowiki>{{Hauptartikel|Reichstag}}</nowiki></code>, <code><nowiki>{{Siehe auch|A|B}}</nowiki></code>, <code><nowiki>{{Dieser Artikel|…}}</nowiki></code>
* <code><nowiki>{{Zitat|Text|Autor|Quelle}}</nowiki></code>
* <code><nowiki>{{Charta|III|5}}</nowiki></code> – Verweis auf die Imperiale Charta
* Wartung: <code><nowiki>{{Lückenhaft|Grund}}</nowiki></code>, <code><nowiki>{{Belege fehlen}}</nowiki></code>, <code><nowiki>{{Überarbeiten|Grund}}</nowiki></code>, <code><nowiki>{{Veraltet}}</nowiki></code>, <code><nowiki>{{Baustelle}}</nowiki></code>, <code><nowiki>{{Löschantrag|Grund ~~~~}}</nowiki></code>, <code><nowiki>{{OOC}}</nowiki></code>

== Navigationsleisten ==
<code><nowiki>{{Navigationsleiste|titel=…|inhalt=[[A]] · [[B]]}}</nowiki></code> erzeugt eine aufklappbare Leiste am Artikelende. Fertige Leisten: [[Vorlage:Teilstaaten]], [[Vorlage:Reichsorgane]].

== Live-Daten aus der Reichskarte ==
* <code><nowiki>{{Reich|einwohner}}</nowiki></code> → {{Reich|einwohner}}, <code><nowiki>{{Reich|teilstaaten}}</nowiki></code> → {{Reich|teilstaaten}}
* <code><nowiki>{{Teilstaat|Freier Hansebund|hauptstadt}}</nowiki></code> → {{Teilstaat|Freier Hansebund|hauptstadt}} (Felder: name, hauptstadt, einwohner, kreise)
* <code><nowiki>{{Teilstaatentabelle}}</nowiki></code> – sortierbare Liste aller Teilstaaten

== Eigene Vorlagen ==
Jede Seite im Namensraum „Vorlage:“ kann eingebunden werden. Parameter stehen dort als <code><nowiki>{{{1}}}</nowiki></code> oder <code><nowiki>{{{name|Vorgabe}}}</nowiki></code>. Mit <code><nowiki><noinclude>…</noinclude></nowiki></code> markierter Text erscheint nur auf der Vorlagenseite selbst. Parserfunktionen: <code><nowiki>{{#if:…|…|…}}</nowiki></code>, <code><nowiki>{{#ifeq:a|b|…|…}}</nowiki></code>, <code><nowiki>{{#switch:…}}</nowiki></code>.

[[Kategorie:Hilfe]]
"""

HILFE_BILDER = """== Hochladen ==
Über [[Spezial:Hochladen]] lädst du Bilder (PNG, JPG, WebP, GIF, bis 12 MB) hoch. Gib eine Beschreibung und die Quelle an. Lade nur Bilder hoch, die du selbst erstellt hast oder verwenden darfst; Bilder realer Personen nur mit deren Einverständnis.

== Einbinden ==
{| class="wikitable"
! Du schreibst !! Ergebnis
|-
| <code><nowiki>[[Datei:Name.png|mini|Beschriftung]]</nowiki></code> || Vorschaubild rechts mit Rahmen und Beschriftung
|-
| <code><nowiki>[[Datei:Name.png|mini|links|200px|…]]</nowiki></code> || links, 200 Pixel breit
|-
| <code><nowiki>[[Datei:Name.png|mini|hochkant|…]]</nowiki></code> || für Hochformate
|-
| <code><nowiki>[[Datei:Name.png|120px]]</nowiki></code> || ohne Rahmen im Text
|-
| <code><nowiki>[[:Datei:Name.png]]</nowiki></code> || Link auf die Dateiseite
|}
Mehrere Bilder nebeneinander:
<pre>
<gallery>
Datei:Reichsflagge.png|Reichsflagge
Datei:Reichswappen.png|Reichswappen
</gallery>
</pre>
Alle Dateien: [[Spezial:Dateien]].

[[Kategorie:Hilfe]]
"""

RICHTLINIEN = """Das Imperium-Wiki ist die Enzyklopädie des Rollenspiels des [[Imperium Germanicum]]. Damit es verlässlich bleibt, gelten diese Grundsätze.

== Was in das Wiki gehört ==
* Artikel beschreiben das Reich, seine [[Teilstaaten des Imperium Germanicum|Teilstaaten]], Institutionen, Personen, Orte, Ereignisse und Gesetze ''im Rollenspiel'' (IC).
* Spielregeln und Hinweise außerhalb des Rollenspiels werden mit <code><nowiki>{{OOC}}</nowiki></code> gekennzeichnet.
* Persönliche Daten realer Menschen (Klarnamen, Adressen, Fotos ohne Einverständnis) gehören nicht ins Wiki.

== Wie Artikel geschrieben werden ==
* '''Sachlich und neutral:''' Ein Artikel beschreibt, er wirbt nicht und greift niemanden an.
* '''Belegt:''' Aussagen werden mit Einzelnachweisen belegt, etwa auf die [[Imperiale Charta]], Beschlüsse oder Meldungen der Reichsregierung.
* '''Einleitung:''' Der erste Satz erklärt das Thema („Der '''Reichstag''' ist …“).
* '''Verlinkt:''' Wichtige Begriffe werden beim ersten Vorkommen verlinkt; jeder Artikel gehört in mindestens eine Kategorie.
* '''Nichts erfinden:''' Was im Rollenspiel nicht feststeht, bleibt offen oder wird mit <code><nowiki>{{Lückenhaft}}</nowiki></code> markiert.

== Umgang miteinander ==
Meinungsverschiedenheiten werden auf der Diskussionsseite geklärt, nicht durch gegenseitiges Zurücksetzen. Beiträge auf Diskussionsseiten werden mit <code><nowiki>~~~~</nowiki></code> unterschrieben. Es gelten die Regeln des Discord-Servers.

== Administratoren ==
Administratoren sind der Kaiser und der Kronkanzler ([[Wiki:Administratoren]]). Sie können Seiten löschen und schützen sowie Benutzer bei Verstößen sperren.

[[Kategorie:Wiki]]
"""

ADMINS = """Die Administratoren des Imperium-Wikis sind von Amts wegen:
* '''der Kaiser''' ([[Souverän]]) und
* '''der [[Kronkanzler]]'''.

Wer eines dieser Ämter innehat, erhält die Rechte automatisch über seine Discord-Rolle; mit dem Ende des Amtes enden sie.

== Rechte ==
{| class="wikitable"
! Recht !! Alle angemeldeten Mitglieder !! Administratoren
|-
| Artikel lesen, Versionen vergleichen || ja || ja
|-
| Artikel anlegen und bearbeiten || ja || ja
|-
| Seiten verschieben, Dateien hochladen || ja || ja
|-
| Geschützte Seiten bearbeiten || – || ja
|-
| Seiten löschen und wiederherstellen || – || ja
|-
| Seiten schützen || – || ja
|-
| Bearbeitungen mit einem Klick zurücksetzen || – || ja
|-
| Benutzer sperren || – || ja
|-
| Fremde Dateien überschreiben || – || ja
|}

== Anliegen ==
Löschwünsche werden mit <code><nowiki>{{Löschantrag|Begründung ~~~~}}</nowiki></code> auf der Seite markiert. Siehe auch [[Spezial:Administratoren]] und [[Spezial:Logbuch]].

[[Kategorie:Wiki]]
"""

UEBER = """Das '''Imperium-Wiki''' ist die Enzyklopädie des [[Imperium Germanicum]]. Es sammelt das Wissen über das Reich, seine Teilstaaten, Institutionen, Personen und Geschichte im Rollenspiel – aufgebaut wie Wikipedia und geschrieben von den Staatsbürgern selbst.

== Mitschreiben ==
Jedes Mitglied unseres Discord-Servers kann sich mit Discord anmelden und Artikel anlegen oder verbessern. Alle Änderungen sind in der Versionsgeschichte nachvollziehbar. Siehe [[Wiki:Mitmachen]] und [[Wiki:Richtlinien]].

== Verwaltung ==
Administratoren sind der Kaiser und der Kronkanzler ([[Wiki:Administratoren]]).

== Datenschutz ==
Beim Bearbeiten werden dein Discord-Anzeigename, deine Discord-ID und der Zeitpunkt in der Versionsgeschichte gespeichert und öffentlich angezeigt. Näheres in der [/datenschutz/ Datenschutzerklärung].

[[Kategorie:Wiki]]
"""

MITMACHEN = """Schön, dass du mitschreiben möchtest! So geht es los:

# '''Anmelden:''' oben rechts auf „Anmelden“ klicken und mit Discord bestätigen.
# '''Etwas verbessern:''' Auf jeder Seite gibt es „Bearbeiten“ – auch einzelne Abschnitte lassen sich bearbeiten. Kleine Korrekturen sind immer willkommen.
# '''Neuen Artikel anlegen:''' Klicke auf einen roten Link oder nutze [[Spezial:Neue Seite]]. Mit „Artikelgerüst einfügen“ bekommst du eine Vorlage mit Infobox und Abschnitten.
# '''Vorschau nutzen:''' Vor dem Speichern mit „Vorschau zeigen“ prüfen und kurz zusammenfassen, was du geändert hast.

== Was fehlt? ==
* [[Spezial:Gewünschte Seiten]] – verlinkte, aber fehlende Artikel
* [[:Kategorie:Wiki:Lückenhaft]] – Artikel mit Lücken
* [[Spezial:Kurze Seiten]] – Artikel, die ausgebaut werden können

Hilfe zur Formatierung: [[Hilfe:Bearbeiten]], [[Hilfe:Vorlagen]], [[Hilfe:Bilder]].

[[Kategorie:Wiki]]
"""

KATEGORIEN = {
    "Imperium Germanicum": "Oberkategorie für alle Artikel über das [[Imperium Germanicum]].",
    "Teilstaat": "Die [[Teilstaaten des Imperium Germanicum]].\n\n[[Kategorie:Imperium Germanicum]]",
    "Reichsorgan": "Die obersten Organe des Reiches nach der [[Imperiale Charta|Imperialen Charta]].\n\n[[Kategorie:Imperium Germanicum]]",
    "Staatsamt": "Ämter im [[Imperium Germanicum]].\n\n[[Kategorie:Imperium Germanicum]]",
    "Person": "Personen im Rollenspiel des [[Imperium Germanicum]].\n\n[[Kategorie:Imperium Germanicum]]",
    "Souverän": "Die Souveräne (Kaiser) des [[Imperium Germanicum]].\n\n[[Kategorie:Person]]",
    "Recht": "Verfassung, Gesetze und Rechtsprechung.\n\n[[Kategorie:Imperium Germanicum]]",
    "Wirtschaft": "Währung, Finanzen und Handel.\n\n[[Kategorie:Imperium Germanicum]]",
    "Staat": "Staaten.",
    "Lesenswert": "Besonders gelungene Artikel. Einer davon erscheint täglich als „Artikel des Tages“ auf der [[Hauptseite]].",
    "Hilfe": "Hilfeseiten des Imperium-Wikis.",
    "Wiki": "Projektseiten des Imperium-Wikis.",
    "Vorlage": "Vorlagen des Imperium-Wikis. Übersicht: [[Hilfe:Vorlagen]].",
    "Wappen": "Wappen des Reiches und der Teilstaaten.",
    "Staatssymbol": "Flaggen, Wappen und Standarten des Reiches.",
    "Emblem": "Stilisierte Embleme der Reichsorgane.",
}

VORLAGE_REICHSORGANE = """{{Navigationsleiste
| titel = Verfassungsorgane des [[Imperium Germanicum]]
| inhalt = [[Souverän]] · [[Kaiserlicher Senat]] · [[Reichstag]] · [[Reichsregierung]] · [[Reichsgerichtshof]]<br><small>[[Imperiale Charta]] · [[Kronkanzler]] · [[Hand des Kaisers]] · [[Kurfürst]]</small>
}}<noinclude>
Navigationsleiste für die Artikel über die Reichsorgane. Einbinden mit <code><nowiki>{{Reichsorgane}}</nowiki></code> am Artikelende.
[[Kategorie:Vorlage]]</noinclude>"""


def vorlage_teilstaaten(staaten):
    links = " · ".join(f"[[{t['name']}]]" for t in sorted(staaten, key=lambda x: x["name"]))
    return ("{{Navigationsleiste\n| titel = [[Teilstaaten des Imperium Germanicum|Teilstaaten und Gebiete des Imperium Germanicum]]\n"
            f"| inhalt = {links}\n}}}}<noinclude>\nNavigationsleiste für die Teilstaaten. Neue Teilstaaten hier ergänzen.\n[[Kategorie:Vorlage]]</noinclude>")


VORLAGE_DOKU = {
    "Infobox Staat": "Infobox für Staaten, Vorbild: [[Imperium Germanicum]].",
    "Infobox Teilstaat": "Infobox für Teilstaaten und Gebiete des Reiches.",
    "Infobox Person": "Infobox für Personen.",
    "Infobox Organisation": "Infobox für Reichsorgane, Behörden und Institutionen.",
    "Infobox Ort": "Infobox für Städte und Orte.",
    "Infobox Gebäude": "Infobox für Bauwerke.",
    "Infobox Einheit": "Infobox für militärische Verbände.",
    "Infobox Ereignis": "Infobox für Ereignisse.",
    "Infobox Währung": "Infobox für Währungen.",
    "Infobox": "Allgemeine Infobox mit beliebigen Feldern: <code><nowiki>{{Infobox|titel=…|bild=…|bildtext=…|Feldname=Wert}}</nowiki></code>.",
    "Hauptartikel": "Hinweis auf den Hauptartikel zu einem Abschnitt: <code><nowiki>{{Hauptartikel|Titel}}</nowiki></code>.",
    "Siehe auch": "Hinweis auf verwandte Artikel: <code><nowiki>{{Siehe auch|A|B}}</nowiki></code>.",
    "Zitat": "Hervorgehobenes Zitat: <code><nowiki>{{Zitat|Text|Autor|Quelle}}</nowiki></code>.",
    "Charta": "Verweis auf die Imperiale Charta: <code><nowiki>{{Charta|Abschnitt|Paragraph}}</nowiki></code>, z. B. {{Charta|V|17}}.",
    "Lückenhaft": "Wartungsbaustein für unvollständige Artikel: <code><nowiki>{{Lückenhaft|Grund}}</nowiki></code>.",
    "Navigationsleiste": "Aufklappbare Leiste am Artikelende: <code><nowiki>{{Navigationsleiste|titel=…|inhalt=…}}</nowiki></code>.",
}


def behoerdentabelle_vorlage():
    return behoerden_tabelle() + "<noinclude>\nTabelle der Behörden der Reichsregierung (Stand beim Anlegen; bitte bei Änderungen pflegen).\n[[Kategorie:Vorlage]]</noinclude>"


# ---------------------------------------------------------------- Anlegen

def anlegen(con):
    if con.execute("SELECT COUNT(*) FROM wiki_seiten").fetchone()[0]:
        return
    log.info("Imperium-Wiki: lege Startinhalte an")
    try:
        r = con.execute("SELECT stand FROM karte_versionen ORDER BY id DESC LIMIT 1").fetchone()
        staaten = json.loads(r[0]).get("staaten", []) if r else []
    except Exception:
        staaten = []
    bilder(con, staaten)

    def s(titel, text, schutz=""):
        n = M.normalisieren(titel)
        W.speichern(con, n[0], n[1], text, W.SYSTEM_ID, W.SYSTEM_NAME, "Startinhalt des Imperium-Wikis")
        if schutz:
            con.execute("UPDATE wiki_seiten SET schutz=? WHERE ns=? AND titel=?", (schutz, n[0], n[1]))
            con.commit()

    # Vorlagen zuerst, damit Links und Kategorien beim Speichern der Artikel stimmen
    s("Vorlage:Reichsorgane", VORLAGE_REICHSORGANE)
    s("Vorlage:Teilstaaten", vorlage_teilstaaten(staaten))
    s("Vorlage:Behördentabelle", behoerdentabelle_vorlage())
    for name, doku in VORLAGE_DOKU.items():
        s("Vorlage:" + name, doku + "\n\nSiehe [[Hilfe:Vorlagen]].\n\n[[Kategorie:Vorlage]]")
    s("Hauptseite", HAUPTSEITE, "admin")
    s("Imperium Germanicum", IMPERIUM)
    s("Teilstaaten des Imperium Germanicum", TEILSTAATEN)
    for t in staaten:
        s(t["name"], teilstaat_text(t, bool(W.datei_info(con, f"Wappen {t['name']}.png"))))
    s("Souverän", SOUVERAEN)
    s("Alexander IX.", ALEXANDER)
    s("Reichstag", REICHSTAG)
    s("Kaiserlicher Senat", SENAT)
    s("Reichsgerichtshof", RGH)
    s("Reichsregierung", REGIERUNG)
    s("Kronkanzler", KRONKANZLER)
    s("Hand des Kaisers", HAND)
    s("Kurfürst", KURFUERST)
    s("Imperiale Charta", CHARTA)
    s("Krone (Währung)", KRONE)
    s("Reichskarte", REICHSKARTE)
    s("Portal:Imperium Germanicum", PORTAL)
    for ziel, quelle in [("Imperium Germanicum", "Reich"), ("Imperium Germanicum", "Das Reich"), ("Reichshauptstadt Groß-Berlin", "Groß-Berlin"),
                         ("Souverän", "Kaiser"), ("Kaiserlicher Senat", "Senat"), ("Imperiale Charta", "Charta"),
                         ("Imperium Germanicum#Staatssymbole", "Reichsflagge"), ("Imperium Germanicum#Staatssymbole", "Reichswappen"),
                         ("Kronkanzler", "Kanzler der Krone"), ("Kronkanzler", "Kronkanzleramt"), ("Krone (Währung)", "Krone"),
                         ("Teilstaaten des Imperium Germanicum", "Teilstaaten"), ("Teilstaaten des Imperium Germanicum", "Teilstaat"),
                         ("Kurfürst", "Kurfürsten"), ("Hand des Kaisers", "Reichsombudsmann")]:
        s(quelle, f"#WEITERLEITUNG [[{ziel}]]")
    s("Hilfe:Übersicht", HILFE_UEBERSICHT)
    s("Hilfe:Bearbeiten", HILFE_BEARBEITEN)
    s("Hilfe:Vorlagen", HILFE_VORLAGEN)
    s("Hilfe:Bilder", HILFE_BILDER)
    s("Wiki:Richtlinien", RICHTLINIEN, "admin")
    s("Wiki:Administratoren", ADMINS, "admin")
    s("Wiki:Über das Imperium-Wiki", UEBER, "admin")
    s("Wiki:Mitmachen", MITMACHEN)
    for name, text in KATEGORIEN.items():
        s("Kategorie:" + name, text)
    W.stand_erhoehen()
    log.info("Imperium-Wiki: Startinhalte angelegt")
