import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
from simulator.simulator import TemperatureControlSystem
from ml.detector import MLThreatDetector
from integration.spark_process import SparkSecurityLayer


def make_request(data, ml):
    # spark json, ML fields left out if no ML
    req = {
        "Command": data["command"],
        "Authorized": bool(data["authorized"]),
        "Message_Valid": bool(data["message_valid"]),
        "Sequence_Number": int(data["sequence_number"]),
        "Requested_Temperature": data["requested_temperature"],
        "Source": data["source"],
    }
    if ml is not None:
        req["Classification"] = ml["classification"].upper()
        req["Threat_Score"]  = float(ml["threat_score"])
        req["Confidence"] = float(ml["confidence"])
    return req


class LiveSystem:
    # sim -> ML -> SPARK -> run only if ACCEPT

    def __init__(self, use_ml=True, use_spark=True, detector=None, log_file=None):
        self.sim = TemperatureControlSystem()
        self.use_ml=use_ml
        self.use_spark = use_spark

        if use_ml:
            self.ml = detector or MLThreatDetector()
        else :
            self.ml = None

        if use_spark:
            self.spark = SparkSecurityLayer(stateful=True)
        else:
            self.spark = None

        self.next_seq = 1
        self.prev_cmd = "NONE"
        self.prev_state = "STOPPED"
        self.recent = []     # 1 = bad cmd
        self.log = []
        self.spark_down = False

        # security log file, one json line per command
        self.log_file = log_file
        if log_file :
            Path(log_file).parent.mkdir(parents=True, exist_ok=True)
            open(log_file, "w").close()     # fresh file each run


    def handle(self, command, source="authorized_user", value=None, seq=None, gap=3.0, valid=1):
        t0 = time.perf_counter()

        if seq is None:
            seq = self.next_seq
            self.next_seq += 1

        self.sim.generate_temperature()
        state = self.sim.system_state
        auth = 1 if source == "authorized_user" else 0

        data = {
            "time_since_previous_command": gap,
            "sequence_number": seq,
            "source": source,
            "command": command,
            "previous_command": self.prev_cmd,
            "requested_temperature": value,
            "current_temperature": self.sim.current_temperature,
            "target_temperature": self.sim.target_temperature,
            "previous_state": self.prev_state,
            "system_state": state,
            "authorized": auth,
            "message_valid": valid,
            "recent_rejections": sum(self.recent[-10:]),
        }

        # step 1 - ML (advisory only)
        ml = None
        ml_ms = 0.0
        if self.use_ml:
            t1 = time.perf_counter()
            ml = self.ml.analyze(data)
            ml_ms = (time.perf_counter() - t1) * 1000

        # step 2 - SPARK has the last word
        spark_ms = 0.0
        if self.use_spark:
            req = make_request(data, ml)   # stateful spark keeps seq + state
            t2 = time.perf_counter()
            try:
                if self.spark_down:
                    raise RuntimeError("spark is down")
                res = self.spark.decide(req)
                accepted = res["accepted"]
                reason = res["reason"]
            except Exception:
                # no spark = no decision, so reject all (fail closed)
                self.spark_down = True
                res = {}
                accepted = False
                reason = "SPARK_UNAVAILABLE"
                self.sim.system_state = "STOPPED"
            spark_ms = (time.perf_counter() - t2) * 1000
        else:
            # ML only, no rules at all
            accepted = ml["classification"] == "normal"
            reason = "ML_NORMAL" if accepted else "ML_SUSPICIOUS"
            res = {}

        # step 3 - sim only acts on ACCEPT
        executed = False
        if accepted:
            self.sim.process_command(command, source=source, value=value)
            executed = True

        # spark can force safe state, keep sim in sync
        if res.get("safe_mode"):
            self.sim.system_state = "STOPPED"

        self.prev_cmd = command
        self.prev_state = state
        # same meaning as training data (sim rule check)
        self.recent.append(0 if self.rule_ok(command, state, value) else 1)

        rec = {
            "seq": seq,
            "source": source,
            "command": command,
            "value": value,
            "ml_class": ml["classification"] if ml else "n/a",
            "threat_score": ml["threat_score"] if ml else None,
            "decision": "ACCEPT" if accepted else "REJECT",
            "reason": reason,
            "executed": executed,
            "state_after": self.sim.system_state,
            "safe_mode": bool(res.get("safe_mode", False)),
            "spark_down": self.spark_down,
            "ml_ms": ml_ms,
            "spark_ms": spark_ms,
            "total_ms": (time.perf_counter() - t0) * 1000,
        }
        self.log.append(rec)

        if self.log_file :
            line = dict(rec, time=datetime.now().isoformat())
            with open(self.log_file, "a") as f:
                f.write(json.dumps(line) + "\n")

        return rec


    def rule_ok(self, command, state, value):
        if command == "SET_TEMPERATURE" :
            return value is not None and 10.0 <= value <= 35.0
        if command == "START":
            return state == "STOPPED"
        if command == "STOP":
            return state == "RUNNING"
        return True


    def close(self):
        if self.spark:
            try:
                self.spark.close()
            except Exception:
                pass    # process already dead

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def show(r):
    print(f"{r['seq']:4} {r['source']:17} {r['command']:15} ML={r['ml_class']:10} {r['decision']:6} {r['reason']:22} run={r['executed']}")


if __name__ == "__main__":
    print("live sim - normal then attacks")
    print("-" * 95)

    log_path = Path(__file__).resolve().parent.parent / "results" / "security_log.jsonl"

    with LiveSystem(log_file=log_path) as s:
        show(s.handle("START", gap=2.0))
        show(s.handle("STATUS", gap=3.1))
        show(s.handle("SET_TEMPERATURE", value=24.5, gap=2.2))
        show(s.handle("STATUS", gap=4.0))
        print("--- replay (old seq 2) ---")
        show(s.handle("STATUS", seq=2, gap=3.0))
        print("--- unauthorized ---")
        show(s.handle("STOP", source="unauthorized_user", gap=2.5))
        print("--- flooding ---")
        for i in range(8):
            show(s.handle("STATUS", gap=0.01))
        print("--- bad temp ---")
        show(s.handle("SET_TEMPERATURE", value=80.0, gap=3.0))
        print("-" * 95)
        print("final state:", s.sim.system_state, "| target:", s.sim.target_temperature)
        print("log saved to:", log_path)
