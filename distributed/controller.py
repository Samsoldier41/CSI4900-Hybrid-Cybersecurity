"""
Machine 2 - Controller (server process): the embedded temperature
controller that the security architecture protects.

It receives:
  * TEMP_READING from the sensor  -> regulation (heat / cool / off),
    then ACTUATE to the actuator when the mode must change;
  * COMMAND from a client (user or attacker) -> security pipeline:
        1. send the event to the ML unit (advice),
        2. send the command and the ML result to the SPARK unit,
        3. execute the command only if SPARK accepts it,
        4. write the decision to the security log,
        5. reply to the client;
  * INFO from a client -> read-only telemetry (temperature, setpoint,
    state, last accepted sequence number).

Failure handling:
  * ML unit unreachable  -> the request is sent to SPARK without ML
    fields; SPARK's deterministic rules decide alone.
  * SPARK unit unreachable -> fail closed: every command is rejected,
    the system is stopped and the heater switched off.
"""

import json
import threading
import time
from datetime import datetime

from common import NAMES, SECURITY_LOG, Logger, connect, listening, reply_label, send, serve

AUTHORIZED_SOURCES = {"authorized_user"}
COMMANDS = {"START", "STOP", "STATUS", "SET_TEMPERATURE"}
HYSTERESIS = 0.5

log = Logger("controller")
lock = threading.RLock()

st = {
    "system_state": "STOPPED",
    "setpoint": 22.0,
    "temperature": None,
    "heater": "OFF",
    "safe_mode": False,
    "last_sequence": 0,
    "spark_down": False,
}


# ---------------------------------------------------------------- regulation

def desired_mode(temp):
    if st["system_state"] != "RUNNING" or st["safe_mode"] or temp is None:
        return "OFF"
    sp = st["setpoint"]
    if st["heater"] == "HEAT":
        return "HEAT" if temp < sp else "OFF"
    if st["heater"] == "COOL":
        return "COOL" if temp > sp else "OFF"
    if temp < sp - HYSTERESIS:
        return "HEAT"
    if temp > sp + HYSTERESIS:
        return "COOL"
    return "OFF"


def regulate():
    mode = desired_mode(st["temperature"])
    if mode == st["heater"]:
        return
    temp = st["temperature"]
    why = {"HEAT": f"{temp:.2f} C < consigne {st['setpoint']:.1f} C -> chauffage necessaire",
           "COOL": f"{temp:.2f} C > consigne {st['setpoint']:.1f} C -> refroidissement necessaire",
           "OFF": ("consigne atteinte -> arret de l'actionneur" if st["system_state"] == "RUNNING"
                   else "systeme arrete -> arret de l'actionneur")}[mode]
    log(f"decision de regulation : {why}")
    try:
        r = send("controller", "actuator", {"type": "ACTUATE", "mode": mode}, label=f"ACTUATE {mode}")
        st["heater"] = r["state"]
        log(f"actionneur confirme : etat {r['state']}")
    except ConnectionError as e:
        log(f"actionneur injoignable : {e}")


# ---------------------------------------------------------------- security pipeline

def parse_command(msg):
    """Returns (command, source, seq, value, message_valid)."""
    command = msg.get("command")
    source = msg.get("source", "unknown")
    seq = msg.get("seq")
    value = msg.get("value")
    valid = (command in COMMANDS and isinstance(seq, int) and seq >= 0
             and (value is None or isinstance(value, (int, float))))
    if command == "SET_TEMPERATURE" and value is None:
        valid = False
    if not valid:
        command = command if command in COMMANDS else "STATUS"
        seq = seq if isinstance(seq, int) and seq >= 0 else 0
        value = value if isinstance(value, (int, float)) else None
    return command, str(source), seq, value, valid


def spark_request(command, source, seq, value, valid, authorized, ml):
    req = {
        "Command": command,
        "Authorized": authorized,
        "Message_Valid": valid,
        "Sequence_Number": seq,
        "Requested_Temperature": value,
        "Source": source,
    }
    if ml is not None:
        req["Classification"] = ml["classification"].upper()
        req["Threat_Score"] = float(ml["threat_score"])
        req["Confidence"] = float(ml["confidence"])
    return req


def execute(command, value):
    if command == "START":
        st["system_state"] = "RUNNING"
        return "systeme demarre (RUNNING)"
    if command == "STOP":
        st["system_state"] = "STOPPED"
        return "systeme arrete (STOPPED)"
    if command == "SET_TEMPERATURE":
        st["setpoint"] = float(value)
        return f"nouvelle consigne {value:.1f} C"
    return f"etat envoye : {st['system_state']}, {st['temperature']} C, consigne {st['setpoint']} C"


