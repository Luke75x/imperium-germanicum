#!/bin/bash
# Baut Kulissen, Materialkacheln und Guilloche des themenbasierten Designs neu (themen.py).
#   ./bauen.sh            alles (Kulissen: ~1 h bei 5 Kernen, läuft mit niedriger Priorität)
#   ./bauen.sh tresor     nur einen Raum neu rendern
#   PROBE=1 ./bauen.sh x  schnelle Vorschau nach /tmp/kulissen, ohne die Dateien im Dienst zu ändern
set -e
cd "$(dirname "$0")"; PY=../../.venv/bin/python; ZIEL=$PWD/../../statisch/themen; T=$(mktemp -d)
O="-O3 -march=native -ffast-math -fno-finite-math-only -std=c++17 -pthread"
g++ $O kern.cpp raeume.cpp -o $T/raeume
if [ -n "$PROBE" ]; then mkdir -p /tmp/kulissen; nice $T/raeume "${1:-alle}" /tmp/kulissen 1200 260 49; exit; fi
if [ -z "$1" ]; then g++ $O texturen.cpp -o $T/texturen; $T/texturen $T; $PY guilloche.py; fi
KERNE=${KERNE:-5} nice -n 19 $T/raeume "${1:-alle}" $T 2400 520 225
$PY bilder.py $T "$ZIEL"; rm -rf $T
echo "Fertig. Danach: systemctl restart imperium-dienst (neue ?v=-Adressen)"
