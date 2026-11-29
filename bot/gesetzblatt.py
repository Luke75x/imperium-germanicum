"""Reichsgesetzblatt: Der Träger der Rolle „Imperator Rex“ postet einen Beschluss im Forum → Frage per DM → Website.

Ablauf: Nach „Auf die Website“ lädt der Bot Text, Tags und Dokumente des Eröffnungsbeitrags (Anhänge, Discord-Anhanglinks,
freigegebene Google-Dokumente als PDF) in einen Ordner mit eintrag.json, ruft _build/gesetzblatt.py und danach deploy.sh auf.
Die Tags werden erst bei der Bestätigung gelesen. Die Knöpfe tragen die Thread-ID in der custom_id und funktionieren auch
nach einem Neustart. Die zuletzt abgefragte Thread-ID steht in gesetzblatt_stand.json (Betriebsdaten, nicht im Repo);
Beiträge, die während eines Ausfalls entstehen, werden beim nächsten Start nachgefragt.

Ist ein Beschluss auf der Website, übernimmt der Bot Änderungen seiner Tags von selbst (auch die während eines Ausfalls).
/aktualisieren im Beitrag liest alles neu ein: Titel, Text, Tags, Dokumente und den Zeitpunkt der Veröffentlichung.
"""
import asyncio
import json
import logging
import os
import re
import tempfile
from zoneinfo import ZoneInfo

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

import config
import website

PREFIX = "gesetzblatt:"
URL = re.compile(r"https?://[^\s<>()]+")
GOOGLE = re.compile(r"https://docs\.google\.com/(document|spreadsheets|presentation)/d/([\w-]{20,})")
ANHANG = re.compile(r"https://(?:cdn|media)\.discordapp\.(?:com|net)/attachments/\d+/\d+/([^?\s]+)")
BERLIN = ZoneInfo("Europe/Berlin")
ERLAUBT = (".pdf", ".png", ".jpg", ".jpeg", ".webp")
MAX_BYTES = 30 * 1024 * 1024
STAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesetzblatt_stand.json")
log = logging.getLogger("imperium-bot.gesetzblatt")


def dateiname(name, vorhanden):
    name = re.sub(r"[^\w.-]+", "_", os.path.basename(name)).lstrip(".") or "dokument"
    stamm, endung = os.path.splitext(name)
    stamm, n, frei = stamm[:100], 1, stamm[:100] + endung
    while frei.lower() in (v.lower() for v in vorhanden):
        n += 1
        frei = f"{stamm}-{n}{endung}"
    return frei


def eintraege():
    try:
        with open(os.path.join(config.WEBSITE_DIR, "_build", "gesetzblatt.json"), encoding="utf-8") as fh:
            return {int(e["id"]): e for e in json.load(fh)}
    except FileNotFoundError:
        return {}


def veroeffentlicht(tid):
    """Eintrag des Beschlusses auf der Website oder None."""
    return eintraege().get(tid)


def stand_lesen():
    try:
        with open(STAND, encoding="utf-8") as fh:
            return int(json.load(fh)["letzte"])
    except (OSError, ValueError, KeyError):
        return None


def stand_schreiben(tid):
    with open(STAND + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"letzte": tid}, fh)
    os.replace(STAND + ".tmp", STAND)


