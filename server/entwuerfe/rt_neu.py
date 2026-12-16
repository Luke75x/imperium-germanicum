# ---------------------------------------------------------------- Seiten (Stil des Schatz- und Währungsamts: amt.rahmen mit Portal)

import amt

for _n, _d in {
    "calendar": '<path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/>',
    "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "archive": '<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h14a2 2 0 0 0 0-2"/><path d="M10 12h4"/>',
    "vote": '<path d="m9 12 2 2 4-4"/><path d="M5 7c0-1.1.9-2 2-2h10a2 2 0 0 1 2 2v12H5Z"/><path d="M22 19H2"/>',
    "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "inbox": '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "landmark": '<path d="M3 22h18"/><path d="M6 18v-7"/><path d="M10 18v-7"/><path d="M14 18v-7"/><path d="M18 18v-7"/><path d="m12 2 9 5H3Z"/><path d="M3 7h18v2H3z"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "layout-grid": '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
}.items():
    amt.ICONS.setdefault(_n, _d)

STIL = """<style>
.rt-badge{display:inline-flex}
.status.rt-ok{color:var(--ok)}.status.rt-nein{color:var(--rot)}
.status.rt-aktiv{background:var(--ink);color:#fff;border-color:var(--ink)}
.rt-lauf{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:10px 0 4px;font-size:13px;color:var(--grau)}
.rt-lauf span{padding:3px 12px;border:1px solid var(--linie);border-radius:999px;background:#fff}
.rt-lauf span.da{background:var(--ink);color:#fff;border-color:var(--ink);font-weight:600}
.rt-lauf span.vorbei{color:var(--ink);border-color:var(--ink)}
.rt-lauf i{font-style:normal}
.rt-schritt{display:flex;gap:10px;align-items:center;margin:28px 0 8px;padding-top:4px;border-top:2px solid var(--ink)}
.rt-schritt>span{flex:none;width:26px;height:26px;border-radius:50%;background:var(--ink);color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:700}
.rt-schritt h2{margin:10px 0 0;padding:0;border:0}
.rt-top{list-style:none;margin:8px 0;padding:0;counter-reset:top;display:grid;gap:10px}
.rt-top li{counter-increment:top;display:grid;grid-template-columns:2em 1fr auto;gap:2px 10px;align-items:start;border:1px solid var(--linie);border-radius:12px;padding:12px 16px;background:#fff}
.rt-top li::before{content:counter(top);font-size:20px;font-weight:650;color:var(--grau);grid-row:span 2}
.rt-top .titel{font-weight:600}
.rt-top .zahlen{grid-column:2/4;color:var(--grau);font-size:13.5px}
.rt-top .werkzeug{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.rt-top .werkzeug form{margin:0}
.rt-text{white-space:pre-line}
.rt-karte-text{margin:8px 0 0;font-size:14px;color:var(--grau)}
.sa-karte h3{margin:2px 0 6px;font-size:16px}
.rt-inline{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0}
.rt-inline select{max-width:100%}
.rt-leiste{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.rt-leiste form{margin:0}
table.liste textarea{min-height:44px;width:100%}
.rt-verhalten td:nth-child(n+2),.rt-verhalten th:nth-child(n+2){text-align:center}
@media (max-width:700px){.rt-top li{grid-template-columns:1.6em 1fr}.rt-top .werkzeug{grid-column:2;justify-content:flex-start}
.rt-top .werkzeug .btn,.rt-inline .btn,.rt-leiste .btn{min-height:44px}.rt-inline select,.rt-inline{width:100%}.rt-inline select{flex:1 1 12em}}
</style>"""


def _ic(name):
    return amt.ic(name)


def _tabelle(kopf, zeilen, leer="Keine Einträge.", klasse="liste"):
    if not zeilen:
        return f'<p class="az">{esc(leer)}</p>'

    def beschriften(zeile):   # jede Zelle bekommt ihre Spaltenüberschrift (gestapelte Darstellung am Handy)
        i = iter(kopf)
        return re.sub(r"<td>", lambda m: f'<td data-l="{esc(re.sub("<[^>]+>", "", next(i, "")))}">', zeile)
    return (f'<table class="{klasse}"><thead><tr>' + "".join(f"<th>{k}</th>" for k in kopf)
            + "</tr></thead><tbody>" + "".join(f"<tr>{beschriften(z)}</tr>" for z in zeilen) + "</tbody></table>")


def _td(*zellen):
    return "".join(f"<td>{z}</td>" for z in zellen)


def _panel(titel, inhalt, offen=False):
    return f'<details class="sa-auf"{" open" if offen else ""}><summary>{titel}</summary><div>{inhalt}</div></details>'


def _badge(text, art=""):
    return f'<span class="status rt-{art}">{esc(text)}</span>' if art else f'<span class="status">{esc(text)}</span>'


def _antrag_badge(status):
    return _badge(ANTRAG_STATUS[status], {"angenommen": "ok", "abgelehnt": "nein", "tagesordnung": "aktiv"}.get(status, ""))


