"""
Machine 7 - Ada/SPARK security unit (server process).

Network front-end of the compiled, formally verified Ada/SPARK program
(spark/bin/spark_security_main --stateful). The decision itself is made
by the Ada code: this process only forwards each request to it over
stdin/stdout and returns the answer.

SPARK keeps its own copy of the last accepted sequence number, the
system state and the safe-state counter, so it never has to trust the
controller for the values that replay and transition checks rely on.

Messages:
    {"type": "DECIDE", "request": {...}} ->
        {"decision": "ACCEPT", "reason": "VALID_COMMAND", "safe_mode": false, ...}
"""

import json
import threading
import time

from common import Logger, listening, reply_label, serve
from integration.spark_process import SparkSecurityLayer

log = Logger("spark")
lock = threading.Lock()


def handle(line):
    msg = json.loads(line)
    if msg.get("type") != "DECIDE":
        return {"error": "unknown message"}
    req = msg["request"]
    t0 = time.perf_counter()
    with lock:
        res = spark.decide(req)
    res["decision_ms"] = round((time.perf_counter() - t0) * 1000, 3)
    ml = req.get("Classification", "INDISPONIBLE")
    log(f"{req['Command']:<15} seq={req['Sequence_Number']} autorise={req['Authorized']} "
        f"valide={req['Message_Valid']} ML={ml} -> {res['decision']} {res['reason']}"
        + ("  [ETAT SUR]" if res.get("safe_mode") else ""))
    reply_label("spark", "controller", f"{res['decision']} {res['reason']}")
    return res


if __name__ == "__main__":
    log("demarrage du programme Ada/SPARK verifie (mode avec etat)")
    spark = SparkSecurityLayer(stateful=True)
    server = serve("spark", handle)
    listening(log, "spark")
    log("en attente des demandes de decision")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("arret du processus demande (Ctrl+C) : le port est ferme")
