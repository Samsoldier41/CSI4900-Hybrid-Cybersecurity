import json

import pytest

from integration.live_simulation import LiveSystem, make_request
from integration.spark_process import SPARK_BINARY

pytestmark = pytest.mark.skipif(
    not SPARK_BINARY.exists(),
    reason="SPARK binary not built",
)


class FakeML:
    # fake model, tests dont depend on RF training
    def analyze(self, data):
        bad = data["time_since_previous_command"] < 0.1 or data["authorized"] == 0
        if bad:
            return {"classification": "suspicious", "threat_score": 0.9, "confidence": 0.9, "model": "fake"}
        return {"classification": "normal", "threat_score": 0.1, "confidence": 0.9, "model": "fake"}


@pytest.fixture
def system():
    with LiveSystem(detector=FakeML()) as s:
        yield s


def test_normal_start_runs(system):
    r = system.handle("START", gap=2.0)

    assert r["decision"] == "ACCEPT"
    assert r["executed"] is True
    assert system.sim.system_state == "RUNNING"


def test_replay_rejected_and_not_run(system):
    system.handle("START", gap=2.0)
    system.handle("STATUS", gap=3.0)
    r = system.handle("STATUS", seq=1, gap=3.0)

    assert r["decision"] == "REJECT"
    assert r["reason"] == "REPLAYED_COMMAND"
    assert r["executed"] is False


def test_unauthorized_does_not_change_sim(system):
    system.handle("START", gap=2.0)
    r = system.handle("STOP", source="unauthorized_user", gap=2.5)

    assert r["decision"] == "REJECT"
    assert system.sim.system_state == "RUNNING"


def test_flood_is_rejected(system):
    system.handle("START", gap=2.0)
    r = system.handle("STATUS", gap=0.01)

    assert r["ml_class"] == "suspicious"
    assert r["decision"] == "REJECT"
    assert r["reason"] == "ML_THREAT_DETECTED"


def test_bad_temperature_never_runs(system):
    system.handle("START", gap=2.0)
    r = system.handle("SET_TEMPERATURE", value=80.0, gap=3.0)

    assert r["decision"] == "REJECT"
    assert system.sim.target_temperature == 22.0


def test_safe_mode_stops_sim_after_flood(system):
    system.handle("START", gap=2.0)
    for _ in range(6):
        system.handle("STATUS", gap=0.01)

    assert system.sim.system_state == "STOPPED"


def test_spark_only_has_no_ml():
    with LiveSystem(use_ml=False) as s:
        s.handle("START", gap=2.0)
        r = s.handle("STATUS", gap=0.01)

        assert r["ml_class"] == "n/a"
        assert r["decision"] == "ACCEPT"     # spark cant see frequency


def test_ml_only_has_no_rules():
    with LiveSystem(use_spark=False, detector=FakeML()) as s:
        r = s.handle("SET_TEMPERATURE", value=80.0, gap=3.0)

        assert r["decision"] == "ACCEPT"     # ML alone misses it


def test_request_without_ml_has_no_ml_fields():
    data = {"command": "STATUS", "authorized": 1, "message_valid": 1,
            "sequence_number": 2, "requested_temperature": None,
            "source": "authorized_user"}
    req = make_request(data, None)

    assert "Classification" not in req
    assert req["Authorized"] is True


def test_request_with_ml_is_uppercase():
    data = {"command": "SET_TEMPERATURE", "authorized": 1, "message_valid": 1,
            "sequence_number": 3, "requested_temperature": 22.5,
            "source": "authorized_user"}
    ml = {"classification": "normal", "threat_score": 0.1, "confidence": 0.9}
    req = make_request(data, ml)

    assert req["Classification"] == "NORMAL"
    assert req["Requested_Temperature"] == 22.5


def test_spark_crash_rejects_everything(system):
    system.handle("START", gap=2.0)

    system.spark.process.kill()      # spark dies
    system.spark.process.wait()

    r1 = system.handle("STATUS", gap=3.0)
    r2 = system.handle("SET_TEMPERATURE", value=23.0, gap=3.0)

    assert r1["decision"] == "REJECT"
    assert r1["reason"] == "SPARK_UNAVAILABLE"
    assert r2["decision"] == "REJECT"
    assert r2["executed"] is False
    assert system.sim.system_state == "STOPPED"
    assert system.sim.target_temperature == 22.0


def test_security_log_file_written(tmp_path):
    path = tmp_path / "logs" / "log.jsonl"

    with LiveSystem(detector=FakeML(), log_file=path) as s:
        s.handle("START", gap=2.0)
        s.handle("STOP", source="unauthorized_user", gap=2.5)

    lines = path.read_text().splitlines()
    first = json.loads(lines[0])
    second = json.loads(lines[1])

    assert len(lines) == 2
    assert first["decision"] == "ACCEPT"
    assert second["decision"] == "REJECT"
    assert second["reason"] == "UNAUTHORIZED_SOURCE"
    assert "time" in second
