"""Ranggefüge der Reichsinstitutionen und des Kaiserlichen Militärs (Seite informationen/ranggefuege/, seit 11.12.2026).

Dienstgrade wie im Bot (imperium-bot/dienstgrade.py, Beschluss „Imperium Germanicum – Dienstgrade“ im Reichsgesetzblatt);
Ranggrafiken (Schulterklappen, Kragenspiegel, Armtressen) aus dem Drive-Ordner des Nutzers:
https://drive.google.com/drive/folders/1pCIvrgAnpbs_tu5X9xmZPTkbVVIBHbgR
QUELLE ordnet jeder Grafik (Kennung) ihre Datei in diesem Ordner zu; _build/raenge_bilder.py schneidet sie zu und schreibt
assets/img/raenge/<kennung>-s.webp (Tabelle) und -l.webp (Vergrößerung) sowie raenge_bilder.json (Maße).
Fehlt eine Grafik, steht in der Tabelle „Grafik folgt“: Datei in QUELLE eintragen, raenge_bilder.py und deploy.sh laufen lassen.
"""
import reichsbehoerden as RB

# Kennung → Pfad im Drive-Ordner (Unterordner wie dort; „Heer/Schulterklappen“ usw.)
QUELLE = {
    # Oberbefehlshaber (Souverän) und Großmarschall
    "ob-heer": "Oberbefehlshaber/Souverän_Heer.png",
    "ob-luftwaffe": "Oberbefehlshaber/Souverän_Luftwaffe.png",
    "ob-marine": "Oberbefehlshaber/Souverän_Marine.png",
    "ob-kragen-heer": "Oberbefehlshaber/OF-10 Kragen Heer.png",
    "ob-kragen-luftwaffe": "Oberbefehlshaber/OF-10 Luftwaffe (1).png",
    "ob-tresse-marine": "Oberbefehlshaber/Souverän_Armtresse.png",
    "ob-tresse-luftwaffe": "Oberbefehlshaber/Souverän_Luftwaffe_Armtresse.png",
    "gm-heer": "Großmarschall/Großmarschall_Heer.png",
    "gm-luftwaffe": "Großmarschall/Großmarschall_Luftwaffe.png",
    "gm-marine": "Großmarschall/Großmarschall Marine.png",
    "gm-kragen": "Großmarschall/Großmarschall Kragen Herr und Luftwaffe.png",
    "gm-tresse": "Großmarschall/Armtresse_Großmarschall.png",
    # Heer
    "heer-kragen-of10": "Heer/Kragenspiegel/OF-10 Kragen Heer.png",
    "heer-kragen-of9": "Heer/Kragenspiegel/OF-9 bis OF-6 Kragenheer.png",
    "heer-kragen-of5": "Heer/Kragenspiegel/OF-5 bis OR-1 Kragenspiegel Heer.png",
    "heer-of10": "Heer/Schulterklappen/OF-10 Heer.png",
    "heer-of9": "Heer/Schulterklappen/OF-9 Heer.png",
    "heer-of8": "Heer/Schulterklappen/OF-8 Heer.png",
    "heer-of7": "Heer/Schulterklappen/OF-7 Heer.png",
    "heer-of6": "Heer/Schulterklappen/OF-6 Heer.png",
    "heer-of5b": "Heer/Schulterklappen/OF-5 (Brigadeoberst) Heer.png",
    "heer-of5": "Heer/Schulterklappen/OF-5 Oberst (Heer.png",
    "heer-of4": "Heer/Schulterklappen/OF-4 Heer.png",
    "heer-of3": "Heer/Schulterklappen/OF-3 Heer.png",
    "heer-of2": "Heer/Schulterklappen/OF-2 Heer.png",
    "heer-of1o": "Heer/Schulterklappen/OF-1 Oberleutnant Heer.png",
    "heer-of1": "Heer/Schulterklappen/OF-1 Heer Leutnant.png",
    "heer-or9": "Heer/Schulterklappen/OR-9 Heer.png",
    "heer-or8": "Heer/Schulterklappen/OR-8 Heer.png",
    "heer-or7": "Heer/Schulterklappen/OR-7 Heer.png",
    "heer-or6": "Heer/Schulterklappen/OR-6 Heer.png",
    "heer-or5": "Heer/Schulterklappen/OR-5 Heer.png",
    "heer-or4o": "Heer/Schulterklappen/OR-4 Oberstabsgefreiter Heer.png",
    "heer-or4": "Heer/Schulterklappen/OR-4 Stabsgefreiter Heer.png",
    "heer-or3": "Heer/Schulterklappen/OR-3 Heer.png",
    "heer-or2": "Heer/Schulterklappen/OR-2 Heer.png",
    "heer-or1o": "Heer/Schulterklappen/OR-1 Obersoldat Heer.png",
    "heer-or1": "Heer/Schulterklappen/OR-1 Soldat Heer.png",
    # Luftwaffe
    "lw-kragen-of10": "Luftwaffe/Kragen/OF-10 Luftwaffe (1).png",
    "lw-kragen-of9": "Luftwaffe/Kragen/OF-9 Luftwaffe Kragen.png",
    "lw-kragen-of8": "Luftwaffe/Kragen/OF-8 Kragen Luftwaffe.png",
    "lw-kragen-of7": "Luftwaffe/Kragen/OF-7 Luftwaffe Kragen.png",
    "lw-kragen-of6": "Luftwaffe/Kragen/OF-6 Lutwaffe Kragen.png",
    "lw-kragen-of5": "Luftwaffe/Kragen/OF-5 bis OR-1 Kragen Luftwaffe.png",
    "lw-of10": "Luftwaffe/OF-10 Luftwaffe.png",
    "lw-of9": "Luftwaffe/OF-9 Luftwaffe.png",
    "lw-of8": "Luftwaffe/OF-8 Luft.png",
    "lw-of7": "Luftwaffe/OF-7 Luft.png",
    "lw-of6": "Luftwaffe/OF-6 Luft.png",
    "lw-of5": "Luftwaffe/OF-5 Oberst Luftwaffe (1).png",
    "lw-of4": "Luftwaffe/OF-4 Luftwaffe.png",
    "lw-of3": "Luftwaffe/OF-3 Luftwaffe.png",
    "lw-of2": "Luftwaffe/OF-2 Luft.png",
    "lw-of1o": "Luftwaffe/OF-1 Luftwaffe Oberleutenant.png",
    "lw-of1": "Luftwaffe/OF-1 Luftwaffe Leutnant.png",
    "lw-or9": "Luftwaffe/OR-9 Luftwaffe.png",
    "lw-or8": "Luftwaffe/OR-8 Luftwaffe.png",
    "lw-or7": "Luftwaffe/OR-7 Luftwaffe.png",
    "lw-or6": "Luftwaffe/OR-6 Luftwaffe.png",
    "lw-or5": "Luftwaffe/OR-5 Luftwaffe.png",
    "lw-or4o": "Luftwaffe/OR-4 Oberstabsgefreiter.png",
    "lw-or4": "Luftwaffe/OR-4 Stabsgefreiter Luftwaffe.png",
    "lw-or3": "Luftwaffe/OR-3 Luftwaffe.png",
    "lw-or2": "Luftwaffe/OR-2 Luftwaffe.png",
    "lw-or1o": "Luftwaffe/OR-1 Luftwaffe Oberflieger.png",
    "lw-or1": "Luftwaffe/OR-1 Flieger Luftwaffe.png",
    # Marine (Mannschaften bis Obermaat: Ärmelabzeichen)
    "m-of10": "Marine/Schulterklappen/OF-10 Marine.png",
    "m-of9": "Marine/Schulterklappen/OF-9 Marine.png",
    "m-of8": "Marine/Schulterklappen/OF-8 Marine.png",
    "m-of7": "Marine/Schulterklappen/OF-7 Marine.png",
    "m-of6": "Marine/Schulterklappen/OF-6 M.png",
    "m-of5k": "Marine/Schulterklappen/OF-5 Kommodore Marine.png",
    "m-of5": "Marine/Schulterklappen/OF-5 Marine Kpt. z. See.png",
    "m-of4": "Marine/Schulterklappen/OF-4 Marine.png",
    "m-of3": "Marine/Schulterklappen/OF-3 Marine.png",
    "m-of2": "Marine/Schulterklappen/OF-2 Marine.png",
    "m-of1o": "Marine/Schulterklappen/OF-1 Marine Oberleutnant.png",
    "m-of1": "Marine/Schulterklappen/OF-1 Leutnant Marine.png",
    "m-or9o": "Marine/Schulterklappen/OR-9 Stabsoberbootsmann.png",
    "m-or9": "Marine/Schulterklappen/OR-9 Stabsbootsmann.png",
    "m-or8": "Marine/Schulterklappen/OR-8 Marine.png",
    "m-or7": "Marine/Schulterklappen/OR-7 Marine.png",
    "m-or6": "Marine/Schulterklappen/OR-6 Marine.png",
    "m-or5": "Marine/Schulterklappen/OR-5 Marine.png",
    "m-or4o": "Marine/Schulterklappen/OR-4 Obermatrosenstabsgefreiter Marine.png",
    "m-or4": "Marine/Schulterklappen/OR-4 Matrosenstabsgefreiter Marine.png",
    "m-or3": "Marine/Schulterklappen/OR-3 Marine.png",
    "m-or2": "Marine/Schulterklappen/OR-2 Marine.png",
    "m-or1o": "Marine/Schulterklappen/OR-1 Matrosengefreiter.png",
    "m-or1": "Marine/Schulterklappen/OR-1 Matrose.png",
    "m-tresse-of10": "Marine/Armtressen/Tresse_OF-10.png",
    "m-tresse-of9": "Marine/Armtressen/Tresse_OF-9.png",
    "m-tresse-of8": "Marine/Armtressen/Tresse_OF-8.png",
    "m-tresse-of7": "Marine/Armtressen/Tresse_OF-7.png",
    "m-tresse-of5k": "Marine/Armtressen/Tresse_OF-5.png",
    "m-tresse-of5": "Marine/Armtressen/Tresse_OF-5 Kpt. z. See.png",
    "m-tresse-of4": "Marine/Armtressen/Tresse_OF-4 & 3.png",
    "m-tresse-of2": "Marine/Armtressen/Tresse_OF-2.png",
    "m-tresse-of1o": "Marine/Armtressen/Tresse_OF1 Oberleutenant.png",
    "m-tresse-of1": "Marine/Armtressen/Tresse_OF 1 Leutnant.png",
    # Reichssicherheitsamt
    "krs-kragen-of10": "KRS/KRS OF-10 Kragen.png",
    "krs-kragen-of9": "KRS/OF-9 bis OF-6 KRS Kragen.png",
    "krs-kragen-of5": "KRS/OR-1 bis OF-5 KRS Kragen.png",
    "krs-of10": "KRS/OF-10 KRS.png",
    "krs-of9": "KRS/OF-9 KRS.png",
    "krs-of8": "KRS/OF-8 KRS.png",
    "krs-of7": "KRS/OF-7 KRS.png",
    "krs-of6": "KRS/OF-6 KRS.png",
    "krs-of5b": "KRS/OF-5 (Brigadeoberst) KRS.png",
    "krs-of5": "KRS/OF-5 Oberst KRS.png",
    "krs-of4": "KRS/OF-4 KRS.png",
    "krs-of3": "KRS/OF-3 KRS.png",
    "krs-of2": "KRS/OF-2 KRS.png",
    "krs-of1o": "KRS/OF-1 KRS Oberleutnant.png",
    "krs-of1": "KRS/OF-1 Leutenant KRS.png",
    "krs-or9": "KRS/OR-9 KRS.png",
    "krs-or8": "KRS/OR-9 KRS (1).png",          # im Drive als „OR-9 … (1)“ abgelegt, zeigt aber zwei Sterne = Oberfeldwebel
    "krs-or7": "KRS/OR-7 KRS.png",
    "krs-or6": "KRS/OR-6 KRS.png",
    "krs-or5": "KRS/OR-5 KRS.png",
    "krs-or4o": "KRS/OR-4 Oberstabsgefreiter KRS.png",
    "krs-or4": "KRS/OR-4 Stabsgefreiter KRS.png",
    "krs-or3": "KRS/OR-3 KRS.png",
    "krs-or2": "KRS/OR-2 KRS.png",
    "krs-or1o": "KRS/OR-1 Obersoldat KRS.png",
    "krs-or1": "KRS/OR-1 Soldat KRS.png",
    # Polizei
    "pol-kragen": "Polizei/Kragenspiegel Polizei (Alle).png",
    "pol-of9": "Polizei/Leitender Polizeidirektor.png",
    "pol-of8": "Polizei/Polizeidirektor (1).png",
    "pol-of7": "Polizei/Polizeioberrat.png",
    "pol-of6": "Polizei/Polizeirat.png",
    "pol-of5": "Polizei/Erster Polizeihauptkommissar (m.Z.).png",
    "pol-of4": "Polizei/Erster Polizeihauptkommissar.png",
    "pol-of3": "Polizei/Polizeihauptkommissar (m.Z.).png",
    "pol-of2": "Polizei/Polizeihauptkommissar.png",
    "pol-of1o": "Polizei/Polizeioberkommissar.png",
    "pol-of1": "Polizei/Polizeikommissar.png",
    "pol-or8": "Polizei/Polizeihauptmeister (m.Z.).png",
    "pol-or7": "Polizei/Polizeihauptmeister.png",
    "pol-or5": "Polizei/Polizeimeister.png",
    "pol-or4": "Polizei/Erster Polizeihauptwachtmeister (m.Z.).png",
    "pol-or3": "Polizei/Erster Polizeihauptwachtmeister.png",
    "pol-or2": "Polizei/Polizeihauptwachtmeister.png",
    "pol-or1o": "Polizei/Polizeioberwachtmeister.png",
    "pol-or1": "Polizei/Polizeiwachtmeister.png",
    # Zoll
    "zoll-kragen": "Zoll/Kragenspiegel Zoll (Alle).png",
    "zoll-of9": "Zoll/Leitender Regierungsdirektor.png",
    "zoll-of8": "Zoll/Regierungsdirektor.png",
    "zoll-of7": "Zoll/Oberregierungsrat.png",
    "zoll-of6": "Zoll/Regierungsrat.png",
    "zoll-of5": "Zoll/Zolloberamtsrat (m.Z.).png",
    "zoll-of4": "Zoll/Zolloberamtsrat.png",
    "zoll-of3": "Zoll/Zollamtrat.png",
    "zoll-of2": "Zoll/Zollamtsmann.png",
    "zoll-of1o": "Zoll/Zolloberinspektor.png",
    "zoll-of1": "Zoll/Zollinspektor.png",
    "zoll-or9": "Zoll/Zollamtsinspektor (m.Z.).png",
    "zoll-or8": "Zoll/Zollamtsinspektor.png",
    "zoll-or7": "Zoll/Zollhauptsekretär.png",
    "zoll-or6": "Zoll/Zollobersekretär.png",
    "zoll-or5": "Zoll/Zollsekretär.png",
    "zoll-or4": "Zoll/Erster Zollhauptwachtmeister.png",    # im Drive vertauscht benannt: offene Tresse = mit Zulage
    "zoll-or3": "Zoll/Erster Hauptzollwachtmeister.png",    # drei Sterne ohne Tresse = Erster Zollhauptwachtmeister
    "zoll-or2": "Zoll/Zollhauptwachtmeister.png",
    "zoll-or1o": "Zoll/Zolloberwachtmeister.png",
    "zoll-or1": "Zoll/Zollwachtmeister.png",
    # Katastrophenschutz (bisher nur der Kragenspiegel)
    "kks-kragen": "Katastrophenschutz/Kragenspiegel Katastrophenschutz (Alle).png",
}

