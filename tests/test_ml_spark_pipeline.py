import pytest

from integration.ml_spark_pipeline import MLSparkPipeline


@pytest.fixture(scope="module")
def pipeline():
    return MLSparkPipeline()


@pytest.fixture
def normal_command():
    return {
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


@pytest.fixture
def suspicious_command():
    return {
        "time_since_previous_command": 0.01,
        "sequence_number": 501,
        "source": "authorized_user",
        "command": "STATUS",
        "previous_command": "STATUS",
        "requested_temperature": None,
        "current_temperature": 22.1,
        "target_temperature": 22.0,
        "previous_state": "RUNNING",
        "system_state": "RUNNING",
        "authorized": 1,
        "message_valid": 1,
        "recent_rejections": 0,
    }


def test_normal_command_classification(pipeline, normal_command):
    result = pipeline.analyze_command(normal_command, 499)

    assert result["ml_assessment"]["classification"] == "normal"


def test_suspicious_command_classification(pipeline, suspicious_command):
    result = pipeline.analyze_command(suspicious_command, 500)

    assert result["ml_assessment"]["classification"] == "suspicious"


def test_normal_request_fields(pipeline, normal_command):
    result = pipeline.analyze_command(normal_command, 499)
    request = result["spark_request"]

    assert request["Command"] == "STATUS"
    assert request["Sequence_Number"] == 500
    assert request["Previous_Sequence"] == 499
    assert request["Classification"] == "NORMAL"


def test_suspicious_request_fields(pipeline, suspicious_command):
    result = pipeline.analyze_command(suspicious_command, 500)
    request = result["spark_request"]

    assert request["Classification"] == "SUSPICIOUS"
    assert request["Sequence_Number"] == 501


def test_ml_scores_are_valid(pipeline, normal_command):
    result = pipeline.analyze_command(normal_command, 499)
    assessment = result["ml_assessment"]

    assert 0 <= assessment["threat_score"] <= 1
    assert 0 <= assessment["confidence"] <= 1


def test_ml_values_match_spark_request(pipeline, suspicious_command):
    result = pipeline.analyze_command(suspicious_command, 500)

    assessment = result["ml_assessment"]
    request = result["spark_request"]

    assert request["Threat_Score"] == assessment["threat_score"]
    assert request["Confidence"] == assessment["confidence"]
    assert request["Classification"] == assessment["classification"].upper()


def test_unauthorized_flag_is_preserved(pipeline, normal_command):
    normal_command["authorized"] = 0

    result = pipeline.analyze_command(normal_command, 499)

    assert result["spark_request"]["Authorized"] is False


def test_replay_sequence_is_preserved(pipeline, normal_command):
    result = pipeline.analyze_command(normal_command, 500)

    assert result["spark_request"]["Sequence_Number"] == 500
    assert result["spark_request"]["Previous_Sequence"] == 500