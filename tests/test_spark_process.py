import pytest

from integration.spark_process import SPARK_BINARY, SparkSecurityLayer

pytestmark = pytest.mark.skipif(
    not SPARK_BINARY.exists(),
    reason="SPARK binary not built (run 'alr build' in spark/)",
)


@pytest.fixture
def spark():
    with SparkSecurityLayer() as layer:
        yield layer


@pytest.fixture
def stateful_spark():
    with SparkSecurityLayer(stateful=True) as layer:
        yield layer


@pytest.fixture
def request_data():
    return {
        "Command": "STATUS",
        "Authorized": True,
        "Message_Valid": True,
        "Sequence_Number": 6,
        "Previous_Sequence": 5,
        "Requested_Temperature": None,
        "Current_State": "RUNNING",
        "Classification": "NORMAL",
        "Threat_Score": 0.1,
        "Confidence": 0.9,
    }


def without_ml(request):
    for key in ("Classification", "Threat_Score", "Confidence"):
        request.pop(key)
    return request


# Deterministic rules


def test_valid_command_accepted(spark, request_data):
    result = spark.decide(request_data)

    assert result["decision"] == "ACCEPT"
    assert result["reason"] == "VALID_COMMAND"


def test_invalid_message_rejected(spark, request_data):
    request_data["Message_Valid"] = False

    assert spark.decide(request_data)["reason"] == "INVALID_MESSAGE"


def test_unauthorized_rejected(spark, request_data):
    request_data["Authorized"] = False

    assert spark.decide(request_data)["reason"] == "UNAUTHORIZED_SOURCE"


def test_unknown_source_rejected(spark, request_data):
    request_data["Source"] = "unauthorized_user"

    assert spark.decide(request_data)["reason"] == "UNAUTHORIZED_SOURCE"


def test_replay_rejected(spark, request_data):
    request_data["Sequence_Number"] = 5

    assert spark.decide(request_data)["reason"] == "REPLAYED_COMMAND"


@pytest.mark.parametrize("temperature", [16, 22.5, 30, 30.0])
def test_temperature_in_range_accepted(spark, request_data, temperature):
    request_data["Command"] = "SET_TEMPERATURE"
    request_data["Requested_Temperature"] = temperature

    assert spark.decide(request_data)["accepted"] is True


@pytest.mark.parametrize("temperature", [15.9, 30.1, -5, 1000, None])
def test_temperature_out_of_range_rejected(spark, request_data, temperature):
    request_data["Command"] = "SET_TEMPERATURE"
    request_data["Requested_Temperature"] = temperature

    assert spark.decide(request_data)["reason"] == "INVALID_TEMPERATURE"


def test_start_while_running_rejected(spark, request_data):
    request_data["Command"] = "START"

    assert spark.decide(request_data)["reason"] == "INVALID_TRANSITION"


def test_stop_while_stopped_rejected(spark, request_data):
    request_data["Command"] = "STOP"
    request_data["Current_State"] = "STOPPED"

    assert spark.decide(request_data)["reason"] == "INVALID_TRANSITION"


# ML handling


def test_suspicious_ml_rejected(spark, request_data):
    request_data["Classification"] = "SUSPICIOUS"
    request_data["Threat_Score"] = 0.95
    request_data["Confidence"] = 0.95

    assert spark.decide(request_data)["reason"] == "ML_THREAT_DETECTED"


def test_ml_cannot_override_deterministic_rules(spark, request_data):
    # A confident "normal" from the ML does not save a replayed command
    request_data["Sequence_Number"] = 1
    request_data["Threat_Score"] = 0.0
    request_data["Confidence"] = 1.0

    assert spark.decide(request_data)["reason"] == "REPLAYED_COMMAND"


def test_unavailable_ml_falls_back_to_rules(spark, request_data):
    result = spark.decide(without_ml(request_data))

    assert result["accepted"] is True
    assert result["ml_status"] == "ML_UNAVAILABLE"


@pytest.mark.parametrize(
    "score, confidence",
    [(1.5, 0.9), (-0.1, 0.9), (0.9, 0.9), (0.1, 0.2)],
)
def test_invalid_ml_rejected(spark, request_data, score, confidence):
    # Out of range, or "normal" with a high threat score, or a confidence
    # below 0.5 are all treated as manipulated outputs
    request_data["Threat_Score"] = score
    request_data["Confidence"] = confidence

    assert spark.decide(request_data)["reason"] == "INVALID_ML_ASSESSMENT"


def test_tiny_scores_in_exponent_form(spark, request_data):
    request_data["Threat_Score"] = 1e-05
    request_data["Confidence"] = 0.99999

    assert spark.decide(request_data)["accepted"] is True


# Malformed input is still decided by SPARK


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        '{"Command": "REBOOT"}',
        '{"Command": "STATUS", "Command": "STOP"}',
        '{"Command": ["STATUS"]}',
    ],
)
def test_malformed_requests_rejected(spark, line):
    spark.process.stdin.write(line + "\n")
    spark.process.stdin.flush()

    import json
    response = json.loads(spark.process.stdout.readline())

    assert response["decision"] == "REJECT"
    assert response["reason"] == "INVALID_MESSAGE"


# Stateful controller


def live_request(command, sequence, authorized=True):
    return {
        "Command": command,
        "Authorized": authorized,
        "Message_Valid": True,
        "Sequence_Number": sequence,
    }


def test_stateful_tracks_state_and_sequence(stateful_spark):
    result = stateful_spark.decide(live_request("START", 1))

    assert result["accepted"] is True
    assert result["state"] == "RUNNING"
    assert result["last_sequence"] == 1

    replay = stateful_spark.decide(live_request("START", 1))

    assert replay["reason"] == "REPLAYED_COMMAND"
    assert replay["state"] == "RUNNING"


def test_stateful_ignores_caller_state(stateful_spark):
    # The caller claims RUNNING, but SPARK knows the system is stopped
    request = live_request("STOP", 1)
    request["Current_State"] = "RUNNING"
    request["Previous_Sequence"] = 0

    assert stateful_spark.decide(request)["reason"] == "INVALID_TRANSITION"


def test_safe_mode_after_repeated_rejections(stateful_spark):
    stateful_spark.decide(live_request("START", 1))

    for sequence in range(2, 7):
        result = stateful_spark.decide(
            live_request("STATUS", sequence, authorized=False)
        )

    assert result["safe_mode"] is True
    assert result["state"] == "STOPPED"

    # Only STATUS is accepted in the safe state
    blocked = stateful_spark.decide(live_request("START", 10))
    assert blocked["reason"] == "SAFE_MODE_ACTIVE"

    for sequence in range(11, 16):
        result = stateful_spark.decide(live_request("STATUS", sequence))
        assert result["accepted"] is True

    assert result["safe_mode"] is False
    assert stateful_spark.decide(live_request("START", 16))["accepted"]
