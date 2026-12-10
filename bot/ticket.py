"""Ticketsystem der Einwanderungsbehörde (Kanal 🛂｜einwanderungsbehörde), seit 10.12.2026 mit eigenen Ticketkanälen.

Ablauf (Beschluss der Server- und RP-Leitung): Neuling → Einwanderer → Staatsbürger.
1. „Einreise beantragen“ im Panel → Modal Phase I (OOC) → eigener Kanal `einreise-<name>` in der Kategorie TICKET_KATEGORIE.
   Sichtbar für den Antragsteller und die Server- und RP-Leitung (nicht für den Zoll).
2. Die Leitung: „RP-Konzept genehmigen“ (Neuling → Einwanderer, Aufenthaltsvisum, Zoll wird in den Kanal geholt, Phase II offen),
   „Gespräch anberaumen“ (Bitte in den Wartebereich) oder „Ablehnen“ (Begründung per DM, Kanal wird geschlossen).
3. Phase II (IC) füllt der Einwanderer selbst aus. Danach steht im Kanal die Checkliste der Zollverwaltung; sie hakt sich aus der
   Amtsseite ab (Dienst: einreise.py) und wird alle 2 Minuten aktualisiert: Bürgerakte, Reisepass + Personalausweis,
   Einreisestempel, Bankkarte. „Einbürgerung abschließen“ geht für den Zoll erst, wenn alles erledigt ist; die Leitung darf vorher
   (mit Begründung). Der Abschluss läuft über zollamt.einbuergern (Rollen inkl. Teilstaat-Rolle, IC-Name aus der Akte).
4. „Ticket schließen“ (Zoll/Leitung): Verlauf als Textdatei in den Thread TICKET_PROTOKOLLE und in die Einbürgerungsakte,
   dann wird der Kanal gelöscht.

Alte Tickets waren private Threads; ihre Knöpfe (Phase II einleiten/starten, schließen) funktionieren weiter.
Alle Bedienelemente sind persistent (feste custom_id) und überstehen einen Neustart. Zustand in einreise.db
(Tabelle einreise: thread_id = Kanal- oder Thread-ID; phase 1 OOC, 2 Phase II offen, 3 Phase II ausgefüllt, 4 eingebürgert, 9 geschlossen).
"""
import asyncio
import datetime
import io
import json
import logging
import os
import sqlite3
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands, tasks

import amt_api
import config
import zollamt

log = logging.getLogger("imperium-bot.ticket")

PANEL_ID = "einreise-panel"
SCHLIESSEN_ID = "ticket-schliessen"
FARBE = 16763937
FARBE_OK = 0x2e8b57
EINLEITEN_ID = "einreise-phase2-einleiten"
STARTEN_ID = "einreise-phase2-starten"
MINDESTALTER = 16
KEINE_FRAKTION = "Imperium Germanicum (kein Teilstaat)"
KEIN_TEILSTAAT = {"Freie Reichsgebiete"}
SCHICHTEN = ["Bürgerstand", "Adelsstand", "Klerus", "Bauernstand", "Sonstiges"]
BERUFE = ["Militärischer Natur", "Beamter", "Sonstiges"]
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "einreise.db")
BERLIN = ZoneInfo("Europe/Berlin")
LOESCHEN_NACH = 15   # Sekunden zwischen „geschlossen“ und dem Löschen des Kanals
FUSS = "Imperium Germanicum · Kaiserliche Zollverwaltung"


# ---------------------------------------------------------------- Zustand

def _db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS einreise (thread_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, phase INTEGER NOT NULL)")
    spalten = {r[1] for r in con.execute("PRAGMA table_info(einreise)")}
    for spalte in ("kanal", "liste", "gemeldet"):   # kanal = 1: Ticketkanal; liste = Nachricht der Checkliste; gemeldet = Zoll über „alles erledigt“ informiert
        if spalte not in spalten:
            con.execute(f"ALTER TABLE einreise ADD COLUMN {spalte} INTEGER NOT NULL DEFAULT 0")
    return con


def db_setzen(thread_id: int, user_id: int, phase: int, **weitere):
    with _db() as con:
        con.execute("INSERT INTO einreise (thread_id, user_id, phase) VALUES (?,?,?) "
                    "ON CONFLICT(thread_id) DO UPDATE SET user_id=excluded.user_id, phase=excluded.phase", (thread_id, user_id, phase))
        for k, v in weitere.items():
            con.execute(f"UPDATE einreise SET {k}=? WHERE thread_id=?", (v, thread_id))


def db_holen(thread_id: int):
    """(user_id, phase) oder None."""
    with _db() as con:
        return con.execute("SELECT user_id, phase FROM einreise WHERE thread_id=?", (thread_id,)).fetchone()


def db_zeile(thread_id: int):
    with _db() as con:
        con.row_factory = sqlite3.Row
        return con.execute("SELECT * FROM einreise WHERE thread_id=?", (thread_id,)).fetchone()


def ticket_name(user: discord.abc.User) -> str:
    return f"einreise-{user.name}"[:100]


def _rolle(member, rid) -> bool:
    return any(r.id == rid for r in getattr(member, "roles", []))


def ist_leitung(member: discord.Member) -> bool:
    return member.guild_permissions.administrator or _rolle(member, config.LEITUNG_ROLLE)


def ist_zoll(member: discord.Member) -> bool:
    return _rolle(member, config.ZOLLVERWALTUNG_ROLLE)


def darf_bearbeiten(member: discord.Member) -> bool:
    """Alte Threads: Zollverwaltung oder Administrator."""
    return member.guild_permissions.administrator or ist_zoll(member)


def parse_datum(text: str):
    """TT.MM.JJJJ → date oder None."""
    try:
        return datetime.datetime.strptime(text.strip(), "%d.%m.%Y").date()
    except ValueError:
        return None


def alter(geb: datetime.date) -> int:
    heute = datetime.date.today()
    return heute.year - geb.year - ((heute.month, heute.day) < (geb.month, geb.day))


