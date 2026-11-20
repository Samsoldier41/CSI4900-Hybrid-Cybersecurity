import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
from integration.live_simulation import LiveSystem

checks = []


def step(s, label, want, **kw):
    r = s.handle(**kw)
    ok = r["decision"] == want
    checks.append(ok)

    print(f"  {kw['command']:15} src={r['source']:17} ML={r['ml_class']:10} "
          f"score={r['threat_score']}")
    print(f"  -> {r['decision']} ({r['reason']}) | ran={r['executed']} | "
          f"sim: {s.sim.system_state}, target={s.sim.target_temperature}  "
          f"[{'OK' if ok else 'UNEXPECTED'}]")
    return r


def title(t):
    print()
    print("=" * 70)
    print(t)
    print("=" * 70)


if __name__ == "__main__":
    print("CSI 4900 demo - hybrid ML + Ada/SPARK")

    with LiveSystem() as s:

        title("1. Normal commands -> accepted, simulator acts")
        step(s, "start", "ACCEPT", command="START", gap=2.0)
        step(s, "status", "ACCEPT", command="STATUS", gap=3.2)
        step(s, "settemp", "ACCEPT", command="SET_TEMPERATURE", value=24.5, gap=2.4)

        title("2. Replay attack (old sequence number) -> rejected")
        step(s, "replay", "REJECT", command="STATUS", seq=2, gap=3.0)

        title("3. Unauthorized source -> rejected, sim unchanged")
        step(s, "unauth", "REJECT", command="STOP", source="unauthorized_user", gap=2.5)

        title("4. Flooding -> RF flags it, SPARK rejects")
        for i in range(3):
            step(s, "flood", "REJECT", command="STATUS", gap=0.01)

        title("5. Simulator follows the final decision")
        print("  (flood pushed SPARK into safe state -> sim stopped)")
        step(s, "bad temp", "REJECT", command="SET_TEMPERATURE", value=80.0, gap=3.0)
        print("  operator sends STATUS until safe mode clears:")
        for i in range(6):
            step(s, "recover", "ACCEPT", command="STATUS", gap=3.0 + i * 0.3)

        print()
        print("-" * 70)
        print(f"{sum(checks)}/{len(checks)} steps behaved as expected")
        print("final sim state:", s.sim.system_state, "| target:", s.sim.target_temperature)
