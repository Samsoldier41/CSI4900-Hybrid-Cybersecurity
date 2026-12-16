#!/bin/bash
# macOS: opens one Terminal window per machine, tiled on the screen, so every
# process and its messages can be watched side by side.
#
#   bash distributed/launch_terminals.sh          live demo (you type)
#   bash distributed/launch_terminals.sh --auto   timed scenario (for a video)
#   bash distributed/launch_terminals.sh --flood  flooding attack (hybrid case)
#   bash distributed/launch_terminals.sh --checks GNATprove and pytest outputs
#
# Live demo:
#   - in "M4 UTILISATEUR" type: info | start | set 24 | status | stop
#   - in "M5 ATTAQUANT"  type: replay | bad_temp | bad_transition |
#                              unauthorized | flooding | malformed
#   - to stop the ML unit during the run: Ctrl+C in the "M6 ML" window
#   - security log: results/distributed/security_log.jsonl
#   - to stop every machine: bash distributed/stop_all.sh
#
# --auto plays: user INFO + START, SET_TEMPERATURE 24, STATUS; attacker
# replay and 80 C; ML unit stopped (SIGINT); user SET_TEMPERATURE 23 and
# attacker 80 C without ML; user STOP.
#
# Linux/Windows: run each python command below in its own terminal.

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
MODE=${1:-live}

# screen size (points) for a 4 x 2 grid
read -r SW SH <<<"$(osascript -e 'tell application "Finder" to get bounds of window of desktop' | awk -F', ' '{print $3, $4}')"
TOP=25
CW=$((SW / 4)); CH=$(((SH - TOP) / 2))

open_window() {
   title=$1; cmd=$2; col=$3; row=$4; span=${5:-1}
   x=$((col * CW)); y=$((TOP + row * CH))
   osascript <<EOF >/dev/null
tell application "Terminal"
   set t to do script "printf '\\\\e]0;$title\\\\a'; clear; cd '$ROOT'; $cmd"
   delay 0.3
   set w to first window whose selected tab is t
   set bounds of w to {$x, $y, $((x + span * CW)), $((y + span * CH))}
   set font size of current settings of t to 10
end tell
EOF
}

if [ "$MODE" = "--checks" ]; then
   # real outputs of GNATprove and pytest, side by side
   open_window "GNATPROVE" "bash distributed/show_checks.sh gnatprove" 0 0 2
   open_window "PYTEST" "bash distributed/show_checks.sh pytest" 2 0 2
   exit 0
fi
rm -rf "$ROOT/results/distributed"

U="$PY distributed/user_station.py"
A="$PY distributed/attacker.py"

open_window "ENVIRONNEMENT" "$PY distributed/environment.py" 3 1
sleep 1
open_window "M3 ACTIONNEUR" "$PY distributed/actuator.py" 2 1
open_window "M6 ML" "$PY distributed/ml_unit.py" 0 1
open_window "M7 SPARK" "$PY distributed/spark_unit.py" 1 1
sleep 3
open_window "M2 CONTROLEUR" "$PY distributed/controller.py" 1 0
sleep 1
open_window "M1 CAPTEUR" "$PY distributed/thermostat.py" 0 0

if [ "$MODE" = "live" ]; then
   open_window "M4 UTILISATEUR" "$U" 2 0
   open_window "M5 ATTAQUANT" "$A" 3 0
   exit 0
fi

if [ "$MODE" = "--flood" ]; then
   # hybrid case: 20 STATUS in a burst, seen by the ML, rejected by SPARK
   open_window "M4 UTILISATEUR" "sleep 4; $U START" 2 0
   open_window "M5 ATTAQUANT" "sleep 10; $A flooding" 3 0
   exit 0
fi

# ---- --auto: timed scenario (t = seconds after this point)
open_window "M4 UTILISATEUR" "sleep 4; $U INFO; $U START; sleep 14; $U INFO; $U SET_TEMPERATURE 24; sleep 10; $U STATUS; sleep 26; $U SET_TEMPERATURE 23; sleep 8; $U STOP; $U INFO" 2 0
open_window "M5 ATTAQUANT" "sleep 34; $A replay; sleep 3; $A bad_temp; sleep 19; $A bad_temp" 3 0
sleep 47
echo "t=47 s : arret de l'unite ML (Ctrl+C / SIGINT)"
pkill -INT -f "distributed/ml_unit.py"
sleep 25
echo "scenario termine ; journal : $ROOT/results/distributed/security_log.jsonl"