def process_command(msg, client, malformed=False):
    t0 = time.perf_counter()
    if malformed:
        command, source, seq, value, valid = "STATUS", "unknown", 0, None, False
        log(f"<- {NAMES.get(client, client)} : message illisible (JSON invalide)")
    else:
        command, source, seq, value, valid = parse_command(msg)
        shown = f"{command} {value}" if value is not None else command
        log(f"<- {NAMES.get(client, client)} : {shown} (seq {seq}, source {source})")
    authorized = source in AUTHORIZED_SOURCES

    # 1. ML unit: advice only
    event = {"time": time.time(), "command": command, "source": source, "sequence_number": seq,
             "value": value, "current_temperature": st["temperature"] or 0.0,
             "target_temperature": st["setpoint"], "system_state": st["system_state"],
             "authorized": int(authorized), "message_valid": int(valid)}
    ml = None
    t_ml = time.perf_counter()
    try:
        ml = send("controller", "ml", {"type": "ANALYZE", "event": event}, label=f"ANALYZE {command}")
        log(f"   avis ML : {ml['classification'].upper()} (score {ml['threat_score']:.2f})")
    except ConnectionError:
        log("   unite ML injoignable -> SPARK decidera avec les regles seules")
    ml_ms = (time.perf_counter() - t_ml) * 1000

    # 2. SPARK unit: final decision
    req = spark_request(command, source, seq, value, valid, authorized, ml)
    t_sp = time.perf_counter()
    try:
        res = send("controller", "spark", {"type": "DECIDE", "request": req}, label=f"DECIDE {command}")
        decision, reason = res["decision"], res["reason"]
        was_safe, st["safe_mode"] = st["safe_mode"], bool(res.get("safe_mode"))
        if st["safe_mode"] and not was_safe:
            log("   ENTREE EN ETAT SUR (5 rejets recents) : systeme arrete, seul STATUS est accepte")
        if was_safe and not st["safe_mode"]:
            log("   SORTIE DE L'ETAT SUR : les commandes normales sont de nouveau acceptees")
        st["last_sequence"] = res.get("last_sequence", st["last_sequence"])
        st["spark_down"] = False
    except ConnectionError:
        decision, reason = "REJECT", "SPARK_UNAVAILABLE"
        st["spark_down"] = True
        st["system_state"] = "STOPPED"
        log("   unite SPARK injoignable -> REJET par defaut (fail closed), arret du systeme")
    spark_ms = (time.perf_counter() - t_sp) * 1000

    # 3. execute only accepted commands
    if decision == "ACCEPT":
        effect = execute(command, value)
        log(f"   decision SPARK : ACCEPT ({reason}) -> {effect}")
    else:
        log(f"   decision SPARK : REJECT ({reason}) -> commande NON executee, ecrite au journal de securite")
    if st["safe_mode"]:
        st["system_state"] = "STOPPED"
    regulate()

    record = {
        "time": datetime.now().isoformat(timespec="milliseconds"), "client": client,
        "command": command, "value": value, "seq": seq, "source": source,
        "message_valid": valid, "authorized": authorized,
        "ml_class": ml["classification"] if ml else "unavailable",
        "threat_score": ml["threat_score"] if ml else None,
        "decision": decision, "reason": reason, "safe_mode": st["safe_mode"],
        "state_after": st["system_state"],
        "ml_ms": round(ml_ms, 3), "spark_ms": round(spark_ms, 3),
        "total_ms": round((time.perf_counter() - t0) * 1000, 3),
    }
    with open(SECURITY_LOG, "a") as f:
        f.write(json.dumps(record) + "\n")

    reply_label("controller", client, f"{decision} {reason}")
    return {"decision": decision, "reason": reason, "ml": ml, "state": st["system_state"],
            "setpoint": st["setpoint"], "temperature": st["temperature"],
            "safe_mode": st["safe_mode"], "latency_ms": record["total_ms"]}


# ---------------------------------------------------------------- dispatcher

def handle(line):
    try:
        msg = json.loads(line)
        if not isinstance(msg, dict):
            raise ValueError
    except ValueError:
        with lock:
            # trace only: an unreadable message has no sender field; in the
            # demo only the attacker sends them
            return process_command(None, "attacker", malformed=True)

    kind = msg.get("type")
    with lock:
        if kind == "TEMP_READING":
            st["temperature"] = msg["temperature"]
            log(f"<- M1 CAPTEUR : {msg['temperature']:.2f} C (consigne {st['setpoint']:.1f} C, "
                f"{st['system_state']}, actionneur {st['heater']})")
            regulate()
            return {"ok": True}
        if kind == "INFO":
            client = msg.get("client", "user")
            reply_label("controller", client, "INFO")
            return {k: st[k] for k in ("temperature", "setpoint", "system_state", "heater",
                                        "safe_mode", "last_sequence")}
        if kind == "COMMAND":
            return process_command(msg, msg.get("client", "user"))
    return {"error": "unknown message type"}


if __name__ == "__main__":
    log(f"demarrage : etat {st['system_state']}, consigne {st['setpoint']} C, "
        f"sources autorisees {sorted(AUTHORIZED_SOURCES)}")
    server = serve("controller", handle)
    listening(log, "controller")
    for peer in ("environment", "actuator", "ml", "spark"):
        connect("controller", peer, log, timeout=5.0)
    log("pret : en attente du capteur et des postes clients")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("arret du processus demande (Ctrl+C) : le port est ferme")
