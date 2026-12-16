"""
Machine 4 - Legitimate user workstation (client process).

The user consults the current temperature (INFO, read-only) and sends
START, STOP, STATUS or SET_TEMPERATURE. Each command carries the next
sequence number, read from the controller's telemetry just before
sending. The reply says whether the command was accepted or rejected.

Usage:
    python user_station.py                 interactive prompt
    python user_station.py START           one command
    python user_station.py SET_TEMPERATURE 24
"""

import os
import sys

from common import Logger, connect, send

SOURCE = "authorized_user"
log = Logger("user")


def info():
    return send("user", "controller", {"type": "INFO", "client": "user"}, label="INFO")


def show_info():
    i = info()
    temp = "?" if i["temperature"] is None else f"{i['temperature']:.2f}"
    log(f"temperature actuelle {temp} C | consigne {i['setpoint']:.1f} C | "
        f"etat {i['system_state']} | actionneur {i['heater']}"
        + (" | ETAT SUR" if i["safe_mode"] else ""))
    return i


def command(name, value=None):
    seq = info()["last_sequence"] + 1
    msg = {"type": "COMMAND", "client": "user", "source": SOURCE,
           "seq": seq, "command": name, "value": value}
    shown = f"{name} {value}" if value is not None else name
    log(f"envoi de {shown} (seq {seq})")
    r = send("user", "controller", msg, label=f"COMMAND {shown}")
    log(f"reponse : {r['decision']} ({r['reason']}) | etat {r['state']}, consigne {r['setpoint']} C"
        f" | {r['latency_ms']:.1f} ms")
    return r


def run(words):
    words = [w.upper() for w in words]
    if words[0] == "INFO":
        return show_info()
    if words[0] in ("SET", "SET_TEMPERATURE"):
        return command("SET_TEMPERATURE", float(words[1]))
    return command(words[0])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        run(sys.argv[1:])
        sys.exit()
    log(f"demarrage du poste utilisateur (pid {os.getpid()}), source {SOURCE}")
    connect("user", "controller", log)
    print("Commandes : info | start | stop | status | set 24 | quit")
    while True:
        try:
            words = input("utilisateur> ").split()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not words:
            continue
        if words[0].lower() == "quit":
            break
        try:
            run(words)
        except (ConnectionError, IndexError, ValueError) as e:
            log(f"erreur : {e}")