async def _mitglied(guild: discord.Guild, user_id: int):
    m = guild.get_member(user_id)
    if m:
        return m
    try:
        return await guild.fetch_member(user_id)
    except discord.HTTPException:
        return None


# ---------------------------------------------------------------- Phase I (OOC) → Ticketkanal

class EinreiseModal(discord.ui.Modal, title="Einreise – Phase I (OOC)"):
    name = discord.ui.TextInput(label="Name (OOC)", placeholder="Ihr echter Vorname / Anzeigename", min_length=2, max_length=32)
    geburtsdatum = discord.ui.TextInput(label="Geburtsdatum (mind. 16 Jahre)", placeholder="TT.MM.JJJJ",
                                        min_length=8, max_length=10)
    aufmerksam = discord.ui.TextInput(label="Wie bist du auf uns aufmerksam geworden?", max_length=300)
    wunsch = discord.ui.TextInput(label="Vorstellung bei uns / Wunschposition",
                                  style=discord.TextStyle.paragraph, min_length=5, max_length=1000)
    rolle = discord.ui.TextInput(label="Beschreibung deiner Rolle", style=discord.TextStyle.paragraph,
                                 min_length=10, max_length=1000)

    async def on_submit(self, inter: discord.Interaction):
        geb = parse_datum(self.geburtsdatum.value)
        if geb is None or geb > datetime.date.today():
            await inter.response.send_message("Das Geburtsdatum ist ungültig. Bitte im Format TT.MM.JJJJ angeben.", ephemeral=True)
            return
        if alter(geb) < MINDESTALTER:
            await inter.response.send_message(f"Eine Einreise ist erst ab {MINDESTALTER} Jahren möglich.", ephemeral=True)
            return
        await inter.response.defer(ephemeral=True, thinking=True)
        guild, user = inter.guild, inter.user

        offen = offener_kanal(guild, user.id)
        if offen:
            await inter.followup.send(f"Sie haben bereits ein offenes Ticket: {offen.mention}", ephemeral=True)
            return

        antrag = discord.Embed(title="Einreise – Phase I (OOC)", color=FARBE)
        antrag.set_author(name=f"{user.name}", icon_url=user.display_avatar.url)
        antrag.add_field(name="Name (OOC)", value=self.name.value.strip(), inline=True)
        antrag.add_field(name="Geburtsdatum", value=f"{geb:%d.%m.%Y} ({alter(geb)} Jahre)", inline=True)
        antrag.add_field(name="Aufmerksam geworden durch", value=self.aufmerksam.value.strip(), inline=False)
        antrag.add_field(name="Vorstellung / Wunschposition", value=self.wunsch.value.strip(), inline=False)
        antrag.add_field(name="Beschreibung der Rolle", value=self.rolle.value.strip(), inline=False)
        antrag.set_footer(text=FUSS)

        kanal = await kanal_anlegen(guild, user)
        db_setzen(kanal.id, user.id, 1, kanal=1)
        await kanal.send(
            content=f"{user.mention} <@&{config.LEITUNG_ROLLE}>\n"
                    "Ihr Antrag (Phase I, außerhalb des Charakters) wurde eingereicht. Die **Server- und RP-Leitung** prüft Ihr "
                    "RP-Konzept, gegebenenfalls in einem kurzen Gespräch. Mit der Genehmigung werden Sie **Einwanderer**, und das "
                    "Verfahren geht im Charakter bei der Kaiserlichen Zollverwaltung weiter.",
            embed=antrag, view=LeitungView(),
            allowed_mentions=discord.AllowedMentions(users=True, roles=True))
        await inter.followup.send(f"Ihr Ticket wurde eröffnet: {kanal.mention}", ephemeral=True)
        await amt_api.melden("einreise", {"konto_id": str(user.id), "name": user.name, "thread_id": str(kanal.id), "phase": 1, "daten": {
            "name": self.name.value.strip(), "geburtsdatum": f"{geb:%d.%m.%Y}", "aufmerksam": self.aufmerksam.value.strip(),
            "wunsch": self.wunsch.value.strip(), "rolle": self.rolle.value.strip()}})

    async def on_error(self, inter: discord.Interaction, error: Exception):
        log.exception("Ticket konnte nicht eröffnet werden", exc_info=error)
        msg = "Das Ticket konnte nicht eröffnet werden. Bitte wenden Sie sich an die Zollverwaltung."
        if inter.response.is_done():
            await inter.followup.send(msg, ephemeral=True)
        else:
            await inter.response.send_message(msg, ephemeral=True)


def offener_kanal(guild: discord.Guild, user_id: int):
    with _db() as con:
        rows = con.execute("SELECT thread_id FROM einreise WHERE user_id=? AND kanal=1 AND phase<9", (user_id,)).fetchall()
    for (kid,) in rows:
        k = guild.get_channel(kid)
        if k:
            return k
    return None


async def kanal_anlegen(guild: discord.Guild, user: discord.abc.User, mit_zoll: bool = False) -> discord.TextChannel:
    """Privater Ticketkanal: Antragsteller + Server- und RP-Leitung (+ Zollverwaltung ab Phase II)."""
    kategorie = guild.get_channel(config.TICKET_KATEGORIE) or await guild.fetch_channel(config.TICKET_KATEGORIE)
    rechte = dict(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True)
    ow = {guild.default_role: discord.PermissionOverwrite(view_channel=False),
          user: discord.PermissionOverwrite(**rechte),
          guild.me: discord.PermissionOverwrite(**rechte, manage_channels=True, manage_messages=True)}
    leitung = guild.get_role(config.LEITUNG_ROLLE)
    if leitung:
        ow[leitung] = discord.PermissionOverwrite(**rechte, manage_messages=True)
    zoll = guild.get_role(config.ZOLLVERWALTUNG_ROLLE)
    if mit_zoll and zoll:
        ow[zoll] = discord.PermissionOverwrite(**rechte)
    return await guild.create_text_channel(ticket_name(user), category=kategorie, overwrites=ow,
                                           topic=f"Einreiseverfahren von {user} ({user.id})",
                                           reason=f"Antrag auf Einreise von {user}")