MZ = "mit Zulage"

# Spitze der Streitkräfte (eigener Abschnitt über den Tabellen)
SPITZE = [
    {"id": "oberbefehlshaber", "stufe": "", "titel": "Der Souverän", "name": "Oberbefehlshaber der Streitkräfte",
     "text": "Seine Majestät der Kaiser führt als Souverän den Oberbefehl über Heer, Luftwaffe und Marine. Seine Abzeichen sind die Schulterstücke "
             "mit Reichsadler und gekreuzten Marschallstäben auf goldenem Geflecht.",
     "bilder": [("ob-heer", "Heer", "Schulterstück"), ("ob-luftwaffe", "Luftwaffe", "Schulterstück"), ("ob-marine", "Marine", "Schulterstück"),
                ("ob-kragen-heer", "Heer", "Kragenspiegel"), ("ob-kragen-luftwaffe", "Luftwaffe", "Kragenspiegel"),
                ("ob-tresse-marine", "Marine", "Armtresse"), ("ob-tresse-luftwaffe", "Luftwaffe", "Armtresse")]},
    {"id": "grossmarschall", "stufe": "OF-11", "titel": "OF-11", "name": "Großmarschall",
     "text": "Der höchste verleihbare Dienstgrad der kaiserlichen Streitkräfte steht über den Generalfeldmarschällen und dem Großadmiral "
             "und gilt teilstreitkraftübergreifend.",
     "bilder": [("gm-heer", "Heer", "Schulterstück"), ("gm-luftwaffe", "Luftwaffe", "Schulterstück"), ("gm-marine", "Marine", "Schulterstück"),
                ("gm-kragen", "Heer und Luftwaffe", "Kragenspiegel"), ("gm-tresse", "Marine", "Armtresse")]},
]