def _sitzung_badge(status):
    return _badge(SITZUNG_STATUS[status], {"laeuft": "aktiv", "beendet": "ok", "abgesagt": "nein"}.get(status, ""))


def _ergebnis_badge(e):
    return _badge(_ergebnis_text(e).replace("Antrag ", "").capitalize() if e else "Offen", {"angenommen": "ok", "abgelehnt": "nein"}.get(e, ""))


def _schritt(nr, titel):
    return f'<div class="rt-schritt"><span>{nr}</span><h2>{esc(titel)}</h2></div>'


def _kennzahlen(paare):
    return '<div class="kennzahlen">' + "".join(f'<a href="{u}" style="text-decoration:none;color:inherit"><div><b>{z}</b>{esc(t)}</div></a>' for z, t, u in paare) + "</div>"


def _todo(eintraege):
    """Handlungsbedarf: [(warnung, Text, Zusatz)] – wie die Aufgabenliste der Schatzamt-Startseite."""
    if not eintraege:
        return '<div class="sa-todo"><div>' + _ic("check") + '<span><b>Nichts offen.</b><span class="az">Es gibt zurzeit nichts zu tun.</span></span></div></div>'
    return '<div class="sa-todo">' + "".join(
        f'<div class="{"warn" if w else ""}">{_ic("alert" if w else "clock")}<span><b>{t}</b><span class="az">{z}</span></span></div>' for w, t, z in eintraege) + "</div>"


def _form(request, aktion, inhalt, klasse="rt-inline"):
    return (f'<form method="post" action="{_basis(request)}{aktion}" class="{klasse}">'
            f'<input type="hidden" name="csrf" value="{esc(request["csrf"])}">{inhalt}</form>')


def _top_liste(con, request, sid, werkzeug=False):
    """Tagesordnung einer Sitzung als nummerierte Liste (werkzeug: Knöpfe für das Präsidium)."""
    basis = _basis(request)
    punkte = []
    for t in con.execute("""SELECT t.*, a.titel, a.einreicher_name FROM reichstag_tagesordnung t JOIN reichstag_antraege a ON a.id = t.antrag_id
                            WHERE t.sitzung_id = ? ORDER BY t.position""", (sid,)):
        z = _zaehlen(con, sid, t["antrag_id"])
        zahlen = (f'{z["ja"]} Ja · {z["nein"]} Nein · {z["enthaltung"]} Enthaltung · {z["abwesend"]} abwesend'
                  if t["ergebnis"] else f'Antrag Nr. {t["antrag_id"]} · eingereicht von {esc(t["einreicher_name"])}')
        knoepfe = ""
        if werkzeug and not t["ergebnis"]:
            knoepfe = "".join(_form(request, "tagesordnung", f'<input type="hidden" name="sitzung" value="{sid}"><input type="hidden" name="antrag" value="{t["antrag_id"]}">'
                                    f'<button class="btn zweit" name="aktion" value="{w}" title="{b}">{s}</button>')
                              for w, b, s in (("hoch", "Nach oben", "↑"), ("runter", "Nach unten", "↓"), ("weg", "Von der Tagesordnung entfernen", "Entfernen")))
        punkte.append(f'<li><div class="titel"><a href="{basis}antrag/{t["antrag_id"]}/">{esc(t["titel"])}</a> {_ergebnis_badge(t["ergebnis"]) if t["ergebnis"] else ""}</div>'
                      f'<div class="werkzeug">{knoepfe}</div><div class="zahlen">{zahlen}</div></li>')
    return f'<ol class="rt-top">{"".join(punkte)}</ol>' if punkte else '<p class="az">Noch keine Anträge auf der Tagesordnung.</p>'


def _sitzung_form(request):
    return _form(request, "sitzung-anlegen", """
<div class="felder">
<div class="feld"><label for="titel">Titel</label><input type="text" id="titel" name="titel" maxlength="100" value="Ordentliche Sitzung" required></div>
<div class="feld"><label for="termin">Termin (deutsche Zeit)</label><input type="datetime-local" id="termin" name="termin" required></div>
<div class="feld"><label for="ort">Ort</label><input type="text" id="ort" name="ort" maxlength="100" value="🏯｜Plenarsaal"></div>
<div class="feld breit"><label for="bem">Bemerkung (optional)</label><textarea id="bem" name="bemerkung" maxlength="1000" rows="3"></textarea></div></div>
<div class="formular-fuss"><button class="btn" type="submit">Sitzung ankündigen</button></div>
<p class="az">Die Ankündigung erscheint im Discord-Kanal der Anträge und benachrichtigt Landesherren und Abgeordnete.</p>""", "formular")


def _zuweisen(request, antrag_id, kommende):
    ziele = "".join(f'<option value="{s["id"]}">{s["nummer"]}. Sitzung ({_zeit(s["termin"], False)})</option>' for s in kommende)
    return _form(request, "tagesordnung", f'<input type="hidden" name="antrag" value="{antrag_id}"><input type="hidden" name="aktion" value="hinzu">'
                 f'<select name="sitzung" aria-label="Sitzung">{ziele}</select><button class="btn zweit">Auf die Tagesordnung</button>')