# ---------------------------------------------------------------- Knöpfe der Server- und RP-Leitung

class KanalSchliessenView(discord.ui.View):
    """Grundknopf aller Ticketkanäle. Unterklassen erben ihn (gleiche custom_id, gleiche Wirkung)."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ticket schließen", style=discord.ButtonStyle.danger, custom_id="einreise-kanal-schliessen", emoji="🔒", row=1)
    async def kanal_schliessen_knopf(self, inter: discord.Interaction, button: discord.ui.Button):
        if not (ist_leitung(inter.user) or ist_zoll(inter.user)):
            await inter.response.send_message("Nur die Server- und RP-Leitung oder die Kaiserliche Zollverwaltung kann das Ticket schließen.",
                                              ephemeral=True)
            return
        await inter.response.send_modal(SchliessenModal())


class SchliessenModal(discord.ui.Modal, title="Ticket schließen"):
    grund = discord.ui.TextInput(label="Grund (optional)", style=discord.TextStyle.paragraph, required=False, max_length=500)

    async def on_submit(self, inter: discord.Interaction):
        await inter.response.defer()
        row = db_holen(inter.channel.id)
        await amt_api.melden("ticket-geschlossen", {"thread_id": str(inter.channel.id), "beamter_id": str(inter.user.id),
                                                    "beamter_name": inter.user.display_name, "grund": self.grund.value.strip()})
        await kanal_schliessen(inter.client, inter.channel, inter.user, row[0] if row else 0, self.grund.value.strip())


class LeitungView(KanalSchliessenView):
    @discord.ui.button(label="RP-Konzept genehmigen", style=discord.ButtonStyle.success, custom_id="einreise-genehmigen", emoji="✅", row=0)
    async def genehmigen(self, inter: discord.Interaction, button: discord.ui.Button):
        if not ist_leitung(inter.user):
            await inter.response.send_message("Nur die Server- und RP-Leitung kann das RP-Konzept genehmigen.", ephemeral=True)
            return
        row = db_holen(inter.channel.id)
        if not row or row[1] != 1:
            await inter.response.send_message("Phase I ist in diesem Ticket nicht (mehr) offen.", ephemeral=True)
            return
        guild = inter.guild
        ziel = await _mitglied(guild, row[0])
        if ziel is None:
            await inter.response.send_message("Der Antragsteller ist nicht mehr auf dem Server.", ephemeral=True)
            return
        db_setzen(inter.channel.id, row[0], 2)
        await inter.response.edit_message(view=KanalSchliessenView())
        hinweise = []
        try:
            neuling = guild.get_role(config.NEULING_ROLLE)
            if neuling in ziel.roles:
                await ziel.remove_roles(neuling, reason=f"RP-Konzept genehmigt von {inter.user}")
            if not _rolle(ziel, config.STAATSBUERGER_ROLLE):
                await ziel.add_roles(guild.get_role(config.EINWANDERER_ROLLE), reason=f"RP-Konzept genehmigt von {inter.user}")
        except discord.HTTPException:
            log.exception("Rollen bei Genehmigung für %s", ziel)
            hinweise.append("Rollen Neuling/Einwanderer konnten nicht gesetzt werden.")
        zoll = guild.get_role(config.ZOLLVERWALTUNG_ROLLE)
        if zoll:
            await inter.channel.set_permissions(zoll, view_channel=True, send_messages=True, read_message_history=True,
                                                attach_files=True, embed_links=True, reason="Phase II: Zollverwaltung")
        await inter.channel.send(
            content=f"{ziel.mention} Ihr RP-Konzept wurde von der Server- und RP-Leitung ({inter.user.mention}) **genehmigt**. "
                    f"Sie sind nun **Einwanderer**; ab hier läuft das Verfahren im Charakter.\n"
                    f"<@&{config.ZOLLVERWALTUNG_ROLLE}> übernimmt das Verfahren. Drücken Sie zuerst auf „Einreise – Phase II starten“.",
            view=Phase2StartView(), allowed_mentions=discord.AllowedMentions(users=True, roles=True))
        cog = inter.client.get_cog("Zollamt")
        if cog:
            await cog.visum_melden(ziel)
        await amt_api.melden("einreise", {"konto_id": str(ziel.id), "name": ziel.name, "thread_id": str(inter.channel.id), "phase": 2,
                                          "beamter_id": str(inter.user.id), "beamter_name": inter.user.display_name,
                                          "text": "RP-Konzept von der Server- und RP-Leitung genehmigt; Phase II (im Charakter) offen."})
        if hinweise:
            await inter.followup.send("⚠ " + "\n⚠ ".join(hinweise), ephemeral=True)

    @discord.ui.button(label="Gespräch anberaumen", style=discord.ButtonStyle.secondary, custom_id="einreise-gespraech", emoji="🎙️", row=0)
    async def gespraech(self, inter: discord.Interaction, button: discord.ui.Button):
        if not ist_leitung(inter.user):
            await inter.response.send_message("Nur die Server- und RP-Leitung kann ein Gespräch anberaumen.", ephemeral=True)
            return
        row = db_holen(inter.channel.id)
        if not row:
            await inter.response.send_message("Zu diesem Ticket ist kein Antragsteller gespeichert.", ephemeral=True)
            return
        await inter.response.send_message(
            f"<@{row[0]}> Die Server- und RP-Leitung ({inter.user.mention}) möchte mit Ihnen kurz über Ihr RP-Konzept sprechen. "
            f"Bitte kommen Sie in den Sprachkanal <#{config.WARTEBEREICH}>.",
            allowed_mentions=discord.AllowedMentions(users=True))
        await amt_api.melden("vermerk", {"thread_id": str(inter.channel.id), "konto_id": str(row[0]), "art": "Gespräch",
                                         "text": "Gespräch mit der Server- und RP-Leitung anberaumt.",
                                         "beamter_id": str(inter.user.id), "beamter_name": inter.user.display_name})

    @discord.ui.button(label="Ablehnen", style=discord.ButtonStyle.secondary, custom_id="einreise-ablehnen", emoji="✖️", row=0)
    async def ablehnen(self, inter: discord.Interaction, button: discord.ui.Button):
        if not ist_leitung(inter.user):
            await inter.response.send_message("Nur die Server- und RP-Leitung kann das RP-Konzept ablehnen.", ephemeral=True)
            return
        row = db_holen(inter.channel.id)
        if not row or row[1] not in (1, 2, 3):
            await inter.response.send_message("Dieses Verfahren ist nicht mehr offen.", ephemeral=True)
            return
        await inter.response.send_modal(AblehnenModal(row[0]))


class AblehnenModal(discord.ui.Modal, title="RP-Konzept ablehnen"):
    grund = discord.ui.TextInput(label="Begründung (geht per DM an den Antragsteller)", style=discord.TextStyle.paragraph,
                                 min_length=5, max_length=1000)

    def __init__(self, user_id: int):
        super().__init__()
        self.user_id = user_id

    async def on_submit(self, inter: discord.Interaction):
        await inter.response.defer()
        grund = self.grund.value.strip()
        e = discord.Embed(title="Einreiseantrag abgelehnt", color=0xa3141f,
                          description=f"Die Server- und RP-Leitung hat Ihr RP-Konzept abgelehnt.\n\n**Begründung**\n{grund}")
        e.set_footer(text=FUSS)
        dm = "Die Begründung wurde dem Antragsteller per DM geschickt."
        user = await _mitglied(inter.guild, self.user_id)
        try:
            if user is None:
                raise discord.HTTPException
            await user.send(embed=e)
        except discord.HTTPException:
            dm = "⚠ Die DM an den Antragsteller konnte nicht zugestellt werden."
        await inter.channel.send(content=f"<@{self.user_id}>", embed=e, allowed_mentions=discord.AllowedMentions(users=True))
        await amt_api.melden("ticket-geschlossen", {"thread_id": str(inter.channel.id), "beamter_id": str(inter.user.id),
                                                    "beamter_name": inter.user.display_name, "ergebnis": "abgelehnt", "grund": grund})
        await inter.followup.send(dm, ephemeral=True)
        await kanal_schliessen(inter.client, inter.channel, inter.user, self.user_id, f"Abgelehnt: {grund}")


# ---------------------------------------------------------------- Schließen + Protokoll

def _zeit(dt: datetime.datetime) -> str:
    return dt.astimezone(BERLIN).strftime("%d.%m.%Y %H:%M")


async def protokoll_text(kanal: discord.abc.Messageable, titel: str) -> str:
    zeilen = [titel, f"Erstellt: {_zeit(datetime.datetime.now(datetime.timezone.utc))}", "=" * 72, ""]
    async for m in kanal.history(limit=None, oldest_first=True):
        zeilen.append(f"[{_zeit(m.created_at)}] {m.author.display_name} (@{m.author.name}, {m.author.id})")
        if m.content:
            zeilen.append(m.content)
        for e in m.embeds:
            zeilen.append("  ┌ " + " · ".join(x for x in (e.author.name if e.author else "", e.title or "") if x))
            if e.description:
                zeilen += ["  │ " + z for z in e.description.splitlines()]
            for f in e.fields:
                zeilen.append(f"  │ {f.name}: " + f.value.replace("\n", "\n  │   "))
            if e.footer and e.footer.text:
                zeilen.append(f"  └ {e.footer.text}")
        for a in m.attachments:
            zeilen.append(f"  [Anhang] {a.filename}: {a.url}")
        zeilen.append("")
    return "\n".join(zeilen)


async def kanal_schliessen(bot, kanal, beamter: discord.abc.User, user_id: int, grund: str = ""):
    """Protokoll sichern (Thread + Amtsseite), dann Ticketkanal löschen. Alte Threads werden nur archiviert."""
    db_setzen(kanal.id, user_id, 9)
    await kanal.send(f"🔒 Ticket von {beamter.mention} geschlossen." + (f"\nGrund: {grund}" if grund else ""),
                     allowed_mentions=discord.AllowedMentions.none())
    if isinstance(kanal, discord.Thread):
        await kanal.edit(archived=True, locked=True, reason=f"Ticket geschlossen von {beamter}")
        return
    titel = f"Einreise-Ticket #{kanal.name} · Antragsteller {user_id} · geschlossen von {beamter} ({beamter.id})"
    text = await protokoll_text(kanal, titel)
    gesichert = await amt_api.melden("protokoll", {"thread_id": str(kanal.id), "konto_id": str(user_id), "titel": f"#{kanal.name}", "text": text})
    try:
        ablage = bot.get_channel(config.TICKET_PROTOKOLLE) or await bot.fetch_channel(config.TICKET_PROTOKOLLE)
        await ablage.send(content=f"**#{kanal.name}** · <@{user_id}> · geschlossen von {beamter.mention}" + (f"\nGrund: {grund}" if grund else ""),
                          file=discord.File(io.BytesIO(text.encode("utf-8")), filename=f"{kanal.name}.txt"),
                          allowed_mentions=discord.AllowedMentions.none())
        gesichert = True
    except discord.HTTPException:
        log.exception("Protokoll von %s nicht abgelegt", kanal)
    if not gesichert:
        await kanal.send("⚠ Das Protokoll konnte nirgends gesichert werden. Der Kanal bleibt deshalb bestehen; bitte später erneut schließen.")
        db_setzen(kanal.id, user_id, 3)
        return
    await kanal.send(f"Das Protokoll ist gesichert. Der Kanal wird in {LOESCHEN_NACH} Sekunden gelöscht.")
    await asyncio.sleep(LOESCHEN_NACH)
    try:
        await kanal.delete(reason=f"Ticket geschlossen von {beamter}")
    except discord.HTTPException:
        log.exception("Ticketkanal %s nicht gelöscht", kanal)


# ---------------------------------------------------------------- Checkliste der Zollverwaltung (Phase II ausgefüllt)

def checkliste_embed(d: dict | None, user_id: int) -> discord.Embed:
    if not d:
        e = discord.Embed(title="Einbürgerung – Checkliste der Zollverwaltung", color=FARBE,
                          description="Die Amtsseite ist gerade nicht erreichbar. Die Checkliste wird beim nächsten Durchlauf aktualisiert.")
        e.set_footer(text=FUSS)
        return e
    links = []
    if d.get("verfahren_url"):
        links.append(f"Einbürgerungsakte [{d.get('az', 'öffnen')}]({d['verfahren_url']})")
    if d.get("akte_url"):
        links.append(f"[Bürgerakte]({d['akte_url']})")
    e = discord.Embed(title="Einbürgerung – Checkliste der Zollverwaltung", color=FARBE_OK if d.get("vollstaendig") else FARBE,
                      description=f"Einwanderer <@{user_id}>" + (f" · IC-Name **{d['ic_name']}**" if d.get("ic_name") else "")
                      + ("\n" + " · ".join(links) if links else "")
                      + "\n\nDie Punkte haken sich von selbst ab, sobald sie auf der Amtsseite erledigt sind. "
                        "Danach: **Einbürgerung abschließen**.")
    for p in d.get("punkte", []):
        e.add_field(name=("✅ " if p["ok"] else "⬜ ") + p["titel"], value=p["hinweis"][:1024] or "–", inline=False)
    e.set_footer(text=f"{FUSS} · Stand {_zeit(datetime.datetime.now(datetime.timezone.utc))}")
    return e


async def checkliste_senden(kanal: discord.TextChannel, user_id: int):
    d = await amt_api.stand(user_id, kanal.id)
    msg = await kanal.send(embed=checkliste_embed(d, user_id), view=ZollView())
    with _db() as con:
        con.execute("UPDATE einreise SET liste=? WHERE thread_id=?", (msg.id, kanal.id))
    return msg


class ZollView(KanalSchliessenView):
    @discord.ui.button(label="Einbürgerung abschließen", style=discord.ButtonStyle.success, custom_id="einreise-abschliessen", emoji="🛂", row=0)
    async def abschliessen(self, inter: discord.Interaction, button: discord.ui.Button):
        leitung = ist_leitung(inter.user)
        if not (leitung or ist_zoll(inter.user)):
            await inter.response.send_message("Nur die Kaiserliche Zollverwaltung kann die Einbürgerung abschließen.", ephemeral=True)
            return
        row = db_holen(inter.channel.id)
        if not row or row[1] != 3:
            await inter.response.send_message("Die Einbürgerung ist in diesem Ticket nicht (mehr) offen.", ephemeral=True)
            return
        d = await amt_api.stand(row[0], inter.channel.id)
        if d is None:
            await inter.response.send_message("Die Amtsseite ist nicht erreichbar; die Checkliste kann nicht geprüft werden.", ephemeral=True)
            return
        if not d["vollstaendig"] and not leitung:
            offen = "\n".join(f"⬜ {p['titel']} – {p['hinweis']}" for p in d["punkte"] if not p["ok"])
            await inter.response.send_message(f"Die Checkliste ist noch nicht vollständig:\n{offen}", ephemeral=True)
            return
        await inter.response.send_modal(AbschlussModal(row[0], d))

    @discord.ui.button(label="Aktualisieren", style=discord.ButtonStyle.secondary, custom_id="einreise-liste-aktualisieren", emoji="🔄", row=0)
    async def aktualisieren(self, inter: discord.Interaction, button: discord.ui.Button):
        row = db_holen(inter.channel.id)
        if not row:
            await inter.response.send_message("Zu diesem Ticket ist kein Antragsteller gespeichert.", ephemeral=True)
            return
        d = await amt_api.stand(row[0], inter.channel.id)
        await inter.response.edit_message(embed=checkliste_embed(d, row[0]), view=self if row[1] == 3 else KanalSchliessenView())


class AbschlussModal(discord.ui.Modal, title="Einbürgerung abschließen"):
    def __init__(self, user_id: int, d: dict):
        super().__init__()
        self.user_id, self.d = user_id, d
        self.name = discord.ui.TextInput(label="IC-Name (wird zum Spitznamen)", default=(d.get("ic_name") or "")[:32] or None,
                                         min_length=1, max_length=32)
        self.add_item(self.name)
        self.grund = None
        if not d.get("vollstaendig"):
            offen = ", ".join(p["titel"] for p in d["punkte"] if not p["ok"])
            self.grund = discord.ui.TextInput(label="Begründung: Checkliste unvollständig", style=discord.TextStyle.paragraph,
                                              placeholder=f"Offen: {offen}"[:100], min_length=5, max_length=500)
            self.add_item(self.grund)

    async def on_submit(self, inter: discord.Interaction):
        await inter.response.defer(ephemeral=True, thinking=True)
        row = db_holen(inter.channel.id)
        if not row or row[1] != 3:
            await inter.followup.send("Die Einbürgerung ist in diesem Ticket nicht (mehr) offen.", ephemeral=True)
            return
        ziel = await _mitglied(inter.guild, self.user_id)
        if ziel is None:
            await inter.followup.send("Der Einwanderer ist nicht mehr auf dem Server.", ephemeral=True)
            return
        name = self.name.value.strip()
        db_setzen(inter.channel.id, self.user_id, 4)
        if self.grund is not None:
            await amt_api.melden("vermerk", {"thread_id": str(inter.channel.id), "konto_id": str(self.user_id), "art": "Freigabe",
                                             "text": f"Einbürgerung trotz unvollständiger Checkliste freigegeben: {self.grund.value.strip()}",
                                             "beamter_id": str(inter.user.id), "beamter_name": inter.user.display_name})
        try:
            hinweise = await zollamt.einbuergern(inter.client, inter.guild, ziel, name, inter.user, inter.channel.id,
                                                 self.d.get("fraktion_rolle", ""))
        except discord.Forbidden:
            db_setzen(inter.channel.id, self.user_id, 3)
            await inter.followup.send("Ich darf diese Rollen nicht vergeben (Rollen-Hierarchie).", ephemeral=True)
            return
        zeile = db_zeile(inter.channel.id)
        if zeile and zeile["liste"]:
            try:
                await inter.channel.get_partial_message(zeile["liste"]).edit(view=KanalSchliessenView())
            except discord.HTTPException:
                pass
        await inter.channel.send(
            f"🎉 {ziel.mention} wurde von {inter.user.mention} als **{name}** eingebürgert und ist nun **Staatsbürger** des Imperium Germanicum. "
            "Herzlichen Glückwunsch! Die Zollverwaltung schließt das Ticket anschließend.",
            view=KanalSchliessenView(), allowed_mentions=discord.AllowedMentions(users=True))
        text = f"{ziel.mention} wurde als **{name}** eingebürgert."
        if hinweise:
            text += "\n⚠ " + "\n⚠ ".join(hinweise)
        await inter.followup.send(text, ephemeral=True)

    async def on_error(self, inter: discord.Interaction, error: Exception):
        log.exception("Einbürgerung im Ticketkanal fehlgeschlagen", exc_info=error)
        msg = "Bei der Einbürgerung ist ein Fehler aufgetreten."
        if inter.response.is_done():
            await inter.followup.send(msg, ephemeral=True)
        else:
            await inter.response.send_message(msg, ephemeral=True)


# ---------------------------------------------------------------- Phase II (IC)

def fraktionen() -> list[str]:
    """Teilstaaten aus dem aktuellen Stand der Reichskarte (Dienst-DB) + Imperium Germanicum (kein Teilstaat)."""
    namen = []
    try:
        con = sqlite3.connect(f"file:{config.DIENST_DB}?mode=ro", uri=True)
        try:
            zeile = con.execute("SELECT stand FROM karte_versionen ORDER BY id DESC LIMIT 1").fetchone()
        finally:
            con.close()
        namen = [s["name"] for s in json.loads(zeile[0]).get("staaten", []) if s.get("name") and s["name"] not in KEIN_TEILSTAAT]
    except Exception:
        log.exception("Teilstaaten konnten nicht gelesen werden")
    return sorted(namen)[:24] + [KEINE_FRAKTION]


class Phase2Modal(discord.ui.Modal, title="Einreise – Phase II (IC)"):
    name = discord.ui.TextInput(label="Vor- und Nachname (IC)", min_length=3, max_length=60)
    geburtsdatum = discord.ui.TextInput(label="Geburtsdatum (In Charakter!)", placeholder="z. B. 12.03.1987", max_length=40)
    vorgeschichte = discord.ui.TextInput(label="Personelle Vorgeschichte", style=discord.TextStyle.paragraph,
                                         min_length=10, max_length=4000)

    def __init__(self, thread_id: int, wahl: dict):
        super().__init__()
        self.thread_id, self.wahl = thread_id, wahl

    async def on_submit(self, inter: discord.Interaction):
        row = db_holen(self.thread_id)
        log.info("Phase II abgeschickt: Thread %s, %s, Stand %s, Vorgeschichte %d Zeichen",
                 self.thread_id, inter.user, row, len(self.vorgeschichte.value))
        if not row or row[1] != 2:
            await inter.response.send_message("Phase II ist nicht (mehr) offen.", ephemeral=True)
            return
        # Vorgeschichte in die Beschreibung (max. 4096 Zeichen), Felder erlauben nur 1024
        e = discord.Embed(title="Einreise – Phase II (IC)", color=FARBE,
                          description=f"**Personelle Vorgeschichte**\n{self.vorgeschichte.value.strip()}"[:4096])
        e.set_author(name=inter.user.name, icon_url=inter.user.display_avatar.url)
        e.add_field(name="Name (IC)", value=self.name.value.strip(), inline=True)
        e.add_field(name="Geburtsdatum (IC)", value=self.geburtsdatum.value.strip(), inline=True)
        e.add_field(name="Fraktion", value=self.wahl["fraktion"], inline=False)
        e.add_field(name="Gesellschaftsschicht", value=self.wahl["schicht"], inline=True)
        e.add_field(name="Berufliche Zugehörigkeit", value=self.wahl["beruf"], inline=True)
        e.set_footer(text=FUSS)
        kanal = isinstance(inter.channel, discord.TextChannel)
        db_setzen(self.thread_id, row[0], 3)  # sofort sperren, damit nicht doppelt abgeschickt wird
        try:
            await inter.channel.send(
                content=(f"<@&{config.ZOLLVERWALTUNG_ROLLE}> Phase II wurde ausgefüllt. Die Kaiserliche Zollverwaltung führt nun das "
                         "Einwanderungsgespräch im Charakter und arbeitet die Checkliste ab." if kanal else
                         f"<@&{config.ZOLLVERWALTUNG_ROLLE}> Phase II wurde ausgefüllt. Die Zollverwaltung kann nun "
                         "über die Einbürgerung entscheiden (`/einbürgern`)."),
                embed=e, allowed_mentions=discord.AllowedMentions(roles=True))
        except Exception:
            db_setzen(self.thread_id, row[0], 2)  # nicht angekommen → Phase II bleibt offen
            raise
        log.info("Phase II übermittelt: Thread %s", self.thread_id)
        await inter.response.edit_message(content="✅ Phase II wurde übermittelt.", view=None)
        await amt_api.melden("einreise", {"konto_id": str(inter.user.id), "name": inter.user.name, "thread_id": str(inter.channel.id), "phase": 3, "daten": {
            "name": self.name.value.strip(), "geburtsdatum": self.geburtsdatum.value.strip(), "fraktion": self.wahl["fraktion"],
            "schicht": self.wahl["schicht"], "beruf": self.wahl["beruf"], "vorgeschichte": self.vorgeschichte.value.strip()}})
        try:  # „Phase II starten“ aus der Thread-Nachricht entfernen
            if self.wahl.get("nachricht"):
                await inter.channel.get_partial_message(self.wahl["nachricht"]).edit(view=None)
        except discord.HTTPException:
            pass
        if kanal:
            await checkliste_senden(inter.channel, row[0])

    async def on_error(self, inter: discord.Interaction, error: Exception):
        log.exception("Phase II fehlgeschlagen", exc_info=error)
        if not inter.response.is_done():
            await inter.response.send_message(
                "Phase II konnte nicht übermittelt werden. Ihre Angaben wurden nicht gespeichert; Phase II bleibt offen. "
                "Bitte drücken Sie erneut auf „Einreise – Phase II starten“ oder wenden Sie sich an die Zollverwaltung.",
                ephemeral=True)


class Phase2Auswahl(discord.ui.View):
    """Ephemere Auswahl (Fraktion, Schicht, Beruf), danach das Textmodal."""

    def __init__(self, thread_id: int, nachricht: int):
        # Discord-Token einer Interaktion gilt 15 min; kurz davor ablaufen lassen, damit der Hinweis noch angezeigt werden kann
        super().__init__(timeout=840)
        self.thread_id = thread_id
        self.wahl = {"nachricht": nachricht}
        self.letzte: discord.Interaction | None = None
        for schluessel, platzhalter, optionen in (
                ("fraktion", "Fraktion wählen …", fraktionen()),
                ("schicht", "Gesellschaftsschicht wählen …", SCHICHTEN),
                ("beruf", "Berufliche Zugehörigkeit wählen …", BERUFE)):
            sel = discord.ui.Select(placeholder=platzhalter, options=[discord.SelectOption(label=o, value=o) for o in optionen])
            sel.callback = self._callback(schluessel, sel)
            self.add_item(sel)

    async def on_timeout(self):
        if self.letzte is None:
            return
        try:
            await self.letzte.edit_original_response(
                content="⌛ Die Auswahl ist abgelaufen. Bitte drücken Sie erneut auf „Einreise – Phase II starten“.", view=None)
        except discord.HTTPException:
            pass

    def _callback(self, schluessel: str, sel: discord.ui.Select):
        async def cb(inter: discord.Interaction):
            self.wahl[schluessel] = sel.values[0]
            self.letzte = inter  # Token dieser Interaktion bearbeitet die Auswahl-Nachricht
            for opt in sel.options:
                opt.default = opt.value == sel.values[0]
            await inter.response.edit_message(view=self)
        return cb

    @discord.ui.button(label="Weiter", style=discord.ButtonStyle.success, row=4)
    async def weiter(self, inter: discord.Interaction, button: discord.ui.Button):
        if not all(k in self.wahl for k in ("fraktion", "schicht", "beruf")):
            log.info("Phase II Weiter ohne vollständige Auswahl: Thread %s, %s", self.thread_id, self.wahl)
            await inter.response.send_message("Bitte zuerst Fraktion, Gesellschaftsschicht und Berufliche Zugehörigkeit wählen.", ephemeral=True)
            return
        await inter.response.send_modal(Phase2Modal(self.thread_id, self.wahl))


class Phase2StartView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Einreise – Phase II starten", style=discord.ButtonStyle.success, custom_id=STARTEN_ID, emoji="🛂")
    async def starten(self, inter: discord.Interaction, button: discord.ui.Button):
        row = db_holen(inter.channel.id)
        log.info("Phase II starten: Thread %s, %s, Stand %s", inter.channel.id, inter.user, row)
        if not row or inter.user.id != row[0]:
            await inter.response.send_message("Nur der Antragsteller kann Phase II starten.", ephemeral=True)
            return
        if row[1] != 2:
            await inter.response.send_message("Phase II ist nicht offen.", ephemeral=True)
            return
        auswahl = Phase2Auswahl(inter.channel.id, inter.message.id)
        auswahl.letzte = inter
        await inter.response.send_message("**Phase II – im Charakter.** Wählen Sie zuerst Ihre Angaben und drücken Sie dann „Weiter“.",
                                          view=auswahl, ephemeral=True)


# ---------------------------------------------------------------- Alte Tickets (private Threads, vor dem 10.12.2026)

class SchliessenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Ticket schließen", style=discord.ButtonStyle.danger, custom_id=SCHLIESSEN_ID, emoji="🔒")
    async def schliessen(self, inter: discord.Interaction, button: discord.ui.Button):
        if not darf_bearbeiten(inter.user):
            await inter.response.send_message("Nur die Kaiserliche Zollverwaltung kann das Ticket schließen.",
                                              ephemeral=True)
            return
        await inter.response.send_message(f"🔒 Ticket von {inter.user.mention} geschlossen.")
        await amt_api.melden("ticket-geschlossen", {"thread_id": str(inter.channel.id), "beamter_id": str(inter.user.id),
                                                    "beamter_name": inter.user.display_name})
        await inter.channel.edit(archived=True, locked=True, reason=f"Ticket geschlossen von {inter.user}")


class PhaseIView(SchliessenView):
    """Antrag der Phase I in alten Threads: Einleiten-Knopf + Schließen-Knopf."""

    @discord.ui.button(label="Einreise – Phase II einleiten", style=discord.ButtonStyle.primary, custom_id=EINLEITEN_ID, emoji="➡️")
    async def einleiten(self, inter: discord.Interaction, button: discord.ui.Button):
        if not darf_bearbeiten(inter.user):
            await inter.response.send_message("Nur die Kaiserliche Zollverwaltung kann Phase II einleiten.", ephemeral=True)
            return
        row = db_holen(inter.channel.id)
        if not row:
            await inter.response.send_message("Zu diesem Ticket ist kein Antragsteller gespeichert (altes Ticket).", ephemeral=True)
            return
        if row[1] != 1:
            await inter.response.send_message("Phase II wurde bereits eingeleitet.", ephemeral=True)
            return
        db_setzen(inter.channel.id, row[0], 2)
        await inter.response.edit_message(view=SchliessenView())
        await inter.channel.send(
            content=f"<@{row[0]}> Ihr Antrag wurde von {inter.user.mention} angenommen. Die Einreise geht nun in "
                    "**Phase II (im Charakter)** über. Drücken Sie auf „Einreise – Phase II starten“.",
            view=Phase2StartView(), allowed_mentions=discord.AllowedMentions(users=True))
        await amt_api.melden("einreise", {"konto_id": str(row[0]), "name": "", "thread_id": str(inter.channel.id), "phase": 2,
                                          "beamter_id": str(inter.user.id), "beamter_name": inter.user.display_name})


# ---------------------------------------------------------------- Panel

def panel_embed() -> discord.Embed:
    e = discord.Embed(
        title="Antrag auf Einreise",
        description=(
            "Wer im Imperium Germanicum ansässig werden und die Staatsbürgerschaft erlangen möchte, stellt einen Antrag auf "
            "Einreise. Der Weg führt vom **Neuling** über den **Einwanderer** zum **Staatsbürger**.\n\n"
            "**Phase I – außerhalb des Charakters (OOC)**\n"
            "Wählen Sie unten „Einreise beantragen“ und geben Sie Ihren Namen, Ihr Geburtsdatum (mindestens 16 Jahre), "
            "an, wie Sie auf uns aufmerksam geworden sind, was Sie sich bei uns vorstellen (Wunschposition) und eine "
            "Beschreibung Ihrer Rolle. Daraufhin wird ein eigener Ticketkanal eröffnet. Die Server- und RP-Leitung prüft "
            "Ihr RP-Konzept, gegebenenfalls in einem kurzen Gespräch. Mit der Genehmigung werden Sie Einwanderer.\n\n"
            "**Phase II – im Charakter (IC)**\n"
            "Sie geben Ihren IC-Namen, Ihre Vorgeschichte, Ihr IC-Geburtsdatum, Fraktion, Gesellschaftsschicht und "
            "Berufliche Zugehörigkeit an. Danach übernimmt die Kaiserliche Zollverwaltung: Ergänzung der Bürgerakte, "
            "Reisepass und Personalausweis, Einreisestempel und die gemeinsame Eröffnung Ihres Bankkontos. "
            "Anschließend werden Sie Staatsbürger."),
        color=FARBE)
    e.set_footer(text=FUSS)
    return e


class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.select(custom_id=PANEL_ID, placeholder="Anliegen wählen …", min_values=1, max_values=1, options=[
        discord.SelectOption(label="Einreise beantragen", value="einreise", emoji="🛂",
                             description="Antrag auf Einreise und Einbürgerung stellen")])
    async def auswahl(self, inter: discord.Interaction, select: discord.ui.Select):
        await inter.response.send_modal(EinreiseModal())
        try:  # Auswahl zurücksetzen, damit das Menü erneut benutzt werden kann
            await inter.message.edit(view=PanelView())
        except discord.HTTPException:
            pass


# ---------------------------------------------------------------- Cog

class Ticket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.zuletzt: dict[int, str] = {}   # Kanal → letzter Stand der Checkliste (nur bei Änderung bearbeiten)

    async def cog_load(self):
        _db().close()   # Spalten anlegen
        self.bot.add_view(PanelView())
        self.bot.add_view(SchliessenView())
        self.bot.add_view(PhaseIView())
        self.bot.add_view(Phase2StartView())
        self.bot.add_view(KanalSchliessenView())
        self.bot.add_view(LeitungView())
        self.bot.add_view(ZollView())
        self.checklisten.start()

    async def cog_unload(self):
        self.checklisten.cancel()

    @tasks.loop(minutes=2)
    async def checklisten(self):
        """Checklisten aller offenen Ticketkanäle in Phase 3 nachführen; fehlende Checkliste (übertragene Verfahren) posten."""
        with _db() as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT * FROM einreise WHERE kanal=1 AND phase=3").fetchall()
        for r in rows:
            kanal = self.bot.get_channel(r["thread_id"])
            if kanal is None:
                continue
            try:
                if not r["liste"]:
                    await checkliste_senden(kanal, r["user_id"])
                    continue
                d = await amt_api.stand(r["user_id"], kanal.id)
                if d is None:
                    continue
                schluessel = json.dumps([d.get("punkte"), d.get("ic_name"), d.get("az")], sort_keys=True)
                if self.zuletzt.get(kanal.id) != schluessel:
                    await kanal.get_partial_message(r["liste"]).edit(embed=checkliste_embed(d, r["user_id"]), view=ZollView())
                    self.zuletzt[kanal.id] = schluessel
                if d.get("vollstaendig") and not r["gemeldet"]:
                    await kanal.send(f"<@&{config.ZOLLVERWALTUNG_ROLLE}> Alle Punkte der Checkliste sind erledigt. "
                                     "Die Einbürgerung kann jetzt abgeschlossen werden.",
                                     allowed_mentions=discord.AllowedMentions(roles=True))
                    with _db() as con:
                        con.execute("UPDATE einreise SET gemeldet=1 WHERE thread_id=?", (kanal.id,))
            except discord.NotFound:
                with _db() as con:   # Checkliste gelöscht → neu posten
                    con.execute("UPDATE einreise SET liste=0 WHERE thread_id=?", (kanal.id,))
            except Exception:
                log.exception("Checkliste für %s", kanal)

    @checklisten.before_loop
    async def _warten(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Ticket(bot))
