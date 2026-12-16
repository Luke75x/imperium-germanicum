#!/bin/bash
# Sichert Website, Bot und Dienst von Imperium Germanicum nach Luke75x/imperium-germanicum
# Aufruf: ig-sichern.sh "Commit-Nachricht"
set -e
R=/root/imperium_germanicum
MSG="${1:-Automatische Sicherung}"
for p in "bot:imperium-bot" "dienst:imperium-dienst"; do
  dst=${p%%:*}; src=/root/${p##*:}
  git -C "$src" ls-files -co --exclude-standard -z | rsync -a --from0 --files-from=- "$src"/ "$R/$dst"/
done
# Server-Konfiguration und Hilfsskripte (ohne Geheimnisse; .env und Datenbanken bleiben draußen, das Repo ist öffentlich)
mkdir -p "$R/server/nginx" "$R/server/skripte"
cp /etc/nginx/sites-enabled/imperium-germanicum.conf /etc/nginx/imperium-dienst-proxy.conf "$R/server/nginx/"
cp /root/ig-sichern.sh /root/patchnote.py "$R/server/skripte/"
cd "$R"
git add -A
git diff --cached --quiet && { echo "Nichts zu sichern."; exit 0; }
git commit -q -m "$MSG

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push -q origin main && echo "Gesichert."
# Patchnote an den Discord-Kanal (Commit-Nachricht = Patchnote; Erste Zeile = Titel, Rest = Text). Fehler hier stoppen die Sicherung nicht.
[ -n "$KEIN_PATCHNOTE" ] && { echo "Patchnote übersprungen (KEIN_PATCHNOTE)."; exit 0; }
TITEL=$(printf '%s' "$MSG" | head -n1)
TEXT=$(printf '%s' "$MSG" | tail -n +2)
python3 /root/patchnote.py "$TITEL" "$TEXT" || echo "Patchnote konnte nicht gesendet werden."
