import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
from integration.live_simulation import LiveSystem

checks = []     # (what, passed)


def step(s, want=None, **kw):
    r = s.handle(**kw)

    if want is None:
        tag = "--"
    elif r["decision"] == want:
        tag = "OK"
    else:
        tag = "UNEXPECTED"
        checks.append((kw["command"] + " should be " + want, False))

    if want is not None and tag == "OK":
        checks.append((kw["command"] + " " + want, True))

    print(f"  {kw['command']:15} src={r['source']:17} ML={r['ml_class']:10} score={r['threat_score']}")
    print(f"  -> {r['decision']} ({r['reason']}) | ran={r['executed']} | "
          f"sim: {s.sim.system_state}, target={s.sim.target_temperature}  [{tag}]")
    return r


def title(t):
    print()
    print("=" * 70)
    print(t)
    print("=" * 70)


if __name__ == "__main__":
    print("CSI 4900 demo - hybrid ML + Ada/SPARK")

    log_path = Path(__file__).resolve().parent.parent / "results" / "demo_security_log.jsonl"

    with LiveSystem(log_file=log_path) as s:

        title("1. Normal commands -> accepted, simulator acts")
        step(s, "ACCEPT", command="START", gap=2.0)
        step(s, "ACCEPT", command="STATUS", gap=3.2)
        step(s, "ACCEPT", command="SET_TEMPERATURE", value=24.5, gap=2.4)

        title("2. Replay attack (old sequence number) -> rejected")
        step(s, "REJECT", command="STATUS", seq=2, gap=3.0)

        title("3. Unauthorized source -> rejected, sim unchanged")
        step(s, "REJECT", command="STOP", source="unauthorized_user", gap=2.5)

        title("4. Flooding -> RF flags it, SPARK rejects")
        blocked = 0
        for i in range(6):
            r = step(s, command="STATUS", gap=0.01)
            if r["decision"] == "REJECT":
                blocked += 1
        print(f"  blocked {blocked}/6 flood commands")
        checks.append(("flood mostly blocked", blocked >= 4))

        title("5. Simulator follows the final decision")
        r = step(s, "REJECT", command="SET_TEMPERATURE", value=80.0, gap=3.0)
        checks.append(("bad temp never applied", s.sim.target_temperature == 24.5))

        if r["safe_mode"]:
            print("  SPARK is in safe mode -> simulator must be stopped")
            checks.append(("sim stopped in safe mode", s.sim.system_state == "STOPPED"))

        print("  operator sends STATUS until safe mode clears:")
        tries = 0
        while tries < 15:
            r = step(s, command="STATUS", gap=3.0 + tries * 0.3)
            tries += 1
            if not r["safe_mode"]:
                break
        print(f"  safe mode cleared after {tries} STATUS commands")
        checks.append(("safe mode cleared", not r["safe_mode"]))

        print()
        print("-" * 70)
        good = sum(1 for _, ok in checks if ok)
        print(f"{good}/{len(checks)} checks passed")
        for what, ok in checks:
            if not ok:
                print("  FAILED:", what)
        print("final sim state:", s.sim.system_state, "| target:", s.sim.target_temperature)
        print("security log:", log_path)