MITGLIEDS_HINWEIS = "Die internen Sitzungen stehen den Mitgliedern des Reichstags offen (Abgeordnete, Landesherren, Präsidium)."

LOGO = ("reichsbehoerden", "Der Reichstag")


def _portal(request, k, aktiv):
    con, b = request.app["db"], _basis(request)
    haupt = [("rt-start", "layout-grid", "Übersicht", ""), ("rt-sitzungen", "calendar", "Sitzungen", "sitzungen/"),
             ("rt-antraege", "file-text", "Anträge", "antraege/"), ("rt-verhalten", "users", "Abstimmungsverhalten", "abstimmungsverhalten/")]
    gruppen = [("Reichstag", haupt + [("rt-archiv", "archive", "Archiv", "archiv/")])]
    if ist_praesidium(k):
        laufend = con.execute("SELECT id FROM reichstag_sitzungen WHERE status = 'laeuft' ORDER BY termin LIMIT 1").fetchone()
        eingang = con.execute("SELECT COUNT(*) FROM reichstag_antraege WHERE status = 'eingebracht'").fetchone()[0]
        pr = [("rt-neu", "plus", "Sitzung ankündigen", "sitzungen/#neu"),
              ("rt-eingang", "inbox", "Antragseingang" + (f" ({eingang})" if eingang else ""), "antraege/?status=eingebracht")]
        if laufend:
            pr.insert(0, ("rt-leitung", "vote", "Sitzungsleitung (läuft)", f"sitzung/{laufend['id']}/"))
        gruppen.append(("Präsidium", pr))
    weiter = []
    if k["mitglied"]:
        weiter.append(("post", "mail", "Postfach", amt.BASIS + "postfach/"))
    weiter += [("rt-info", "landmark", "Der Reichstag (Website)", "/informationen/der-reichstag/"), ("profil", "users", "Mein Profil", "/profil/")]
    gruppen.append(("Weiteres", weiter))
    return {"basis": b, "gruppen": gruppen, "haupt": haupt, "logo": LOGO, "name": "Reichstag"}


def _rahmen(request, titel, eyebrow, inhalt, aktiv="rt-start", brot=(), lead="", icon="landmark"):
    """aktiv: Schlüssel in der Seitenleiste (rt-…); brot: [(Text, Adresse)] zwischen „Reichstag“ und der Seite."""
    k, basis = request["konto"], _basis(request)
    portal = _portal(request, k, aktiv)
    krumen = [f'<a href="{basis}">Reichstag</a>'] + [f'<a href="{u}">{esc(t)}</a>' for t, u in brot]
    if aktiv != "rt-start" or brot:
        krumen.append(f'<span aria-current="page">{esc(titel)}</span>')
    kopf = ('<nav class="sa-krumen" aria-label="Pfad">' + " › ".join(krumen) + "</nav>") if len(krumen) > 1 else ""
    kopf += f'<h1>{_ic(icon)}{esc(titel)}</h1><p class="az">{esc(eyebrow)}{(" · " + esc(lead)) if lead else ""}</p>'
    meldung = {"ok": '<div class="hinweis" role="status">Gespeichert.</div>',
               "fehler": '<div class="hinweis fehler" role="status">Das ging nicht: ' + esc(request.query.get("t", "ungültige Eingabe")) + "</div>"
               }.get(request.query.get("m"), "")
    return web.Response(text=amt.rahmen(titel, aktiv, '<meta name="robots" content="noindex">' + STIL + kopf + meldung + inhalt, k, request["csrf"], portal=portal),
                        content_type="text/html", headers={"Cache-Control": "no-store"})


def _sitzung_karte(con, request, s):
    basis = _basis(request)
    return (f'<div class="sa-karte"><small>{_sitzung_badge(s["status"])}</small><h3><a href="{basis}sitzung/{s["id"]}/">{s["nummer"]}. Sitzung – {esc(s["titel"])}</a></h3>'
            + werte_html([("Termin", _zeit(s["termin"]))] + ([("Ort", esc(s["ort"]))] if s["ort"] else []))
            + (f'<p class="rt-karte-text">{esc(s["bemerkung"])}</p>' if s["bemerkung"] else "")
            + _top_liste(con, request, s["id"]) + f'<div class="sa-aktionen"><a class="btn zweit" href="{basis}sitzung/{s["id"]}/">Zur Sitzung</a></div></div>')


