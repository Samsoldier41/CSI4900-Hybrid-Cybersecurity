
import pytest

from integration.spark_adapter import (
    build_spark_request,
    normalize_spark_response,
)


@pytest.fixture
def valid_command():
    return {
        "command": "START",
        "authorized": True,
        "message_valid": True,
        "sequence_number": 1,
        "previous_sequence": 0,
        "requested_temperature": None,
        "system_state": "STOPPED",
    }


@pytest.fixture
def valid_ml():
    return {
        "classification": "normal",
        "threat_score": 0.35,
        "confidence": 0.65,
        "model": "random_forest",
    }


# Test 1: Valid command

def test_valid_command_request(valid_command, valid_ml):
    request = build_spark_request(valid_command, valid_ml)

    assert request["Command"] == "START"
    assert request["Authorized"] is True
    assert request["Message_Valid"] is True
    assert request["Sequence_Number"] == 1
    assert request["Previous_Sequence"] == 0
    assert request["Current_State"] == "STOPPED"


# Test 2: Unauthorized command

def test_unauthorized_command(valid_command, valid_ml):
    valid_command["authorized"] = False

    request = build_spark_request(valid_command, valid_ml)

    assert request["Authorized"] is False


# Test 3: Replay sequence

def test_replay_sequence(valid_command, valid_ml):
    valid_command["sequence_number"] = 5
    valid_command["previous_sequence"] = 5

    request = build_spark_request(valid_command, valid_ml)

    assert request["Sequence_Number"] == 5
    assert request["Previous_Sequence"] == 5


# Test 4: Temperature request

def test_temperature_request(valid_command, valid_ml):
    valid_command["command"] = "SET_TEMPERATURE"
    valid_command["requested_temperature"] = 24.0

    request = build_spark_request(valid_command, valid_ml)

    assert request["Command"] == "SET_TEMPERATURE"
    assert request["Requested_Temperature"] == 24.0


# Test 5: Suspicious ML assessment

def test_suspicious_ml_assessment(valid_command, valid_ml):
    valid_ml["classification"] = "suspicious"
    valid_ml["threat_score"] = 0.95
    valid_ml["confidence"] = 0.95

    request = build_spark_request(valid_command, valid_ml)

    assert request["Classification"] == "SUSPICIOUS"
    assert request["Threat_Score"] == 0.95
    assert request["Confidence"] == 0.95


# Test 6: ACCEPT response

def test_accept_response():
    response = normalize_spark_response({
        "decision": "ALLOW",
        "reason": "VALID_COMMAND",
    })

    assert response["decision"] == "ACCEPT"
    assert response["accepted"] is True
    assert response["reason"] == "VALID_COMMAND"


# Test 7: REJECT response

def test_reject_response():
    response = normalize_spark_response({
        "decision": "REJECT",
        "reason": "UNAUTHORIZED_SOURCE",
    })

    assert response["decision"] == "REJECT"
    assert response["accepted"] is False
    assert response["reason"] == "UNAUTHORIZED_SOURCE"


# Test 8: Invalid message

def test_invalid_message(valid_command, valid_ml):
    valid_command["message_valid"] = False

    request = build_spark_request(valid_command, valid_ml)

    assert request["Message_Valid"] is False


# Test 9: STOP command

def test_stop_command(valid_command, valid_ml):
    valid_command["command"] = "STOP"
    valid_command["system_state"] = "RUNNING"

    request = build_spark_request(valid_command, valid_ml)

    assert request["Command"] == "STOP"
    assert request["Current_State"] == "RUNNING"


# Test 10: ML scores

def test_ml_score(valid_command, valid_ml):
    request = build_spark_request(valid_command, valid_ml)

    assert 0.0 <= request["Threat_Score"] <= 1.0
    assert 0.0 <= request["Confidence"] <= 1.0