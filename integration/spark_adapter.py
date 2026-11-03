
import json
import math
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

VALID_COMMANDS = {
    "START",
    "STOP",
    "STATUS",
    "SET_TEMPERATURE",
}

VALID_STATES = {"STOPPED", "RUNNING"}


def build_spark_request(command_data, ml_assessment):
    """Prepare a command and ML assessment for SPARK."""

    command = command_data["command"]
    state = command_data["system_state"]

    if command not in VALID_COMMANDS:
        raise ValueError("Unknown command")

    if state not in VALID_STATES:
        raise ValueError("Unknown system state")

    sequence = command_data["sequence_number"]
    previous_sequence = command_data["previous_sequence"]

    if (
        type(sequence) is not int
        or type(previous_sequence) is not int
        or sequence < 0
        or previous_sequence < 0
    ):
        raise ValueError("Invalid sequence numbers")

    temperature = command_data.get("requested_temperature")

    if temperature is not None:
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not math.isfinite(temperature)
        ):
            raise ValueError("Invalid temperature")

        # No rounding: integer-only SPARK interface for now.
        if not float(temperature).is_integer():
            raise ValueError(
                "Decimal temperature requires team agreement"
            )

        temperature = int(temperature)

    classification = ml_assessment["classification"].upper()
    threat_score = float(ml_assessment["threat_score"])
    confidence = float(ml_assessment["confidence"])

    if classification not in {"NORMAL", "SUSPICIOUS"}:
        raise ValueError("Invalid ML classification")

    if not (
        math.isfinite(threat_score)
        and math.isfinite(confidence)
        and 0 <= threat_score <= 1
        and 0 <= confidence <= 1
    ):
        raise ValueError("Invalid ML scores")

    return {
        "Command": command,
        "Authorized": command_data["authorized"],
        "Message_Valid": command_data["message_valid"],
        "Sequence_Number": sequence,
        "Previous_Sequence": previous_sequence,
        "Requested_Temperature": temperature,
        "Current_State": state,
        "Classification": classification,
        "Threat_Score": threat_score,
        "Confidence": confidence,
    }


def normalize_spark_response(response):
    """Translate a SPARK decision for Python consumers."""

    decision = response["decision"].upper()

    if decision == "ALLOW":
        normalized = "ACCEPT"
    elif decision == "REJECT":
        normalized = "REJECT"
    else:
        raise ValueError("Unknown SPARK decision")

    return {
        "decision": normalized,
        "accepted": normalized == "ACCEPT",
        "reason": response["reason"],
    }


if __name__ == "__main__":
    example_command = {
        "command": "START",
        "authorized": True,
        "message_valid": True,
        "sequence_number": 1,
        "previous_sequence": 0,
        "requested_temperature": None,
        "system_state": "STOPPED",
    }

    example_ml = {
        "classification": "normal",
        "threat_score": 0.35,
        "confidence": 0.65,
        "model": "random_forest",
    }

    request = build_spark_request(example_command, example_ml)

    print("SPARK request:")
    print(json.dumps(request, indent=4))

    print("\nExample response normalization:")
    print(
        json.dumps(
            normalize_spark_response({
                "decision": "ALLOW",
                "reason": "VALID_COMMAND",
            }),
            indent=4,
        )
    )