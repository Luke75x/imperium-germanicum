"""Einbürgerungsverfahren seit 10.12.2026: Neuling → Einwanderer → Staatsbürger.

Die Server- und RP-Leitung genehmigt das RP-Konzept (Phase I, OOC) im Ticketkanal des Bots. Danach erledigt die Kaiserliche
Zollverwaltung nur noch die IC-Angelegenheiten. Ihre Checkliste im Ticketkanal hakt sich aus diesem Modul ab:

  1. Bürgerakte ergänzt  – Name (IC), Geburtsdatum (IC), Geschlecht, Auslandsstaat, Teilstaat
  2. Pässe ausgestellt   – gültiger Reisepass und Personalausweis (meldewesen.py, für Einwanderer im Verfahren freigegeben)
  3. Einreisestempel     – Sichtvermerk „Einreise“ in einem Pass der Person (zollwesen.py)
  4. Bankkonto eröffnet  – aktive Bankkarte mit PIN (bankkarte.py, Einführung im Schatzamt)

Schnittstellen für den Bot (nur lokal, Header X-Bot-Token):
  GET  /intern-api/amt/einbuergerung-stand?konto_id=…[&thread_id=…]  → Stand der Checkliste, IC-Name, Fraktionsrolle, Links
  POST /intern-api/amt/protokoll   {thread_id, konto_id, titel, text}  → Verlauf des Ticketkanals beim Schließen
  POST /intern-api/amt/vermerk     {thread_id, konto_id, art, text, beamter_id, beamter_name} → Vorgang in der Einbürgerungsakte
In der Einbürgerungsakte (Amtsseite) zeigt VERFAHREN_ZUSATZ die Checkliste und die gespeicherten Protokolle.
"""
import time

from aiohttp import web

import amt
import bankkarte
import karte
import meldewesen

SEITE = "https://imperiumgermanicum.de"
SCHEMA = """
CREATE TABLE IF NOT EXISTS amt_protokolle (
    id INTEGER PRIMARY KEY AUTOINCREMENT, verfahren_id INTEGER, thread_id TEXT NOT NULL, konto_id TEXT NOT NULL DEFAULT '',
    titel TEXT NOT NULL DEFAULT '', text TEXT NOT NULL, zeit INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS amt_protokolle_v ON amt_protokolle (verfahren_id);
"""
AKTE_FELDER = [("ic_name", "Name (IC)"), ("ic_geburt", "Geburtsdatum (IC)"), ("geschlecht", "Geschlecht"),
               ("herkunft", "Auslandsstaat"), ("fraktion", "Teilstaat")]


def _verfahren(con, konto_id, thread_id=None):
    if thread_id:
        v = con.execute("SELECT * FROM amt_verfahren WHERE thread_id=?", (str(thread_id),)).fetchone()
        if v:
            return v
    return con.execute("SELECT * FROM amt_verfahren WHERE konto_id=? ORDER BY (ergebnis='offen') DESC, id DESC", (str(konto_id),)).fetchone()


def fraktion_rolle(con, fraktion):
    """Discord-Rolle des Teilstaats laut Reichskarte (Feld „fraktion“), sonst ''."""
    if not fraktion:
        return ""
    for s in karte.aktuell(con)["stand"]["staaten"]:
        if s.get("name") == fraktion:
            return str(s.get("fraktion") or "")
    return ""


def stand(con, konto_id):
    """Checkliste der Zollverwaltung für ein Konto."""
    konto_id = str(konto_id)
    z = con.execute("SELECT * FROM amt_akten WHERE konto_id=?", (konto_id,)).fetchone()
    punkte = []
    if not z:
        fehl = [t for _, t in AKTE_FELDER]
        punkte = [{"schl": "akte", "titel": "Bürgerakte ergänzt", "ok": False, "hinweis": "Keine Bürgerakte vorhanden."}]
        paesse, stempel = [], False
    else:
        fehl = [t for f, t in AKTE_FELDER if not (z[f] or "").strip()]
        punkte.append({"schl": "akte", "titel": "Bürgerakte ergänzt", "ok": not fehl,
                       "hinweis": ("Es fehlt: " + ", ".join(fehl)) if fehl else "Name, Geburtsdatum, Geschlecht, Auslandsstaat und Teilstaat erfasst."})
        paesse = [p for p in con.execute("SELECT * FROM pw_paesse WHERE akte_id=? ORDER BY id DESC", (z["id"],)).fetchall()
                  if meldewesen.pass_status(p)[0] == "gueltig"]
        stempel = bool(con.execute("SELECT 1 FROM zv_stempel s JOIN pw_paesse p ON p.id=s.pass_id WHERE p.akte_id=? AND s.art='einreise'",
                                   (z["id"],)).fetchone())
    arten = {p["art"] for p in paesse}
    fehlt = [n for a, n in (("reisepass", "Reisepass"), ("personalausweis", "Personalausweis")) if a not in arten]
    punkte.append({"schl": "paesse", "titel": "Reisepass und Personalausweis ausgestellt", "ok": not fehlt,
                   "hinweis": ("Es fehlt: " + ", ".join(fehlt)) if fehlt else
                   "Gültig: " + ", ".join(f'{meldewesen.PASSARTEN[p["art"]][0]} {p["nummer"]}' for p in paesse if p["art"] in ("reisepass", "personalausweis"))})
    punkte.append({"schl": "stempel", "titel": "Einreisestempel gesetzt", "ok": stempel,
                   "hinweis": "Einreise im Pass vermerkt." if stempel else "Sichtvermerk „Einreise“ im Reisepass setzen (Zoll › Grenzkontrolle)."})
    karte_ok = bankkarte.karte_gueltig(con, konto_id)
    punkte.append({"schl": "bank", "titel": "Bankkonto gemeinsam eröffnet", "ok": karte_ok,
                   "hinweis": "Bankkarte mit PIN ist aktiv." if karte_ok else "Gemeinsam im Schatzamt die Bankkarte mit PIN anlegen."})
    return {"akte": z["id"] if z else None, "status": z["status"] if z else "", "ic_name": z["ic_name"] if z else "",
            "fraktion": z["fraktion"] if z else "", "fraktion_rolle": fraktion_rolle(con, z["fraktion"]) if z else "",
            "akte_url": f'{SEITE}{amt.BASIS}buerger/{z["id"]}/' if z else "", "punkte": punkte,
            "vollstaendig": all(p["ok"] for p in punkte)}