class Gesetzblatt(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.deploy_sperre = asyncio.Lock()
        self.frage_sperre = asyncio.Lock()
        self.laufend = set()

    def forum(self):
        return self.bot.get_channel(config.GESETZBLATT_FORUM)

    async def ist_berechtigt(self, user_id, rollen=(config.IMPERATOR_REX_ROLLE,)):
        guild = self.bot.get_guild(config.GUILD_ID)
        try:
            member = guild.get_member(user_id) or await guild.fetch_member(user_id)
        except discord.NotFound:
            return False
        return any(member.get_role(r) for r in rollen)

    @commands.Cog.listener()
    async def on_thread_create(self, thread: discord.Thread):
        if thread.parent_id == config.GESETZBLATT_FORUM:
            await self.fragen(thread)

    @commands.Cog.listener()
    async def on_ready(self):
        forum = self.forum()
        if not forum:
            log.error("Forum Reichsgesetzblatt nicht gefunden")
            return
        if stand_lesen() is None:  # erster Start: vorhandene Beiträge nicht nachfragen
            stand_schreiben(max([t.id for t in forum.threads] + [forum.last_message_id or 0]))
        for thread in sorted(forum.threads, key=lambda t: t.id):
            await self.fragen(thread)
        for tid in eintraege():
            await self.tags_abgleichen(tid)

    @commands.Cog.listener()
    async def on_raw_thread_update(self, payload: discord.RawThreadUpdateEvent):  # raw: auch für archivierte Beiträge
        if payload.parent_id == config.GESETZBLATT_FORUM and veroeffentlicht(payload.thread_id):
            await self.tags_abgleichen(payload.thread_id)

    async def tags_abgleichen(self, tid):
        """Übernimmt geänderte Tags eines veröffentlichten Beschlusses; Text und Dokumente bleiben, wie sie bestätigt wurden."""
        async with self.deploy_sperre:
            eintrag = veroeffentlicht(tid)
            if not eintrag:
                return
            try:
                thread = await self.bot.fetch_channel(tid)
            except discord.HTTPException as fehler:
                log.warning("Beschluss %s: Tags nicht lesbar (%s)", tid, fehler)
                return
            alt, neu = eintrag["tags"], [t.name for t in thread.applied_tags] or ["Erlass"]
            if set(alt) == set(neu):
                return
            ok, ausgabe = await website.gesetzblatt_tags(tid, neu)
            if ok:
                ok, ausgabe = await website.deploy()
                if not ok:  # zurücksetzen, damit der nächste Abgleich es erneut versucht
                    await website.gesetzblatt_tags(tid, alt)
            if ok:
                log.info("Beschluss %s: Tags %s → %s", tid, alt, neu)
            else:
                log.error("Beschluss %s: Tags nicht übernommen: %s", tid, ausgabe)

    @app_commands.command(name="aktualisieren", description="Diesen Beschluss auf der Website neu einlesen (im Reichsgesetzblatt)")
    @app_commands.guild_only()
    async def aktualisieren(self, inter: discord.Interaction):
        rollen = {r.id for r in inter.user.roles}
        if not rollen & {config.IMPERATOR_REX_ROLLE, config.KANZLER_ROLLE}:
            await inter.response.send_message("Das können nur der Imperator Rex und der Kanzler der Krone.", ephemeral=True)
            return
        if getattr(inter.channel, "parent_id", None) != config.GESETZBLATT_FORUM:
            await inter.response.send_message("Diesen Befehl bitte in einem Beitrag des Reichsgesetzblatts verwenden.", ephemeral=True)
            return
        tid = inter.channel_id
        if not veroeffentlicht(tid):
            # aufnehmen darf nur der Imperator Rex, aktualisieren beide
            if config.IMPERATOR_REX_ROLLE in rollen:
                await inter.response.send_message("Dieser Beschluss ist noch nicht auf der Website. Soll er eingefügt werden?",
                                                  view=self.knoepfe(tid), ephemeral=True)
            else:
                await inter.response.send_message("Dieser Beschluss ist noch nicht auf der Website. Aufnehmen kann ihn nur der "
                                                  "Imperator Rex, ebenfalls mit `/aktualisieren`.", ephemeral=True)
            return
        if tid in self.laufend:
            await inter.response.send_message("Der Beschluss wird gerade bearbeitet.", ephemeral=True)
            return
        self.laufend.add(tid)
        try:
            await inter.response.defer(ephemeral=True, thinking=True)
            try:
                ok, ausgabe = await self.aufnehmen(tid, aktualisieren=True)
            except discord.NotFound:
                ok, ausgabe = False, "Der Eröffnungsbeitrag wurde in Discord gelöscht."
            except Exception as fehler:
                log.exception("Beschluss %s: Aktualisierung fehlgeschlagen", tid)
                ok, ausgabe = False, f"{type(fehler).__name__}: {fehler}"
            if ok:
                e = veroeffentlicht(tid)
                z = e["zeit"]
                log.info("Beschluss %s aktualisiert durch %s", tid, inter.user.id)
                text = (f"✓ Auf der Website aktualisiert: {config.ERLASSE_URL}\n"
                        f"Veröffentlicht: {z[8:10]}.{z[5:7]}.{z[:4]}, {z[11:16]} Uhr\nTags: {', '.join(e['tags'])}\n"
                        f"Dokumentseiten: {len(e['seiten'])}" + (f"\n{ausgabe}" if ausgabe else ""))
            else:
                log.error("Beschluss %s: %s", tid, ausgabe)
                text = f"✗ Nicht aktualisiert:\n```\n{ausgabe[-1200:]}\n```"
            await inter.edit_original_response(content=text)
        finally:
            self.laufend.discard(tid)

    async def fragen(self, thread):
        async with self.frage_sperre:
            if thread.id <= (stand_lesen() or 0):
                return
            try:
                if await self.ist_berechtigt(thread.owner_id):
                    await self.dm_senden(thread)
                    log.info("Beschluss %s: Frage an %s gesendet", thread.id, thread.owner_id)
            except discord.Forbidden:
                log.warning("Beschluss %s: DM an %s nicht möglich", thread.id, thread.owner_id)
            except discord.HTTPException:
                log.exception("Beschluss %s: Frage fehlgeschlagen", thread.id)
                return  # Stand bleibt, beim nächsten Verbinden neuer Versuch
            stand_schreiben(thread.id)

    async def dm_senden(self, thread):
        user = await self.bot.fetch_user(thread.owner_id)
        tags = ", ".join(t.name for t in thread.applied_tags) or "keine"
        await user.send(f"Neuer Beschluss im Reichsgesetzblatt: **{discord.utils.escape_markdown(thread.name)}**\n"
                        f"Tags: {tags}\n{thread.jump_url}\n\n"
                        "Soll der neue Beschluss auf der Website unter „Neue Erlasse und Gesetze“ eingefügt werden?",
                        view=self.knoepfe(thread.id))

    @staticmethod
    def knoepfe(tid, ja="Auf die Website"):
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label=ja, style=discord.ButtonStyle.success, custom_id=f"{PREFIX}ja:{tid}"))
        view.add_item(discord.ui.Button(label="Nicht aufnehmen", style=discord.ButtonStyle.secondary,
                                        custom_id=f"{PREFIX}nein:{tid}"))
        return view

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        cid = (inter.data or {}).get("custom_id", "")
        if inter.type != discord.InteractionType.component or not cid.startswith(PREFIX):
            return
        aktion, tid = cid[len(PREFIX):].split(":")
        tid = int(tid)
        text = inter.message.content.split("\n\n✗ ")[0]  # alter Fehlertext fällt beim zweiten Versuch weg
        if tid in self.laufend:
            await inter.response.send_message("Der Beschluss wird gerade aufgenommen.", ephemeral=True)
            return
        self.laufend.add(tid)
        try:
            # sofort antworten: die Rollenprüfung kann länger als die 3 Sekunden von Discord dauern
            await inter.response.edit_message(content=text + "\n\n… einen Moment.", view=None)
            if not await self.ist_berechtigt(inter.user.id):
                await inter.edit_original_response(content=text + "\n\n✗ Das kann nur der Imperator Rex entscheiden.")
            elif aktion == "nein":
                await inter.edit_original_response(content=text + "\n\n✗ Nicht aufgenommen.")
            else:
                await self.uebernehmen(inter, tid, text)
        finally:
            self.laufend.discard(tid)

    async def uebernehmen(self, inter, tid, text):
        await inter.edit_original_response(content=text + "\n\n… wird aufgenommen.")
        try:
            ok, ausgabe = await self.aufnehmen(tid)
        except discord.NotFound:
            ok, ausgabe = False, "Der Beitrag wurde in Discord gelöscht."
        except Exception as fehler:  # dem Kaiser melden statt stumm hängen zu bleiben
            log.exception("Beschluss %s: Aufnahme fehlgeschlagen", tid)
            ok, ausgabe = False, f"{type(fehler).__name__}: {fehler}"
        if ok:
            log.info("Beschluss %s auf der Website veröffentlicht", tid)
            ergebnis, view = f"✓ Auf der Website veröffentlicht: {config.ERLASSE_URL}" + (f"\n{ausgabe}" if ausgabe else ""), None
        else:
            log.error("Beschluss %s: %s", tid, ausgabe)
            ergebnis, view = f"✗ Fehler:\n```\n{ausgabe[-1200:]}\n```", self.knoepfe(tid, "Erneut versuchen")
        await inter.edit_original_response(content=f"{text}\n\n{ergebnis}", view=view)

    async def dokument_laden(self, sitzung, link, ordner, dateien):
        """Lädt einen Discord-Anhang oder ein freigegebenes Google-Dokument; gibt True zurück, wenn es geklappt hat."""
        google, anhang = GOOGLE.match(link), ANHANG.match(link)
        if google:
            art, gid = google.groups()
            ende = "export/pdf" if art == "presentation" else "export?format=pdf"
            url, name = f"https://docs.google.com/{art}/d/{gid}/{ende}", f"{art}.pdf"
        elif anhang and anhang.group(1).lower().endswith(ERLAUBT):
            # Anhanglinks laufen nach einem Tag ab, Discord stellt sie neu aus
            daten = await self.bot.http.request(discord.http.Route("POST", "/attachments/refresh-urls"),
                                                json={"attachment_urls": [link]})
            url, name = daten["refreshed_urls"][0]["refreshed"], anhang.group(1)
        else:
            return False
        async with sitzung.get(url) as antwort:
            if antwort.status != 200:
                return False
            inhalt = bytearray()
            async for stueck in antwort.content.iter_chunked(1 << 16):
                inhalt += stueck
                if len(inhalt) > MAX_BYTES:
                    return False
        if google and not inhalt.startswith(b"%PDF"):  # nicht freigegeben: Anmeldeseite statt PDF
            return False
        name = dateiname(name, dateien)
        with open(os.path.join(ordner, name), "wb") as fh:
            fh.write(inhalt)
        dateien.append(name)
        return True

    async def eintrag_bauen(self, thread, start, ordner):
        dateien, links, hinweise = [], [], []
        for a in start.attachments:
            if not a.filename.lower().endswith(ERLAUBT):
                hinweise.append(f"Anhang „{a.filename}“ wurde nicht übernommen (nur PDF und Bilder).")
            elif a.size > MAX_BYTES:
                hinweise.append(f"Anhang „{a.filename}“ wurde nicht übernommen (größer als 30 MB).")
            else:
                name = dateiname(a.filename, dateien)
                await a.save(os.path.join(ordner, name))
                dateien.append(name)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as sitzung:
            for link in dict.fromkeys(URL.findall(start.content)):
                try:
                    geladen = await self.dokument_laden(sitzung, link, ordner, dateien)
                except (aiohttp.ClientError, asyncio.TimeoutError, discord.HTTPException, KeyError, IndexError):
                    geladen = False
                if geladen:
                    continue
                if ANHANG.match(link):
                    hinweise.append("Ein Discord-Anhang aus dem Text konnte nicht geladen werden.")
                else:
                    if GOOGLE.match(link):
                        hinweise.append("Ein Google-Dokument ist nicht öffentlich freigegeben und wurde nur verlinkt.")
                    links.append(link)
        zeit = start.created_at.astimezone(BERLIN)
        return {
            "id": str(thread.id),
            "titel": thread.name,
            "tags": [t.name for t in thread.applied_tags],
            "text": URL.sub("", start.content).strip(),
            "zeit": zeit.isoformat(timespec="minutes"),
            "datum": zeit.date().isoformat(),
            "dateien": dateien,
            "links": links,
        }, hinweise

    async def aufnehmen(self, tid, aktualisieren=False):
        thread = await self.bot.fetch_channel(tid)  # frisch laden, damit die Tags aktuell sind
        start = await thread.fetch_message(thread.id)
        async with self.deploy_sperre:
            with tempfile.TemporaryDirectory(prefix="gesetzblatt-") as ordner:
                eintrag, hinweise = await self.eintrag_bauen(thread, start, ordner)
                alt = veroeffentlicht(tid)
                if aktualisieren and alt and len(eintrag["dateien"]) < len(alt["dateien"]) and hinweise:
                    # ein Dokument ist nicht mehr abrufbar: die veröffentlichte Fassung nicht verlieren
                    return False, "Die bisherige Fassung bleibt stehen.\n" + "\n".join(hinweise)
                with open(f"{ordner}/eintrag.json", "w", encoding="utf-8") as fh:
                    json.dump(eintrag, fh, ensure_ascii=False)
                ok, ausgabe = await website.gesetzblatt_aufnehmen(ordner)
            if ok:
                ok, ausgabe = await website.deploy()
        return ok, "\n".join(hinweise) if ok else ausgabe


async def setup(bot):
    if config.GESETZBLATT_FORUM and config.IMPERATOR_REX_ROLLE:
        await bot.add_cog(Gesetzblatt(bot))