def werte_html(paare):
    return '<dl class="sa-werte">' + "".join(f"<dt>{esc(t)}</dt><dd>{v}</dd>" for t, v in paare) + "</dl>"


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def uebersicht(request):
    con, basis, k = request.app["db"], _basis(request), request["konto"]
    praes = ist_praesidium(k)
    kommende = con.execute("SELECT * FROM reichstag_sitzungen WHERE status IN ('angekuendigt', 'laeuft') ORDER BY termin").fetchall()
    offene = con.execute("SELECT * FROM reichstag_antraege WHERE status = 'eingebracht' ORDER BY id").fetchall()
    beendet = con.execute("SELECT COUNT(*) FROM reichstag_sitzungen WHERE status = 'beendet'").fetchone()[0]
    angenommen = con.execute("SELECT COUNT(*) FROM reichstag_antraege WHERE status = 'angenommen'").fetchone()[0]
    inhalt = _kennzahlen([(len(kommende), "kommende Sitzungen", basis + "sitzungen/"), (len(offene), "Anträge im Eingang", basis + "antraege/?status=eingebracht"),
                          (beendet, "beendete Sitzungen", basis + "archiv/"), (angenommen, "angenommene Anträge", basis + "antraege/?status=angenommen")])
    # Handlungsbedarf
    todo = []
    for s in kommende:
        n = con.execute("SELECT COUNT(*) FROM reichstag_tagesordnung WHERE sitzung_id = ?", (s["id"],)).fetchone()[0]
        offen_top = con.execute("SELECT COUNT(*) FROM reichstag_tagesordnung WHERE sitzung_id = ? AND ergebnis IS NULL", (s["id"],)).fetchone()[0]
        link = f'<a href="{basis}sitzung/{s["id"]}/">{s["nummer"]}. Sitzung</a>'
        if s["status"] == "laeuft":
            todo.append((praes, f"{link} läuft" + (f" – {offen_top} Abstimmung(en) offen" if offen_top else ""),
                         "Abstimmungen erfassen und die Sitzung beenden." if praes else "Das Präsidium erfasst die Abstimmungen."))
        elif praes and not n:
            todo.append((True, f"{link} hat noch keine Tagesordnung", f"Termin {_zeit(s['termin'])} – Anträge zuweisen."))
        else:
            todo.append((False, f"{link} am {_zeit(s['termin'])}", f"{n} Tagesordnungspunkt(e)."))
    if praes and offene and kommende:
        todo.append((True, f'<a href="{basis}antraege/?status=eingebracht">{len(offene)} Antrag/Anträge im Eingang</a>', "Noch keiner Tagesordnung zugewiesen."))
    if praes and not kommende:
        todo.append((True, "Keine Sitzung angekündigt", f'<a href="{basis}sitzungen/#neu">Neue Sitzung ankündigen</a>'))
    inhalt += "<h2>Aktuell</h2>" + _todo(todo)
    if kommende:
        inhalt += "<h2>Nächste Sitzung</h2>" + f'<div class="sa-karten">{_sitzung_karte(con, request, kommende[0])}</div>'
    zeilen = [_td(f'<a href="{basis}antrag/{a["id"]}/"><strong>Nr. {a["id"]}</strong> {esc(a["titel"])}</a>', esc(a["einreicher_name"]), _zeit(a["erstellt"], False),
                  _zuweisen(request, a["id"], kommende) if (praes and kommende) else "") for a in offene]
    inhalt += ("<h2>Antragseingang</h2>" + _tabelle(["Antrag", "Eingereicht von", "Eingang", "Tagesordnung" if praes else ""], zeilen, "Es liegen keine unbehandelten Anträge vor.")
               + '<p class="az">Anträge reichen Abgeordnete im Discord mit dem Befehl <code>/antrag</code> ein.</p>')
    inhalt += ('<div class="sa-erkl"><b>So läuft eine Sitzung ab</b><ol><li>Anträge gehen per <code>/antrag</code> im Eingang ein.</li>'
               '<li>Das Präsidium kündigt eine Sitzung an und setzt Anträge auf die Tagesordnung.</li>'
               '<li>Das Präsidium eröffnet die Sitzung, erfasst je Antrag die Stimmen und macht Notizen.</li>'
               '<li>Beim Beenden wird das Ergebnis im Kanal der Beschlüsse verkündet; die Sitzung wandert ins Archiv.</li></ol></div>')
    return _rahmen(request, "Reichstag", "Interne Sitzungen für Mitglieder des Reichstages", inhalt, aktiv="rt-start", brot=(),
                   lead="Sitzungen, Anträge und Abstimmungen")


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def sitzungen_seite(request):
    con, basis, k = request.app["db"], _basis(request), request["konto"]
    kommende = con.execute("SELECT * FROM reichstag_sitzungen WHERE status IN ('angekuendigt', 'laeuft') ORDER BY termin").fetchall()
    inhalt = "<h2>Kommende Sitzungen</h2>"
    inhalt += (f'<div class="sa-karten">{"".join(_sitzung_karte(con, request, s) for s in kommende)}</div>' if kommende
               else '<p class="az">Zurzeit ist keine Sitzung angekündigt.</p>')
    if ist_praesidium(k):
        inhalt += f'<div id="neu">{_panel("Neue Sitzung ankündigen", _sitzung_form(request), offen=not kommende)}</div>'
    vergangene = [_td(f'<a href="{basis}sitzung/{s["id"]}/"><strong>{s["nummer"]}. Sitzung</strong></a> {esc(s["titel"])}', _zeit(s["termin"], False), _sitzung_badge(s["status"]))
                  for s in con.execute("SELECT * FROM reichstag_sitzungen WHERE status IN ('beendet', 'abgesagt') ORDER BY termin DESC LIMIT 10")]
    inhalt += "<h2>Zuletzt</h2>" + _tabelle(["Sitzung", "Datum", "Stand"], vergangene, "Noch keine Sitzung beendet.") + f'<p class="az"><a href="{basis}archiv/">Zum Archiv</a></p>'
    return _rahmen(request, "Sitzungen", "Reichstag", inhalt, aktiv="rt-sitzungen", icon="calendar")


