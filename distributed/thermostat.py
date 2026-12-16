"""
Machine 1 - Thermostat / temperature sensor (client process).

Every PERIOD seconds: reads the room temperature, adds sensor noise,
sends the reading to the controller, then waits for the next period.
"""

import random
import time

import os

from common import Logger, connect, send

PERIOD = 1.0
NOISE = 0.05

log = Logger("thermostat")


if __name__ == "__main__":
    log(f"demarrage (pid {os.getpid()}) : periode d'acquisition {PERIOD} s, bruit +/-{NOISE} C")
    connect("thermostat", "environment", log)
    connect("thermostat", "controller", log)
    try:
        while True:
            try:
                room = send("thermostat", "environment", {"type": "READ"}, label="lecture")["temperature"]
                reading = round(room + random.uniform(-NOISE, NOISE), 2)
                reply = send("thermostat", "controller",
                             {"type": "TEMP_READING", "temperature": reading},
                             label=f"TEMP {reading:.1f} C")
                log(f"mesure {reading:.2f} C -> envoyee au controleur")
            except ConnectionError as e:
                log(f"echec d'envoi ({e}), nouvel essai")
            time.sleep(PERIOD)
    except KeyboardInterrupt:
        log("arret du capteur (Ctrl+C)")
