#!/bin/bash
# Démo pour le superviseur : montre que tout le projet fonctionne.
# Usage : bash demo_superviseur.sh
# Appuyer sur Entrée entre chaque étape pour avoir le temps d'expliquer.

cd "$(dirname "$0")"
export PATH="$HOME/Downloads/alr-2/bin:$PATH"
export MPLBACKEND=Agg
PY=.venv/bin/python

step() {
   echo
   echo "======================================================================"
   echo "  $1"
   echo "======================================================================"
}

pause() {
   echo
   read -r -p "  [Entrée pour continuer] " _
}

clear
echo "CSI 4900 – Architecture hybride ML + Ada/SPARK"
echo "Démonstration complète"
pause

step "1/5  Preuve formelle : GNATprove vérifie la couche SPARK"
(cd spark && alr -n build 2>&1 | grep -E "Success|error" \
   && alr -n exec -- gnatprove -P spark_security.gpr --level=2 2>&1 | grep -E "Success|error|medium|high")
pause

step "2/5  Tests automatisés (simulateur, attaques, ML, SPARK, intégration)"
$PY -m pytest -q -p no:warnings 2>&1 | tail -3
pause

step "3/5  SPARK seul : chaque attaque est rejetée avec sa raison"
spark/bin/spark_security_main --stateful < spark/demo/requests.jsonl | $PY -c '
import json, sys
labels = [
    "START",
    "SET_TEMPERATURE 24.5",
    "Rejeu du n° 2 (ML sûr que c est normal)",
    "STOP par une source non autorisée",
    "SET_TEMPERATURE 80 °C",
    "START alors que ça tourne déjà",
    "Score ML manipulé (7.0)",
    "STATUS sans ML",
    "Message qui n est pas du JSON",
    "STATUS",
    "STOP pendant l état sûr",
]
for label, line in zip(labels, sys.stdin):
    r = json.loads(line)
    safe = "  [ÉTAT SÛR]" if r["safe_mode"] else ""
    print("  %-42s -> %-6s %s%s" % (label, r["decision"], r["reason"], safe))
'
pause

step "4/5  Système complet en direct : simulateur -> ML -> SPARK"
$PY integration/demo.py 2>&1
pause

step "5/5  Comparaison des 3 configurations : ML seul, SPARK seul, hybride"
EVAL=$($PY integration/evaluate_configs.py 2>/dev/null)
echo "$EVAL" | sed -n '/=== OVERALL/,/=== Attacks ML/p' | sed '$d'
echo "$EVAL" | sed -n '/=== FAILURE HANDLING/,$p'

echo
echo "======================================================================"
echo "  Fin de la démonstration"
echo "  Bonus : les 5 bugs injectés détectés par GNATprove"
echo "  -> spark/proof/mutation_check.txt"
echo "======================================================================"
