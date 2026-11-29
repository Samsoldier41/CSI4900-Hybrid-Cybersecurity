import pandas as pd
import pytest

from integration.evaluate_configs import (
    make_stream, build_cmd, get_metrics, failure_tests, ATTACKS
)
from integration.spark_process import SPARK_BINARY


def test_stream_is_repeatable():
    assert make_stream(5, seed=1) == make_stream(5, seed=1)


def test_stream_has_every_attack_type():
    kinds = {k for k, _, _, _ in make_stream(12)}

    for a in ATTACKS:
        assert a in kinds
    assert "normal" in kinds


def test_normal_command_fits_state():
    stopped = build_cmd("normal", 0.5, 0.1, 0.5, "STOPPED", [])
    running = build_cmd("normal", 0.5, 0.99, 0.5, "RUNNING", [])

    assert stopped["command"] == "START"
    assert running["command"] == "STOP"


def test_flood_gap_is_tiny():
    c = build_cmd("flooding", 0.5, 0.5, 0.5, "RUNNING", [])
    assert c["gap"] < 0.05


def test_metrics_math():
    df = pd.DataFrame({
        "is_attack": [1, 1, 0, 0, 0],
        "decision": ["REJECT", "ACCEPT", "ACCEPT", "ACCEPT", "REJECT"],
    })
    m = get_metrics(df)

    assert (m["TP"], m["FN"], m["TN"], m["FP"]) == (1, 1, 2, 1)
    assert m["Recall"] == 0.5
    assert m["FPR"] == pytest.approx(1 / 3)


@pytest.mark.skipif(not SPARK_BINARY.exists(), reason="SPARK binary not built")
def test_ml_cannot_override_spark():
    ft = failure_tests()

    assert ft["pass"].all()
