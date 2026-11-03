import json

from ml.detector import MLThreatDetector
from integration.spark_adapter import build_spark_request


class MLSparkPipeline:
    """
    Connects the Random Forest threat detector
    to the Python-SPARK adapter.

    The ML model provides an advisory assessment.
    Ada/SPARK will make the final security decision.
    """

    def __init__(self):
        self.detector = MLThreatDetector()

    def analyze_command(self, command_data, previous_sequence):
        """
        Analyze a simulator command using the trained
        Random Forest model and prepare a SPARK request.
        """

        # Step 1: Run the real ML model
        ml_assessment = self.detector.analyze(command_data)

        # Step 2: Prepare the security information
        security_command = {
            "command": command_data["command"],
            "authorized": bool(command_data["authorized"]),
            "message_valid": bool(command_data["message_valid"]),
            "sequence_number": int(command_data["sequence_number"]),
            "previous_sequence": int(previous_sequence),
            "requested_temperature": command_data.get(
                "requested_temperature"
            ),
            "system_state": command_data["system_state"],
        }

        # Step 3: Build the Ada/SPARK request
        spark_request = build_spark_request(
            security_command,
            ml_assessment
        )

        return {
            "ml_assessment": ml_assessment,
            "spark_request": spark_request,
        }


if __name__ == "__main__":

    pipeline = MLSparkPipeline()

    normal_command = {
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

    suspicious_command = {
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

    print("NORMAL COMMAND:")
    normal_result = pipeline.analyze_command(
        normal_command,
        previous_sequence=499
    )
    print(json.dumps(normal_result, indent=4))

    print("\nSUSPICIOUS COMMAND:")
    suspicious_result = pipeline.analyze_command(
        suspicious_command,
        previous_sequence=500
    )
    print(json.dumps(suspicious_result, indent=4))