async def api_stand(request):
    amt._bot(request)
    con = request.app["db"]
    konto_id = request.query.get("konto_id", "")
    if not konto_id.isdigit():
        raise web.HTTPBadRequest()
    d = stand(con, konto_id)
    v = _verfahren(con, konto_id, request.query.get("thread_id"))
    if v:
        d.update(verfahren=v["id"], az=amt.az_verfahren(v["id"], v["erstellt"]), ergebnis=v["ergebnis"], phase=v["phase"],
                 verfahren_url=f'{SEITE}{amt.BASIS}verfahren/{v["id"]}/')
    return web.json_response(d)


async def api_protokoll(request):
    amt._bot(request)
    d = await request.json()
    con = request.app["db"]
    v = _verfahren(con, d.get("konto_id", ""), d.get("thread_id"))
    con.execute("INSERT INTO amt_protokolle (verfahren_id, thread_id, konto_id, titel, text, zeit) VALUES (?,?,?,?,?,?)",
                (v["id"] if v else None, str(d.get("thread_id") or ""), str(d.get("konto_id") or ""), str(d.get("titel") or "")[:200],
                 str(d.get("text") or "")[:2_000_000], int(time.time())))
    if v:
        amt.eintrag(con, "verfahren", v["id"], "Ticket-Protokoll", "Verlauf des Ticketkanals gespeichert.")
    con.commit()
    return web.json_response({"ok": True})


async def api_vermerk(request):
    amt._bot(request)
    d = await request.json()
    con = request.app["db"]
    v = _verfahren(con, d.get("konto_id", ""), d.get("thread_id"))
    if v:
        amt.eintrag(con, "verfahren", v["id"], str(d.get("art") or "Vermerk")[:60], str(d.get("text") or "")[:2000],
                    str(d.get("beamter_id") or ""), str(d.get("beamter_name") or ""))
        con.commit()
    return web.json_response({"ok": bool(v)})


def verfahren_zusatz(request, con, v):
    h = ""
    if v["ergebnis"] == "offen" and v["phase"] >= 2:
        d = stand(con, v["konto_id"])
        zeilen = [(amt.status_marke("ok" if p["ok"] else "offen", "Erledigt" if p["ok"] else "Offen"), amt.esc(p["titel"]), amt.esc(p["hinweis"]))
                  for p in d["punkte"]]
        h += ('<h2>Checkliste der Zollverwaltung</h2>' + amt.tabelle(["Stand", "Schritt", "Hinweis"], zeilen)
              + '<p class="az">Die Checkliste im Ticketkanal hakt sich nach denselben Angaben ab. „Einbürgerung abschließen“ '
                'ist für die Zollverwaltung erst möglich, wenn alle Schritte erledigt sind.</p>')
    prot = con.execute("SELECT id, titel, zeit, length(text) n FROM amt_protokolle WHERE verfahren_id=? ORDER BY id", (v["id"],)).fetchall()
    if prot:
        pfad = f'{amt.BASIS}verfahren/{v["id"]}/protokoll/'
        h += '<h2>Ticket-Protokolle</h2>' + amt.tabelle(["Protokoll", "Gespeichert", "Umfang"], [
            (f'<a href="{pfad}{p["id"]}.txt">{amt.esc(p["titel"] or "Ticketkanal")}</a>', amt._zeit(p["zeit"]), f'{p["n"]:,} Zeichen'.replace(",", "."))
            for p in prot])
    return h


@amt._beamter
async def protokoll_datei(request):
    con = request.app["db"]
    vid, pid = request.match_info["id"], request.match_info["pid"]
    p = con.execute("SELECT p.*, v.konto_id vk FROM amt_protokolle p JOIN amt_verfahren v ON v.id=p.verfahren_id WHERE p.id=? AND p.verfahren_id=?",
                    (pid, vid)).fetchone() if vid.isdigit() and pid.isdigit() else None
    if not p:
        raise web.HTTPNotFound()
    if amt.konto_gesperrt(con, request["konto"], p["vk"]):
        raise web.HTTPForbidden(text="Diese Akte steht unter Verschluss.")
    return web.Response(text=p["text"], content_type="text/plain", charset="utf-8",
                        headers={"Content-Disposition": f'inline; filename="ticket-{vid}-{pid}.txt"'})


def registrieren(app):
    app["db"].executescript(SCHEMA)
    amt.VERFAHREN_ZUSATZ.append(verfahren_zusatz)
    app.router.add_get("/intern-api/amt/einbuergerung-stand", api_stand)
    app.router.add_post("/intern-api/amt/protokoll", api_protokoll)
    app.router.add_post("/intern-api/amt/vermerk", api_vermerk)
    app.router.add_get(amt.BASIS + "verfahren/{id}/protokoll/{pid}.txt", protokoll_datei)
