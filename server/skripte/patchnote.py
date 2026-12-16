#!/usr/bin/env python3
"""Schickt eine Patchnote als Embed über den Imperium-Bot in den Patchnotes-Kanal.
Aufruf: patchnote.py "Titel" ["Text mit Zeilenumbrüchen"]   (ig-sichern.sh ruft das nach jedem Sichern auf)"""
import json, sys, time, urllib.request, urllib.error

KANAL = "1567229834931863552"


def token():
    for z in open("/root/.env"):
        if z.startswith("DISCORD_TOKEN="):
            return z.split("=", 1)[1].strip().strip('"\'')
    raise SystemExit("DISCORD_TOKEN fehlt")


def senden(titel, text=""):
    emb = {"title": ("📜 " + titel)[:256], "description": text.strip()[:4000], "color": 0x111111,
           "footer": {"text": "Patchnote · Imperium Germanicum"}, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    req = urllib.request.Request(f"https://discord.com/api/v10/channels/{KANAL}/messages", json.dumps({"embeds": [emb]}).encode(),
                                 {"Authorization": "Bot " + token(), "Content-Type": "application/json", "User-Agent": "DiscordBot (imperium-patchnote, 1.0)"})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Discord {e.code}: {e.read().decode()[:200]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    senden(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