FILTER = (("", "Alle"), ("eingebracht", "Im Eingang"), ("tagesordnung", "Auf der Tagesordnung"), ("angenommen", "Angenommen"), ("abgelehnt", "Abgelehnt"), ("zurueckgezogen", "Zurückgezogen"))


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def antraege_seite(request):
    con, basis, k = request.app["db"], _basis(request), request["konto"]
    wahl = request.query.get("status", "")
    wahl = wahl if wahl in ANTRAG_STATUS else ""
    kommende = con.execute("SELECT * FROM reichstag_sitzungen WHERE status IN ('angekuendigt', 'laeuft') ORDER BY termin").fetchall()
    zahl = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) n FROM reichstag_antraege GROUP BY status")}
    filt = "".join(f'<a href="{basis}antraege/' + (f"?status={w}" if w else "") + '"' + (' class="aktiv" aria-current="page"' if w == wahl else "")
                   + f">{b}{(' (' + str(zahl.get(w, 0)) + ')') if w else ''}</a>" for w, b in FILTER)
    zeilen = []
    for a in con.execute("SELECT * FROM reichstag_antraege " + ("WHERE status = ? " if wahl else "") + "ORDER BY id DESC", (wahl,) if wahl else ()):
        zuw = _zuweisen(request, a["id"], kommende) if (ist_praesidium(k) and a["status"] == "eingebracht" and kommende) else ""
        zeilen.append(_td(f'<a href="{basis}antrag/{a["id"]}/"><strong>Nr. {a["id"]}</strong> {esc(a["titel"])}</a>', esc(a["einreicher_name"]),
                          _zeit(a["erstellt"], False), _antrag_badge(a["status"]) + (f"<br>{zuw}" if zuw else "")))
    inhalt = (f'<div class="reiter">{filt}</div>' + _tabelle(["Antrag", "Eingereicht von", "Eingang", "Stand"], zeilen, "Keine Anträge in dieser Ansicht.")
              + '<p class="az">Anträge reichen Abgeordnete im Discord mit dem Befehl <code>/antrag</code> ein.</p>')
    return _rahmen(request, "Anträge", "Reichstag", inhalt, aktiv="rt-antraege", icon="file-text")


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def antrag_seite(request):
    con, basis = request.app["db"], _basis(request)
    a = con.execute("SELECT * FROM reichstag_antraege WHERE id = ?", (request.match_info["id"],)).fetchone() if request.match_info["id"].isdigit() else None
    if not a:
        raise web.HTTPNotFound()
    inhalt = (f'<p>{_antrag_badge(a["status"])}</p>' + werte_html([("Eingereicht von", esc(a["einreicher_name"])), ("Eingang", _zeit(a["erstellt"]))])
              + '<h2>Antragstext</h2><div class="rt-text">' + esc(a["text"]) + "</div>"
              + (f'<h2>Begründung</h2><div class="rt-text">{esc(a["begruendung"])}</div>' if a["begruendung"] else ""))
    zeilen = []
    for t in con.execute("""SELECT t.*, s.nummer, s.termin FROM reichstag_tagesordnung t JOIN reichstag_sitzungen s ON s.id = t.sitzung_id
                            WHERE t.antrag_id = ? ORDER BY s.termin""", (a["id"],)):
        z = _zaehlen(con, t["sitzung_id"], a["id"])
        zeilen.append(_td(f'<a href="{basis}sitzung/{t["sitzung_id"]}/">{t["nummer"]}. Sitzung</a>', _zeit(t["termin"], False),
                          f'{z["ja"]} Ja · {z["nein"]} Nein · {z["enthaltung"]} Enth. · {z["abwesend"]} abw.' if t["ergebnis"] else "–", _ergebnis_badge(t["ergebnis"])))
    inhalt += "<h2>Verlauf</h2>" + _tabelle(["Sitzung", "Datum", "Abstimmung", "Ergebnis"], zeilen, "Der Antrag wurde noch keiner Sitzung zugeordnet.")
    return _rahmen(request, f"Antrag Nr. {a['id']}: {a['titel']}", "Antrag", inhalt, aktiv="rt-antraege", brot=[("Anträge", basis + "antraege/")], icon="file-text")


