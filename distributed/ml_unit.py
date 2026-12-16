"""
Machine 6 - AI detection unit (server process).

Monitors every command the controller receives, extracts the
behavioural features used during training (time since the previous
command, previous command and state, recent rule violations, ...),
runs the trained Random Forest and returns a classification, a threat
score and a confidence. It never decides: its result is only advice
for the Ada/SPARK unit.

Messages:
    {"type": "ANALYZE", "event": {...}} ->
        {"classification": "normal", "threat_score": 0.02, "confidence": 0.98, ...}
"""

import json
import threading
import time

from common import Logger, listening, reply_label, serve
from ml.detector import MLThreatDetector

log = Logger("ml")
lock = threading.Lock()

# monitoring history (same features as the training dataset)
history = {"last_time": None, "prev_cmd": "NONE", "prev_state": "STOPPED", "violations": []}


def rule_ok(command, state, value):
    # same definition of a "rejected command" as in the training data
    if command == "SET_TEMPERATURE":
        return value is not None and 10.0 <= value <= 35.0
    if command == "START":
        return state == "STOPPED"
    if command == "STOP":
        return state == "RUNNING"
    return True


def extract_features(ev):
    now = ev["time"]
    gap = 5.0 if history["last_time"] is None else now - history["last_time"]
    features = {
        "time_since_previous_command": gap,
        "sequence_number": ev["sequence_number"],
        "source": ev["source"],
        "command": ev["command"],
        "previous_command": history["prev_cmd"],
        "requested_temperature": ev["value"],
        "current_temperature": ev["current_temperature"],
        "target_temperature": ev["target_temperature"],
        "previous_state": history["prev_state"],
        "system_state": ev["system_state"],
        "authorized": ev["authorized"],
        "message_valid": ev["message_valid"],
        "recent_rejections": sum(history["violations"][-10:]),
    }
    history["last_time"] = now
    history["prev_cmd"] = ev["command"]
    history["prev_state"] = ev["system_state"]
    history["violations"].append(0 if rule_ok(ev["command"], ev["system_state"], ev["value"]) else 1)
    return features


def handle(line):
    msg = json.loads(line)
    if msg.get("type") != "ANALYZE":
        return {"error": "unknown message"}
    t0 = time.perf_counter()
    with lock:
        f = extract_features(msg["event"])
        result = detector.analyze(f)
    result["inference_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    log(f"{f['command']:<15} intervalle={f['time_since_previous_command']:.3f}s "
        f"source={f['source']} rejets_recents={f['recent_rejections']} "
        f"-> {result['classification'].upper()} (score {result['threat_score']:.2f})")
    reply_label("ml", "controller", f"{result['classification']} {result['threat_score']:.2f}")
    return result


if __name__ == "__main__":
    log("demarrage : chargement du modele Random Forest")
    detector = MLThreatDetector()
    server = serve("ml", handle)
    listening(log, "ml")
    log("en attente des evenements a analyser")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("arret du processus demande (Ctrl+C) : le port est ferme")
