"""
End-to-end test of the distributed simulator: every machine runs as its
own process and communicates over TCP. The whole demonstration
(normal operation, attacks, flooding, ML failure, SPARK failure) is
played once on separate ports, then its security log is checked.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPARK_BINARY = ROOT / "spark" / "bin" / ("spark_security_main.exe" if os.name == "nt" else "spark_security_main")
MODEL = ROOT / "results" / "random_forest_model.joblib"

pytestmark = pytest.mark.skipif(not (SPARK_BINARY.exists() and MODEL.exists()),
                                reason="needs the SPARK binary and the trained model")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    logs = tmp_path_factory.mktemp("distributed")
    env = dict(os.environ, CSI4900_BASE_PORT="6100", CSI4900_LOG_DIR=str(logs))
    subprocess.run([sys.executable, str(ROOT / "distributed" / "run_demo.py"), "--fast"],
                   env=env, check=True, capture_output=True, timeout=240)
    rows = [json.loads(l) for l in open(logs / "security_log.jsonl")]
    return logs, rows


def attacks(rows):
    return [r for r in rows if r["client"] == "attacker"]


def test_normal_commands_accepted(run):
    _, rows = run
    user = [r for r in rows if r["client"] == "user" and r["ml_class"] != "unavailable"]
    assert user[0]["command"] == "START" and user[0]["decision"] == "ACCEPT"
    assert user[1]["command"] == "SET_TEMPERATURE" and user[1]["decision"] == "ACCEPT"


def test_heater_warms_the_room(run):
    logs, _ = run
    env_log = (logs / "environment.log").read_text()
    temps = [float(t) for t in re.findall(r"piece (\d+\.\d+) C", env_log)]
    assert "mode HEAT" in env_log
    assert max(temps) > temps[0] + 0.5


def test_each_attack_rejected_for_its_reason(run):
    _, rows = run
    reasons = [r["reason"] for r in attacks(rows)]
    for expected in ("REPLAYED_COMMAND", "INVALID_TEMPERATURE", "INVALID_TRANSITION",
                     "UNAUTHORIZED_SOURCE", "INVALID_MESSAGE"):
        assert expected in reasons


def test_no_harmful_attack_accepted(run):
    _, rows = run
    accepted = [r for r in attacks(rows) if r["decision"] == "ACCEPT"]
    # at most the first STATUS of the flood (harmless read-only command)
    assert all(r["command"] == "STATUS" for r in accepted)
    assert len(accepted) <= 1


def test_flooding_detected_by_ml(run):
    _, rows = run
    flood = [r for r in attacks(rows) if r["command"] == "STATUS" and r["message_valid"]]
    assert len(flood) == 20
    assert sum(r["reason"] == "ML_THREAT_DETECTED" for r in flood) >= 18


def test_safe_state_entered_and_left(run):
    _, rows = run
    safe = [r["safe_mode"] for r in rows]
    assert True in safe
    assert safe[safe.index(True):].count(False) > 0


def test_ml_failure_rules_decide_alone(run):
    _, rows = run
    no_ml = [r for r in rows if r["ml_class"] == "unavailable"]
    assert any(r["client"] == "user" and r["decision"] == "ACCEPT" for r in no_ml)
    assert any(r["client"] == "attacker" and r["reason"] == "INVALID_TEMPERATURE" for r in no_ml)


def test_spark_failure_fails_closed(run):
    _, rows = run
    assert rows[-1]["reason"] == "SPARK_UNAVAILABLE"
    assert rows[-1]["decision"] == "REJECT"
