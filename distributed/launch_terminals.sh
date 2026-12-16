#!/bin/bash
# macOS: opens one Terminal window per machine, so every process and its
# messages can be watched side by side during the live demonstration.
#
#   bash distributed/launch_terminals.sh
#
# Then type commands in the "M4 UTILISATEUR" window (start, set 24, info...)
# and launch attacks in the "M5 ATTAQUANT" window, e.g.:
#   python distributed/attacker.py replay
# To show an ML failure, press Ctrl+C in the "M6 ML" window.
#
# Linux/Windows: run each command below in its own terminal instead.

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
rm -rf "$ROOT/results/distributed"

open_window() {
   title=$1; cmd=$2
   osascript <<EOF
tell application "Terminal"
   do script "printf '\\\\e]0;$title\\\\a'; cd '$ROOT'; $cmd"
end tell
EOF
}

open_window "ENVIRONNEMENT" "$PY distributed/environment.py"
sleep 1
open_window "M3 ACTIONNEUR" "$PY distributed/actuator.py"
open_window "M6 ML" "$PY distributed/ml_unit.py"
open_window "M7 SPARK" "$PY distributed/spark_unit.py"
sleep 3
open_window "M2 CONTROLEUR" "$PY distributed/controller.py"
sleep 1
open_window "M1 CAPTEUR" "$PY distributed/thermostat.py"
open_window "M4 UTILISATEUR" "$PY distributed/user_station.py"
open_window "M5 ATTAQUANT" "echo 'Scenarios : replay unauthorized flooding bad_temp bad_transition malformed all'; echo 'Exemple : $PY distributed/attacker.py replay'"
