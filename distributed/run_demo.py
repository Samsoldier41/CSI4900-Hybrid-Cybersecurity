"""
Starts every machine of the distributed simulator as a separate process
and plays the demonstration scenarios:

    A. normal operation (heating up to the setpoint, user commands)
    B. cyberattacks that the ML misses and SPARK blocks
    C. hybrid architecture: flooding detected by the ML, rejected by SPARK,
       safe state, recovery by the legitimate user
    D. ML unit failure: SPARK's rules decide alone
    E. SPARK unit failure: fail closed

Each machine writes its own log in results/distributed/<machine>.log,
every message is traced in trace.jsonl and every decision is written to
security_log.jsonl.

Usage:  python distributed/run_demo.py            (all scenarios)
        python distributed/run_demo.py --fast     (shorter waits, for tests)
"""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import LOG_DIR, SECURITY_LOG, mark_scenario, wait_for  # noqa: E402

PY = sys.executable
FAST = "--fast" in sys.argv
procs = {}


def start(machine, script, port_name=None):
    procs[machine] = subprocess.Popen([PY, str(HERE / script)])
    if port_name and not wait_for(port_name):
        raise SystemExit(f"{machine} did not start")


def stop(machine):
    p = procs.pop(machine)
    p.terminate()
    p.wait()


def user(*args):
    subprocess.run([PY, str(HERE / "user_station.py"), *map(str, args)], check=True)


def attacker(name):
    subprocess.run([PY, str(HERE / "attacker.py"), name], check=True)


def pause(seconds):
    # fast mode keeps >= 3 s between user commands (training gaps are 1-5 s;
    # at 1.5 s the ML may flag the recovery STATUS and the safe state never ends)
    time.sleep(min(seconds, 3) if FAST else seconds)


def banner(text):
    print("\n" + "=" * 78 + f"\n  {text}\n" + "=" * 78, flush=True)
    mark_scenario(text)


def recover():
    banner("RETOUR A LA NORMALE PAR L'UTILISATEUR LEGITIME")
    for _ in range(6):             # each accepted STATUS clears one rejection
        user("STATUS")
        pause(3)
    user("START")
    pause(4)


def main():
    shutil.rmtree(LOG_DIR, ignore_errors=True)
    LOG_DIR.mkdir(parents=True)

    banner("DEMARRAGE DES MACHINES")
    start("environment", "environment.py", "environment")
    start("actuator", "actuator.py", "actuator")
    start("ml", "ml_unit.py", "ml")
    start("spark", "spark_unit.py", "spark")
    start("controller", "controller.py", "controller")
    start("thermostat", "thermostat.py")
    pause(3)

    banner("A. FONCTIONNEMENT NORMAL")
    user("INFO")
    user("START")
    pause(9)                       # the heater warms the room up to 22 C
    user("INFO")
    user("SET_TEMPERATURE", 24)
    pause(6)
    user("STATUS")

    banner("B. CYBERATTAQUES : LE ML NE LES VOIT PAS, SPARK LES BLOQUE")
    for name in ("replay", "bad_temp", "bad_transition", "unauthorized"):
        attacker(name)
        pause(2.5)
    banner("B2. MESSAGE MALFORME")
    attacker("malformed")          # 5th rejection in a row -> safe state
    pause(2.5)
    user("INFO")
    recover()

    banner("C. ARCHITECTURE HYBRIDE : INONDATION DETECTEE PAR LE ML")
    attacker("flooding")
    pause(2)
    user("INFO")
    recover()

    banner("D. DEFAILLANCE DE L'UNITE ML")
    stop("ml")
    user("SET_TEMPERATURE", 23)    # accepted by the rules alone
    pause(3)
    attacker("bad_temp")           # still rejected without ML
    pause(2)
    start("ml", "ml_unit.py", "ml")

    banner("E. DEFAILLANCE DE L'UNITE SPARK")
    stop("spark")
    user("STATUS")                 # fail closed
    pause(3)
    user("INFO")

    banner("FIN : RESUME DU JOURNAL DE SECURITE")
    rows = [json.loads(l) for l in open(SECURITY_LOG)]
    for r in rows:
        print(f"  {r['client']:<9} {r['command']:<16} seq={r['seq']:<4} ML={r['ml_class']:<12}"
              f" -> {r['decision']:<6} {r['reason']}")
    acc = sum(r["decision"] == "ACCEPT" for r in rows)
    print(f"\n  {len(rows)} commandes, {acc} acceptees, {len(rows) - acc} rejetees")
    print(f"  journaux : {LOG_DIR}")

    for m in list(procs):
        stop(m)


if __name__ == "__main__":
    try:
        main()
    finally:
        for p in procs.values():
            p.terminate()