async def _abgeordnete(request):
    """Stimmberechtigte (Mitglieder mit einer Reichstags-Rolle), nach Namen sortiert."""
    return sorted((m for m in await request.app["discord"].mitglieder() if ROLLEN_MITGLIED & set(m["rollen"])), key=lambda m: m["name"].lower())


LAUF = (("angekuendigt", "Angekündigt"), ("laeuft", "Läuft"), ("beendet", "Beendet"))


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def sitzung_seite(request):
    con, basis, k = request.app["db"], _basis(request), request["konto"]
    sid = request.match_info["id"]
    s = con.execute("SELECT * FROM reichstag_sitzungen WHERE id = ?", (sid,)).fetchone() if sid.isdigit() else None
    if not s:
        raise web.HTTPNotFound()
    praes = ist_praesidium(k)
    offen = s["status"] in ("angekuendigt", "laeuft")
    top = con.execute("SELECT * FROM reichstag_tagesordnung WHERE sitzung_id = ? ORDER BY position", (s["id"],)).fetchall()
    titel = {a["id"]: a["titel"] for a in con.execute("SELECT id, titel FROM reichstag_antraege")}

    # Kopf: Stand, Termin, Ablauf
    pos = [w for w, _ in LAUF].index(s["status"]) if s["status"] in dict(LAUF) else -1
    if s["status"] == "abgesagt":
        lauf = f'<div class="rt-lauf"><span class="da">{_sitzung_badge("abgesagt").replace("status ", "", 1) and "Abgesagt"}</span></div>'
    else:
        lauf = '<div class="rt-lauf">' + "<i>→</i>".join(f'<span class="{"da" if i == pos else "vorbei" if i < pos else ""}">{b}</span>' for i, (_, b) in enumerate(LAUF)) + "</div>"
    inhalt = lauf + werte_html([("Termin", _zeit(s["termin"]))] + ([("Ort", esc(s["ort"]))] if s["ort"] else []))
    if s["bemerkung"]:
        inhalt += f'<p class="rt-text">{esc(s["bemerkung"])}</p>'

    n = 1
    # Sitzungsleitung
    if praes and offen:
        knoepfe = ""
        if s["status"] == "angekuendigt":
            knoepfe += '<button class="btn" name="aktion" value="eroeffnen">Sitzung eröffnen</button>'
        if s["status"] == "laeuft":
            knoepfe += '<button class="btn" name="aktion" value="beenden">Sitzung beenden und Ergebnis verkünden</button>'
        knoepfe += '<button class="btn zweit gefahr" name="aktion" value="absagen">Sitzung absagen</button>'
        inhalt += _schritt(n, "Sitzungsleitung") + '<div class="rt-leiste">' + _form(request, f"sitzung/{s['id']}/aktion", knoepfe) + "</div>"
        n += 1

    # Tagesordnung
    inhalt += _schritt(n, "Tagesordnung") + _top_liste(con, request, s["id"], werkzeug=praes and offen)
    n += 1
    if praes and offen:
        frei = con.execute("SELECT id, titel FROM reichstag_antraege WHERE status = 'eingebracht' ORDER BY id").fetchall()
        if frei:
            inhalt += _panel("Antrag zur Tagesordnung hinzufügen", _form(
                request, "tagesordnung", f'<input type="hidden" name="sitzung" value="{s["id"]}"><input type="hidden" name="aktion" value="hinzu">'
                '<select name="antrag" aria-label="Antrag">' + "".join(f'<option value="{a["id"]}">Nr. {a["id"]} – {esc(a["titel"][:80])}</option>' for a in frei)
                + '</select><button class="btn zweit">Hinzufügen</button>'))

    # Abstimmungen erfassen
    if praes and s["status"] == "laeuft":
        voters = await _abgeordnete(request)
        panels = ""
        for t in top:
            if t["ergebnis"]:
                continue
            zeilen = "".join(f'<tr><td data-l="Abgeordnete/r">{esc(m["name"])}</td><td data-l="Stimme"><select name="s_{m["id"]}" aria-label="Stimme von {esc(m["name"])}"><option value="">–</option>'
                             + "".join(f'<option value="{w}">{b}</option>' for w, b in STIMMEN.items()) + "</select></td></tr>" for m in voters)
            aid = t["antrag_id"]
            panels += _panel(f'Abstimmung: {esc(titel[aid])}', _form(
                request, "abstimmung", f'<input type="hidden" name="sitzung" value="{s["id"]}"><input type="hidden" name="antrag" value="{aid}">'
                f'<table class="liste"><thead><tr><th>Abgeordnete/r</th><th>Stimme</th></tr></thead><tbody>{zeilen}</tbody></table>'
                f'<div class="feld" style="margin:12px 0"><label for="erg-{aid}">Ergebnis</label><select id="erg-{aid}" name="ergebnis">'
                '<option value="auto">Nach den Stimmen (mehr Ja als Nein = angenommen)</option><option value="vertagt">Vertagt</option>'
                '<option value="zurueckgezogen">Antrag zurückgezogen</option></select></div>'
                '<button class="btn" type="submit">Abstimmung speichern</button>', "formular"), offen=len(top) == 1)
        if panels:
            inhalt += _schritt(n, "Abstimmungen erfassen") + panels
            n += 1

    # Notizen des Präsidiums
    if praes and top:
        voters = await _abgeordnete(request)
        panels = ""
        for t in top:
            aid = t["antrag_id"]
            notizen = {r["konto_id"]: r["notiz"] for r in con.execute("SELECT konto_id, notiz FROM reichstag_notizen WHERE sitzung_id = ? AND antrag_id = ?", (s["id"], aid))}
            stm = {r["konto_id"]: r["stimme"] for r in con.execute("SELECT konto_id, stimme FROM reichstag_stimmen WHERE sitzung_id = ? AND antrag_id = ?", (s["id"], aid))}
            personen = {m["id"]: m["name"] for m in voters}
            for r in con.execute("SELECT konto_id, name FROM reichstag_stimmen WHERE sitzung_id = ? AND antrag_id = ?", (s["id"], aid)):
                personen.setdefault(r["konto_id"], r["name"])
            zeilen = "".join(f'<tr><td data-l="Abgeordnete/r">{esc(nm)}</td><td data-l="Stimme">{STIMMEN.get(stm.get(kid), "–")}</td>'
                             f'<td data-l="Notiz"><textarea name="n_{esc(kid)}" rows="2" maxlength="1000" aria-label="Notiz zu {esc(nm)}">{esc(notizen.get(kid, ""))}</textarea></td></tr>'
                             for kid, nm in sorted(personen.items(), key=lambda x: x[1].lower()))
            panels += _panel(f'Notizen: {esc(titel[aid])}', _form(
                request, "notizen", f'<input type="hidden" name="sitzung" value="{s["id"]}"><input type="hidden" name="antrag" value="{aid}">'
                f'<table class="liste"><thead><tr><th>Abgeordnete/r</th><th>Stimme</th><th>Notiz (nur Präsidium)</th></tr></thead><tbody>{zeilen}</tbody></table>'
                '<div class="formular-fuss"><button class="btn" type="submit">Notizen speichern</button></div>', "formular"))
        inhalt += _schritt(n, "Notizen zum Abstimmungsverhalten") + '<p class="az">Diese Notizen sieht nur das Präsidium.</p>' + panels
        n += 1

    # Ergebnis
    fertig = [t for t in top if t["ergebnis"]]
    if fertig:
        stimmen = {(r["antrag_id"], r["konto_id"]): r["stimme"] for r in con.execute("SELECT * FROM reichstag_stimmen WHERE sitzung_id = ?", (s["id"],))}
        namen = {r["konto_id"]: r["name"] for r in con.execute("SELECT DISTINCT konto_id, name FROM reichstag_stimmen WHERE sitzung_id = ?", (s["id"],))}
        kopf = ["Abgeordnete/r"] + [f'Nr. {t["antrag_id"]}' for t in fertig]
        zeilen = [_td(f'<a href="{basis}abgeordnete/{kid}/">{esc(nm)}</a>', *[STIMMEN.get(stimmen.get((t["antrag_id"], kid)), "–") for t in fertig])
                  for kid, nm in sorted(namen.items(), key=lambda x: x[1].lower())]
        inhalt += _schritt(n, "Abstimmungsverhalten dieser Sitzung") + _tabelle(kopf, zeilen)
    return _rahmen(request, f"{s['nummer']}. Sitzung – {s['titel']}", "Sitzung des Reichstages", inhalt, aktiv="rt-leitung" if (praes and s["status"] == "laeuft") else "rt-sitzungen",
                   brot=[("Sitzungen", basis + "sitzungen/")], icon="calendar")


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def archiv(request):
    con, basis = request.app["db"], _basis(request)
    zeilen = []
    for s in con.execute("SELECT * FROM reichstag_sitzungen WHERE status IN ('beendet', 'abgesagt') ORDER BY termin DESC"):
        erg = [f'{esc(r["titel"])}: {_ergebnis_badge(r["ergebnis"])}' for r in con.execute(
            """SELECT a.titel, t.ergebnis FROM reichstag_tagesordnung t JOIN reichstag_antraege a ON a.id = t.antrag_id
               WHERE t.sitzung_id = ? AND t.ergebnis IS NOT NULL ORDER BY t.position""", (s["id"],))]
        zeilen.append(_td(f'<a href="{basis}sitzung/{s["id"]}/"><strong>{s["nummer"]}. Sitzung</strong></a><br>{esc(s["titel"])}', _zeit(s["termin"], False),
                          _badge("Abgesagt", "nein") if s["status"] == "abgesagt" else ("<br>".join(erg) or "keine Anträge behandelt")))
    inhalt = "<h2>Beendete Sitzungen</h2>" + _tabelle(["Sitzung", "Datum", "Behandelte Anträge"], zeilen, "Noch keine Sitzung beendet.")
    antr = [_td(f'<a href="{basis}antrag/{a["id"]}/"><strong>Nr. {a["id"]}</strong> {esc(a["titel"])}</a>', esc(a["einreicher_name"]), _antrag_badge(a["status"]))
            for a in con.execute("SELECT * FROM reichstag_antraege WHERE status IN ('angenommen', 'abgelehnt', 'zurueckgezogen') ORDER BY id DESC")]
    inhalt += "<h2>Entschiedene Anträge</h2>" + _tabelle(["Antrag", "Eingereicht von", "Stand"], antr, "Noch kein Antrag entschieden.")
    inhalt += f'<p><a class="btn zweit" href="{basis}abstimmungsverhalten/">Abstimmungsverhalten der Abgeordneten</a></p>'
    return _rahmen(request, "Archiv", "Reichstag", inhalt, aktiv="rt-archiv", icon="archive")


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def verhalten_seite(request):
    con, basis = request.app["db"], _basis(request)
    zeilen = []
    for r in con.execute("""SELECT konto_id, MAX(name) name, SUM(stimme='ja') ja, SUM(stimme='nein') nein, SUM(stimme='enthaltung') enth,
                                   SUM(stimme='abwesend') abw FROM reichstag_stimmen GROUP BY konto_id ORDER BY name COLLATE NOCASE"""):
        zeilen.append(_td(f'<a href="{basis}abgeordnete/{r["konto_id"]}/">{esc(r["name"])}</a>', str(r["ja"]), str(r["nein"]), str(r["enth"]), str(r["abw"])))
    inhalt = (_tabelle(["Abgeordnete/r", "Ja", "Nein", "Enthaltung", "Abwesend"], zeilen, "Noch keine Abstimmung erfasst.", "liste rt-verhalten")
              + '<p class="az">Gezählt werden alle erfassten Abstimmungen beendeter und laufender Sitzungen.</p>')
    return _rahmen(request, "Abstimmungsverhalten", "Reichstag", inhalt, aktiv="rt-verhalten", icon="users")


