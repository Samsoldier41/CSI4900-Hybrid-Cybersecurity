"""
Machine 3 - Heating / cooling actuator (server process).

Waits for commands from the controller, applies them to the physical
environment and reports its new state back to the controller.

Messages:
    {"type": "ACTUATE", "mode": "HEAT" | "COOL" | "OFF"} -> {"state": "HEAT"}
"""

import json

from common import Logger, connect, listening, reply_label, send, serve

log = Logger("actuator")
current = {"mode": "OFF"}
LABELS = {"HEAT": "CHAUFFAGE ACTIVE", "COOL": "REFROIDISSEMENT ACTIVE", "OFF": "ARRET"}


def handle(line):
    msg = json.loads(line)
    if msg.get("type") != "ACTUATE" or msg.get("mode") not in LABELS:
        return {"error": "unknown command"}
    mode = msg["mode"]
    log(f"commande recue du controleur : {mode} -> {LABELS[mode]}")
    send("actuator", "environment", {"type": "SET_MODE", "mode": mode}, label=f"effet {mode}")
    current["mode"] = mode
    reply_label("actuator", "controller", f"etat = {mode}")
    log(f"nouvel etat communique au controleur : {mode}")
    return {"state": mode}


if __name__ == "__main__":
    log("demarrage : etat initial OFF")
    server = serve("actuator", handle)
    listening(log, "actuator")
    connect("actuator", "environment", log)
    log("en attente des commandes du controleur")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("arret du processus demande (Ctrl+C) : le port est ferme")
