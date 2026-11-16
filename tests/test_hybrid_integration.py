
import pytest

from integration.ml_spark_pipeline import MLSparkPipeline


@pytest.fixture
def pipeline():
    return MLSparkPipeline()


def make_command(**overrides):
    """Create a valid simulator command with all ML features."""

    command = {
        "time_since_previous_command": 3.2,
        "sequence_number": 500,
        "source": "authorized_user",
        "command": "STATUS",
        "previous_command": "SET_TEMPERATURE",
        "requested_temperature": None,
        "current_temperature": 22.1,
        "target_temperature": 22.0,
        "previous_state": "RUNNING",
        "system_state": "RUNNING",
        "authorized": 1,
        "message_valid": 1,
        "recent_rejections": 0,
    }

    command.update(overrides)
    return command


def test_normal_command_accepted(pipeline):
    """A valid command classified as normal should be accepted."""

    result = pipeline.execute_command(
        make_command(),
        previous_sequence=499
    )

    assert result["ml_assessment"]["classification"] == "normal"
    assert result["final_decision"] == "ACCEPT"
    assert result["accepted"] is True
    assert result["spark_decision"]["reason"] == "VALID_COMMAND"


def test_replay_attack_rejected(pipeline):
    """SPARK must reject a replayed sequence number."""

    result = pipeline.execute_command(
        make_command(sequence_number=499),
        previous_sequence=499
    )

    assert result["final_decision"] == "REJECT"
    assert result["accepted"] is False


def test_unauthorized_command_rejected(pipeline):
    """SPARK must reject unauthorized commands."""

    result = pipeline.execute_command(
        make_command(authorized=0, source="unauthorized_user"),
        previous_sequence=499
    )

    assert result["final_decision"] == "REJECT"
    assert result["accepted"] is False


def test_ml_detected_threat_rejected(pipeline):
    """SPARK must reject a command flagged by the Random Forest."""

    result = pipeline.execute_command(
        make_command(
            time_since_previous_command=0.01,
            sequence_number=501,
            previous_command="STATUS"
        ),
        previous_sequence=500
    )

    assert result["ml_assessment"]["classification"] == "suspicious"
    assert result["final_decision"] == "REJECT"
    assert result["accepted"] is False
    assert result["spark_decision"]["reason"] == "ML_THREAT_DETECTED"
