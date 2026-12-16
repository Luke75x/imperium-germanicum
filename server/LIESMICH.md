# Server-Konfiguration

Wird von `/root/ig-sichern.sh` bei jeder Sicherung aktualisiert.

- `nginx/` – Site `imperium-germanicum.conf` (aus /etc/nginx/sites-enabled/) und `imperium-dienst-proxy.conf` (aus /etc/nginx/)
- `skripte/` – `ig-sichern.sh` (Sicherung) und `patchnote.py` (Discord-Patchnote), beide liegen auf dem Server in /root/
- `entwuerfe/` – lose Entwürfe aus /root
- systemd-Units liegen in `bot/` und `dienst/`

Nicht im Repo (öffentlich!): `/root/.env` mit Discord-Token/Client-Secret sowie die Datenbanken
(`dienst/daten/`, `bot/*.db`, `kanaele.json`, `gesetzblatt_stand.json`).