# Laufbahngruppen (Stufe → Gruppe), militärisch und im Vollzugsdienst
GRUPPEN_MIL = [("Generalität", 6, "OF"), ("Offiziere", 1, "OF"), ("Unteroffiziere", 5, "OR"), ("Mannschaften", 1, "OR")]
GRUPPEN_MARINE = [("Admiralität", 6, "OF"), ("Offiziere", 1, "OF"), ("Unteroffiziere", 5, "OR"), ("Mannschaften", 1, "OR")]
GRUPPEN_ZIVIL = [("Höherer Dienst", 6, "OF"), ("Gehobener Dienst", 1, "OF"), ("Mittlerer Dienst", 5, "OR"), ("Einfacher Dienst", 1, "OR")]


def gruppe(stufe, gruppen):
    art, n = stufe.split("-")
    for name, ab, a in gruppen:
        if a == art and int(n) >= ab:
            return name
    return ""


# Je Institution: Dienstgrade von oben nach unten als (Stufe, Bezeichnung, Schulterklappe, Armtresse, Zusatz)
def _r(stufe, name, schulter=None, tresse=None, zusatz=""):
    return {"stufe": stufe, "name": name, "schulter": schulter, "tresse": tresse, "zusatz": zusatz}


_HEER_NAMEN = [
    ("OF-10", "Generalfeldmarschall", "of10"), ("OF-9", "Generaloberst", "of9"), ("OF-8", "General der Waffengattung", "of8"),
    ("OF-7", "Generalleutnant", "of7"), ("OF-6", "Generalmajor", "of6"), ("OF-5", "Brigadeoberst", "of5b"), ("OF-5", "Oberst", "of5"),
    ("OF-4", "Oberstleutnant", "of4"), ("OF-3", "Major", "of3"), ("OF-2", "Hauptmann", "of2"), ("OF-1", "Oberleutnant", "of1o"),
    ("OF-1", "Leutnant", "of1"), ("OR-9", "Stabsfeldwebel", "or9"), ("OR-8", "Oberfeldwebel", "or8"), ("OR-7", "Feldwebel", "or7"),
    ("OR-6", "Unterfeldwebel", "or6"), ("OR-5", "Unteroffizier", "or5"), ("OR-4", "Oberstabsgefreiter", "or4o"), ("OR-4", "Stabsgefreiter", "or4"),
    ("OR-3", "Obergefreiter", "or3"), ("OR-2", "Gefreiter", "or2"), ("OR-1", "Obersoldat", "or1o"), ("OR-1", "Soldat", "or1"),
]

