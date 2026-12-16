"""
Physical environment (the room). Not a computer: it models the thermal
behaviour that the sensor measures and the actuator changes.

Model (time is accelerated, 1 real second = 1 simulated minute):
    dT/dt = (T_outside - T) / TAU  +  P * mode
    mode = +1 (heating), -1 (cooling), 0 (off)

Messages:
    {"type": "READ"}                      -> {"temperature": 18.02}
    {"type": "SET_MODE", "mode": "HEAT"}  -> {"ok": true}
"""

import json
import threading
import time

from common import Logger, listening, reply_label, serve

T_OUTSIDE = 12.0     # outdoor temperature (C)
TAU = 60.0           # heat-loss time constant (s)
POWER = 0.6          # heating/cooling power (C per s)
TICK = 0.2           # physics step (s)

log = Logger("environment")
state = {"temperature": 18.0, "mode": "OFF"}
lock = threading.Lock()
MODES = {"OFF": 0, "HEAT": 1, "COOL": -1}


def physics():
    last_print = 0.0
    while True:
        time.sleep(TICK)
        with lock:
            t = state["temperature"]
            dt = (T_OUTSIDE - t) / TAU + POWER * MODES[state["mode"]]
            state["temperature"] = t + dt * TICK
            now = time.time()
            if now - last_print >= 2.0:
                log(f"temperature de la piece {state['temperature']:.2f} C (mode {state['mode']})")
                last_print = now


def handle(line):
    msg = json.loads(line)
    with lock:
        if msg["type"] == "READ":
            return {"temperature": round(state["temperature"], 2)}
        if msg["type"] == "SET_MODE":
            state["mode"] = msg["mode"]
            log(f"effet de l'actionneur : mode {msg['mode']}")
            reply_label("environment", "actuator", "ok")
            return {"ok": True}
    return {"error": "unknown message"}


if __name__ == "__main__":
    log(f"demarrage : piece a {state['temperature']:.1f} C, exterieur {T_OUTSIDE} C")
    threading.Thread(target=physics, daemon=True).start()
    server = serve("environment", handle)
    listening(log, "environment")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("arret du processus demande (Ctrl+C) : le port est ferme")
