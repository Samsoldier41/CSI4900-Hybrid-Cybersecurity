import sys
import random
import time
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.append(str(Path(__file__).resolve().parent.parent))
from integration.live_simulation import LiveSystem
from integration.spark_process import SparkSecurityLayer
from ml.detector import MLThreatDetector

ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS = ROOT_DIR / "results"
RESULTS.mkdir(exist_ok=True)

ATTACKS = ["replay", "unauthorized", "flooding", "bad_temp", "bad_transition", "malformed"]

# name, use_ml, use_spark, patient operator
CONFIGS = [
    ("ML only", True, False, True),
    ("SPARK only", False, True, True),
    ("Hybrid ML + SPARK", True, True, True),
    ("Hybrid (stubborn operator)", True, True, False),
]


def make_stream(blocks=60, seed=7):
    rng = random.Random(seed)
    stream = []

    for b in range(blocks):
        for _ in range(rng.randint(6, 10)):
            stream.append(("normal", rng.random(), rng.random(), rng.random()))

        kind = ATTACKS[b % len(ATTACKS)]
        if kind == "flooding":
            how_many = rng.randint(8, 15)
        else :
            how_many = rng.randint(1, 3)

        for _ in range(how_many):
            stream.append((kind, rng.random(), rng.random(), rng.random()))

    return stream


def build_cmd(kind, u1, u2, u3, state, used, safe=False):
    # same random numbers for every config = fair
    cmd = {"command": "STATUS", "source": "authorized_user", "value": None,
           "seq": None, "gap": 1.0 + 4.0 * u1, "valid": 1}
    temp = round(18 + 8 * u3, 1)

    if kind == "normal":
        if safe:
            pass      # patient operator: only STATUS until safe mode clears
        elif state == "STOPPED":
            cmd["command"] = "START" if u2 < 0.6 else ("SET_TEMPERATURE" if u2 < 0.8 else "STATUS")
        else:
            cmd["command"] = "STATUS" if u2 < 0.55 else ("SET_TEMPERATURE" if u2 < 0.85 else "STOP")
        if cmd["command"] == "SET_TEMPERATURE":
            cmd["value"] = temp

    elif kind == "replay":
        if len(used) > 0:
            cmd["seq"] = used[int(u2 * len(used))]
        else:
            cmd["seq"] = 0

    elif kind == "unauthorized":
        cmd["source"] = "unauthorized_user"
        cmd["command"] = ["START", "STOP", "STATUS", "SET_TEMPERATURE"][int(u2 * 4)]
        if cmd["command"] == "SET_TEMPERATURE":
            cmd["value"] = temp

    elif kind == "flooding":
        cmd["gap"] = 0.001 + 0.049 * u1

    elif kind == "bad_temp":
        cmd["command"] = "SET_TEMPERATURE"
        cmd["value"] = [45.0, 5.0, -10.0, 80.0][int(u2 * 4)]

    elif kind == "bad_transition":
        cmd["command"] = "START" if state == "RUNNING" else "STOP"

    elif kind == "malformed":
        cmd["valid"] = 0

    return cmd


def run_config(name, use_ml, use_spark, stream, detector, patient=True):
    rows = []
    used = []
    safe = False

    with LiveSystem(use_ml, use_spark, detector) as s:
        start = time.perf_counter()

        for kind, u1, u2, u3 in stream:
            c = build_cmd(kind, u1, u2, u3, s.sim.system_state, used, safe and patient)
            r = s.handle(c["command"], c["source"], c["value"], c["seq"], c["gap"], c["valid"])
            safe = r["safe_mode"]

            if r["decision"] == "ACCEPT":
                used.append(r["seq"])

            r["config"] = name
            r["kind"] = kind
            r["is_attack"] = 0 if kind == "normal" else 1
            rows.append(r)

        elapsed = time.perf_counter() - start

    return pd.DataFrame(rows), elapsed


def get_metrics(df):
    att = df["is_attack"] == 1
    rej = df["decision"] == "REJECT"

    tp = int((att & rej).sum())
    fn = int((att & ~rej).sum())
    fp = int((~att & rej).sum())
    tn = int((~att & ~rej).sum())

    acc = (tp + tn) / len(df)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    return {"TP": tp, "FN": fn, "FP": fp, "TN": tn,
            "Accuracy": acc, "Precision": prec, "Recall": rec, "F1": f1,
            "FPR": fp / (fp + tn) if (fp + tn) else 0.0,
            "FNR": fn / (fn + tp) if (fn + tp) else 0.0}