INSTITUTIONEN = [
    {"id": "heer", "name": "Kaiserliches Heer", "kurz": "Heer", "art": "militaer", "gruppen": GRUPPEN_MIL,
     "text": "Die Landstreitkräfte des Reiches. Die Waffenfarbe der Generalität ist Hochrot, Offiziere tragen silbernes Geflecht, "
             "Unteroffiziere die silberne Tresse.",
     "kragen": [("heer-kragen-of10", "OF-10", "Generalfeldmarschall"), ("heer-kragen-of9", "OF-9 bis OF-6", "Generalität"),
                ("heer-kragen-of5", "OF-5 bis OR-1", "Offiziere, Unteroffiziere und Mannschaften")],
     "raenge": [_r(s, n, "heer-" + k) for s, n, k in _HEER_NAMEN]},
    {"id": "luftwaffe", "name": "Kaiserliche Luftwaffe", "kurz": "Luftwaffe", "art": "militaer", "gruppen": GRUPPEN_MIL,
     "text": "Die Luftstreitkräfte des Reiches. Ihre Generalität trägt weiße Kragenspiegel mit goldenem Eichenlaub und Schwingen, "
             "die Zahl der Schwingen bezeichnet den Dienstgrad.",
     "kragen": [("lw-kragen-of10", "OF-10", "Generalfeldmarschall"), ("lw-kragen-of9", "OF-9", "Generaloberst"),
                ("lw-kragen-of8", "OF-8", "General der Waffengattung"), ("lw-kragen-of7", "OF-7", "Generalleutnant"),
                ("lw-kragen-of6", "OF-6", "Generalmajor"), ("lw-kragen-of5", "OF-5 bis OR-1", "Offiziere, Unteroffiziere und Mannschaften")],
     "raenge": [_r(s, n, "lw-" + k) for s, n, k in _HEER_NAMEN if k not in ("of5b", "or1o", "or1")]
               + [_r("OR-1", "Oberflieger", "lw-or1o"), _r("OR-1", "Flieger", "lw-or1")]},
    {"id": "marine", "name": "Kaiserliche Marine", "kurz": "Marine", "art": "militaer", "gruppen": GRUPPEN_MARINE, "tressen": True,
     "text": "Die Seestreitkräfte des Reiches. Offiziere tragen zur Schulterklappe die goldene Armtresse mit Stern; Mannschaften und "
             "Maate führen ihren Dienstgrad als Ärmelabzeichen.",
     "kragen": [],
     "raenge": [
         _r("OF-10", "Großadmiral", "m-of10", "m-tresse-of10"), _r("OF-9", "Flottenadmiral", "m-of9", "m-tresse-of9"),
         _r("OF-8", "Admiral", "m-of8", "m-tresse-of8"), _r("OF-7", "Vizeadmiral", "m-of7", "m-tresse-of7"),
         _r("OF-6", "Konteradmiral", "m-of6", "m-tresse-of6"), _r("OF-5", "Kommodore", "m-of5k", "m-tresse-of5k"),
         _r("OF-5", "Kapitän zur See", "m-of5", "m-tresse-of5"), _r("OF-4", "Fregattenkapitän", "m-of4", "m-tresse-of4"),
         _r("OF-3", "Korvettenkapitän", "m-of3", "m-tresse-of4"), _r("OF-2", "Kapitänleutnant", "m-of2", "m-tresse-of2"),
         _r("OF-1", "Oberleutnant zur See", "m-of1o", "m-tresse-of1o"), _r("OF-1", "Leutnant zur See", "m-of1", "m-tresse-of1"),
         _r("OR-9", "Stabsoberbootsmann", "m-or9o"), _r("OR-9", "Stabsbootsmann", "m-or9"), _r("OR-8", "Oberbootsmann", "m-or8"),
         _r("OR-7", "Bootsmann", "m-or7"), _r("OR-6", "Obermaat", "m-or6"), _r("OR-5", "Maat", "m-or5"),
         _r("OR-4", "Matrosenoberstabsgefreiter", "m-or4o"), _r("OR-4", "Matrosenstabsgefreiter", "m-or4"),
         _r("OR-3", "Matrosenhauptgefreiter", "m-or3"), _r("OR-2", "Matrosenobergefreiter", "m-or2"),
         _r("OR-1", "Matrosengefreiter", "m-or1o"), _r("OR-1", "Matrose", "m-or1")]},
    {"id": "krs", "name": "Kaiserliches Reichssicherheitsamt", "kurz": "KRS", "art": "militaer", "gruppen": GRUPPEN_MIL,
     "text": "Der reichsweite Nachrichten- und Sicherheitsdienst führt die Dienstgrade des Heeres; seine Abzeichen sind schwarz unterlegt.",
     "kragen": [("krs-kragen-of10", "OF-10", "Generalfeldmarschall"), ("krs-kragen-of9", "OF-9 bis OF-6", "Generalität"),
                ("krs-kragen-of5", "OF-5 bis OR-1", "Offiziere, Unteroffiziere und Mannschaften")],
     "raenge": [_r(s, n, "krs-" + k) for s, n, k in _HEER_NAMEN]},
    {"id": "polizei", "name": "Kaiserliche Polizeibehörde", "kurz": "Polizei", "art": "vollzug", "gruppen": GRUPPEN_ZIVIL,
     "text": "Die Polizei wahrt im gesamten Reichsgebiet die öffentliche Sicherheit und Ordnung. Ihre Abzeichen sind polizeiblau, "
             "Zulagenstufen tragen ein zusätzliches Abzeichen.",
     "kragen": [("pol-kragen", "Alle Dienstgrade", "Einheitlicher Kragenspiegel")],
     "raenge": [
         _r("OF-9", "Leitender Polizeidirektor", "pol-of9"), _r("OF-8", "Polizeidirektor", "pol-of8"), _r("OF-7", "Polizeioberrat", "pol-of7"),
         _r("OF-6", "Polizeirat", "pol-of6"), _r("OF-5", "Erster Polizeihauptkommissar", "pol-of5", zusatz=MZ),
         _r("OF-4", "Erster Polizeihauptkommissar", "pol-of4"), _r("OF-3", "Polizeihauptkommissar", "pol-of3", zusatz=MZ),
         _r("OF-2", "Polizeihauptkommissar", "pol-of2"), _r("OF-1", "Polizeioberkommissar", "pol-of1o"), _r("OF-1", "Polizeikommissar", "pol-of1"),
         _r("OR-8", "Polizeihauptmeister", "pol-or8", zusatz=MZ), _r("OR-7", "Polizeihauptmeister", "pol-or7"),
         _r("OR-6", "Polizeiobermeister", "pol-or6"), _r("OR-5", "Polizeimeister", "pol-or5"),
         _r("OR-4", "Erster Polizeihauptwachtmeister", "pol-or4", zusatz=MZ), _r("OR-3", "Erster Polizeihauptwachtmeister", "pol-or3"),
         _r("OR-2", "Polizeihauptwachtmeister", "pol-or2"), _r("OR-1", "Polizeioberwachtmeister", "pol-or1o"), _r("OR-1", "Polizeiwachtmeister", "pol-or1")]},
    {"id": "zoll", "name": "Kaiserliche Zollverwaltung", "kurz": "Zoll", "art": "vollzug", "gruppen": GRUPPEN_ZIVIL,
     "text": "Die Zollverwaltung überwacht die Grenzen und den Warenverkehr des Reiches. Ihre Abzeichen sind zollgrün; der höhere Dienst "
             "führt die Amtsbezeichnungen der Reichsverwaltung.",
     "kragen": [("zoll-kragen", "Alle Dienstgrade", "Einheitlicher Kragenspiegel")],
     "raenge": [
         _r("OF-9", "Leitender Regierungsdirektor", "zoll-of9"), _r("OF-8", "Regierungsdirektor", "zoll-of8"), _r("OF-7", "Oberregierungsrat", "zoll-of7"),
         _r("OF-6", "Regierungsrat", "zoll-of6"), _r("OF-5", "Zolloberamtsrat", "zoll-of5", zusatz=MZ), _r("OF-4", "Zolloberamtsrat", "zoll-of4"),
         _r("OF-3", "Zollamtsrat", "zoll-of3"), _r("OF-2", "Zollamtmann", "zoll-of2"), _r("OF-1", "Zolloberinspektor", "zoll-of1o"),
         _r("OF-1", "Zollinspektor", "zoll-of1"), _r("OR-9", "Zollamtsinspektor", "zoll-or9", zusatz=MZ), _r("OR-8", "Zollamtsinspektor", "zoll-or8"),
         _r("OR-7", "Zollhauptsekretär", "zoll-or7"), _r("OR-6", "Zollobersekretär", "zoll-or6"), _r("OR-5", "Zollsekretär", "zoll-or5"),
         _r("OR-4", "Erster Zollhauptwachtmeister", "zoll-or4", zusatz=MZ), _r("OR-3", "Erster Zollhauptwachtmeister", "zoll-or3"),
         _r("OR-2", "Zollhauptwachtmeister", "zoll-or2"), _r("OR-1", "Zolloberwachtmeister", "zoll-or1o"), _r("OR-1", "Zollwachtmeister", "zoll-or1")]},
    {"id": "kks", "name": "Kaiserlicher Katastrophenschutz", "kurz": "KKS", "art": "vollzug", "gruppen": GRUPPEN_ZIVIL,
     "text": "Der Katastrophenschutz hilft bei Unglücken, Bränden und Notlagen im ganzen Reich. Seine Farbe ist Signalorange.",
     "kragen": [("kks-kragen", "Alle Dienstgrade", "Einheitlicher Kragenspiegel")],
     "raenge": [
         _r("OF-9", "Leitender Schutzdirektor", "kks-of9"), _r("OF-8", "Schutzdirektor", "kks-of8"), _r("OF-7", "Oberschutzrat", "kks-of7"),
         _r("OF-6", "Schutzrat", "kks-of6"), _r("OF-4", "Schutzoberamtsrat", "kks-of4"), _r("OF-3", "Schutzamtsrat", "kks-of3"),
         _r("OF-2", "Schutzamtmann", "kks-of2"), _r("OF-1", "Schutzoberinspektor", "kks-of1o"), _r("OF-1", "Schutzinspektor", "kks-of1"),
         _r("OR-8", "Hauptschutzmeister", "kks-or8", zusatz=MZ), _r("OR-7", "Hauptschutzmeister Gf.", "kks-or7"),
         _r("OR-6", "Oberschutzmeister Gf.", "kks-or6"), _r("OR-5", "Schutzmeister Gf.", "kks-or5"), _r("OR-4", "Hauptschutzmeister", "kks-or4"),
         _r("OR-3", "Oberschutzmeister", "kks-or3"), _r("OR-2", "Schutzmeister", "kks-or2"), _r("OR-1", "Oberschutzmann", "kks-or1o"),
         _r("OR-1", "Schutzmann", "kks-or1")]},
]

# Gesamtübersicht: Spalten = Institutionen + Reichsverwaltung (Beamtenlaufbahn, Stufen wie in der Rangübersicht der Reichsregierung)
STUFEN = ["OF-10", "OF-9", "OF-8", "OF-7", "OF-6", "OF-5", "OF-4", "OF-3", "OF-2", "OF-1",
          "OR-9", "OR-8", "OR-7", "OR-6", "OR-5", "OR-4", "OR-3", "OR-2", "OR-1"]


def reichsverwaltung():
    """Stufe → Amtsbezeichnungen der Reichsämter (letzte Spalte von RB.RANG_LAUFBAHNEN)."""
    aus = {}
    for _lb, zeilen in RB.RANG_LAUFBAHNEN:
        for stufe, spalten in zeilen:
            namen = [n for n in spalten[-1] if not n.startswith("mZ:")]
            if namen:
                aus[stufe] = namen
    return aus