@anmeldung.angemeldet(ist_mitglied, MITGLIEDS_HINWEIS)
async def abgeordneter_seite(request):
    con, basis = request.app["db"], _basis(request)
    kid = request.match_info["id"]
    rows = con.execute("""SELECT st.*, s.nummer, s.termin, a.titel, t.ergebnis FROM reichstag_stimmen st
                          JOIN reichstag_sitzungen s ON s.id = st.sitzung_id JOIN reichstag_antraege a ON a.id = st.antrag_id
                          JOIN reichstag_tagesordnung t ON t.sitzung_id = st.sitzung_id AND t.antrag_id = st.antrag_id
                          WHERE st.konto_id = ? ORDER BY s.termin DESC, t.position""", (kid,)).fetchall()
    if not rows:
        raise web.HTTPNotFound()
    praes = ist_praesidium(request["konto"])
    nz = {(r["sitzung_id"], r["antrag_id"]): r["notiz"] for r in con.execute("SELECT * FROM reichstag_notizen WHERE konto_id = ?", (kid,))} if praes else {}
    z = {w: sum(1 for r in rows if r["stimme"] == w) for w in STIMMEN}
    zeilen = [_td(f'<a href="{basis}sitzung/{r["sitzung_id"]}/">{r["nummer"]}. Sitzung</a>', _zeit(r["termin"], False),
                  f'<a href="{basis}antrag/{r["antrag_id"]}/">{esc(r["titel"])}</a>', f'<strong>{STIMMEN[r["stimme"]]}</strong>', _ergebnis_badge(r["ergebnis"]),
                  *([esc(nz.get((r["sitzung_id"], r["antrag_id"]), "")).replace("\n", "<br>")] if praes else []))
              for r in rows]
    eigene = [_td(f'<a href="{basis}antrag/{a["id"]}/">Nr. {a["id"]} {esc(a["titel"])}</a>', _antrag_badge(a["status"]))
              for a in con.execute("SELECT * FROM reichstag_antraege WHERE einreicher_id = ? ORDER BY id DESC", (kid,))]
    inhalt = (_kennzahlen([(z["ja"], "Ja", "#abstimmungen"), (z["nein"], "Nein", "#abstimmungen"), (z["enthaltung"], "Enthaltungen", "#abstimmungen"), (z["abwesend"], "abwesend", "#abstimmungen")])
              + '<h2 id="abstimmungen">Abstimmungen</h2>' + _tabelle(["Sitzung", "Datum", "Antrag", "Stimme", "Ergebnis"] + (["Notiz (Präsidium)"] if praes else []), zeilen)
              + "<h2>Eingereichte Anträge</h2>" + _tabelle(["Antrag", "Stand"], eigene, "Keine Anträge eingereicht."))
    return _rahmen(request, rows[0]["name"], "Abstimmungsverhalten", inhalt, aktiv="rt-verhalten", brot=[("Abstimmungsverhalten", basis + "abstimmungsverhalten/")], icon="users")