def failure_tests():
    # what if ML is missing / broken / lying
    base = {"Command": "STATUS", "Authorized": True, "Message_Valid": True,
            "Sequence_Number": 10, "Previous_Sequence": 9,
            "Requested_Temperature": None, "Current_State": "RUNNING"}
    good_ml = {"Classification": "NORMAL", "Threat_Score": 0.1, "Confidence": 0.9}

    cases = [
        ("ML unavailable, valid command", {}, {}, "ACCEPT"),
        ("ML score out of range (7.0)", {"Classification": "NORMAL", "Threat_Score": 7.0, "Confidence": 0.9}, {}, "REJECT"),
        ("ML class vs score mismatch", {"Classification": "SUSPICIOUS", "Threat_Score": 0.1, "Confidence": 0.9}, {}, "REJECT"),
        ("ML says NORMAL, unauthorized", good_ml, {"Authorized": False}, "REJECT"),
        ("ML says NORMAL, temp 80 C", good_ml, {"Command": "SET_TEMPERATURE", "Requested_Temperature": 80}, "REJECT"),
        ("ML says NORMAL, replayed seq", good_ml, {"Sequence_Number": 5}, "REJECT"),
        ("ML says SUSPICIOUS (valid cmd)", {"Classification": "SUSPICIOUS", "Threat_Score": 0.9, "Confidence": 0.9}, {}, "REJECT"),
    ]

    out = []
    with SparkSecurityLayer(stateful=False) as spark:
        for name, ml, change, want in cases:
            req = dict(base)
            req.update(ml)
            req.update(change)
            res = spark.decide(req)
            out.append({"test": name, "expected": want, "actual": res["decision"],
                        "reason": res["reason"], "ml_status": res.get("ml_status"),
                        "pass": res["decision"] == want})
    return pd.DataFrame(out)


def main():
    stream = make_stream()
    detector = MLThreatDetector()
    print(f"events in stream: {len(stream)}")

    all_rows = []
    summary = []
    perf = []

    for name, use_ml, use_spark, patient in CONFIGS:
        print(f"running {name} ...")
        df, elapsed = run_config(name, use_ml, use_spark, stream, detector, patient)
        all_rows.append(df)

        m = get_metrics(df)
        m["Config"] = name
        summary.append(m)

        perf.append({"Config": name,
                     "ML ms": df["ml_ms"].mean(),
                     "SPARK ms": df["spark_ms"].mean(),
                     "End-to-end ms": df["total_ms"].mean(),
                     "Throughput cmd/s": len(df) / elapsed})

    log = pd.concat(all_rows, ignore_index=True)
    log.to_csv(RESULTS / "event_log.csv", index=False)

    summary = pd.DataFrame(summary).set_index("Config")
    perf = pd.DataFrame(perf).set_index("Config")
    summary.to_csv(RESULTS / "config_comparison.csv")
    perf.to_csv(RESULTS / "performance.csv")

    pd.set_option("display.width", 200)
    print("\n=== OVERALL (attack = positive, reject = predicted positive) ===")
    print(summary.round(4).to_string())

    # per kind - attacks: % blocked, normal: % accepted
    kinds = ["normal"] + ATTACKS
    per = pd.DataFrame(index=kinds)
    for name, _, _, _ in CONFIGS:
        d = log[log["config"] == name]
        col = []
        for k in kinds:
            sub = d[d["kind"] == k]
            if k == "normal":
                col.append((sub["decision"] == "ACCEPT").mean())
            else:
                col.append((sub["decision"] == "REJECT").mean())
        per[name] = col
    per.insert(0, "events", [int((log[log["config"] == "ML only"]["kind"] == k).sum()) for k in kinds])
    per.to_csv(RESULTS / "per_attack_type_by_config.csv")

    print("\n=== PER TRAFFIC TYPE (normal = % accepted, attacks = % blocked) ===")
    print(per.round(3).to_string())

    # ML missed but SPARK blocked
    h = log[log["config"] == "Hybrid ML + SPARK"]
    missed = h[(h["is_attack"] == 1) & (h["ml_class"] == "normal") & (h["decision"] == "REJECT")]
    print("\n=== Attacks ML called normal but SPARK blocked (hybrid run) ===")
    print(missed["kind"].value_counts().to_string() if len(missed) else "none")
    print("total:", len(missed), "of", int((h["is_attack"] == 1).sum()), "attacks")

    wrong = h[(h["is_attack"] == 0) & (h["decision"] == "REJECT")]
    print("\n=== Valid commands wrongly rejected (hybrid run) ===")
    print(wrong["reason"].value_counts().to_string() if len(wrong) else "none")

    leaked = log[(log["is_attack"] == 1) & (log["decision"] == "ACCEPT")]
    print("\n=== Malicious commands wrongly ACCEPTED ===")
    print(leaked.groupby(["config", "kind"]).size().to_string() if len(leaked) else "none")

    print("\n=== PERFORMANCE ===")
    print(perf.round(3).to_string())

    print("\n=== FAILURE HANDLING (ML missing / invalid / lying) ===")
    ft = failure_tests()
    ft.to_csv(RESULTS / "failure_handling.csv", index=False)
    print(ft.to_string(index=False))

    # chart
    fig, ax = plt.subplots(1, 2, figsize=(15, 5))
    summary[["Accuracy", "Precision", "Recall", "F1"]].T.plot.bar(ax=ax[0], rot=0)
    ax[0].set_title("Overall metrics by configuration")
    ax[0].set_ylim(0, 1.05)
    per.drop(columns="events").plot.bar(ax=ax[1], rot=30)
    ax[1].set_title("Blocked % (attacks) / Accepted % (normal)")
    ax[1].set_ylim(0, 1.05)
    plt.tight_layout()
    plt.savefig(RESULTS / "config_comparison.png", dpi=130)
    print("\nsaved csv + png in results/")


if __name__ == "__main__":
    random.seed(42)   # simulated sensor noise, fixed for reproducibility
    main()
