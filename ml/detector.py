import json
from pathlib import Path

import joblib
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
MODEL_FILE = ROOT_DIR / "results" / "random_forest_model.joblib"


class MLThreatDetector:
    """
    AI/ML advisory threat detector.

    This component does NOT make the final security decision.
    It produces a classification and threat score that can be
    passed to the Ada/SPARK security-enforcement layer.
    """

    def __init__(self, model_file=MODEL_FILE):

        if not model_file.exists():
            raise FileNotFoundError(
                f"Trained model not found: {model_file}"
            )

        self.model = joblib.load(model_file)

    def analyze(self, command_data):
        """
        Analyze one command/event and return an ML security assessment.
        """

        sample = pd.DataFrame(
            [command_data]
        )

        prediction = int(
            self.model.predict(sample)[0]
        )

        probabilities = self.model.predict_proba(
            sample
        )[0]

        attack_probability = float(
            probabilities[1]
        )

        normal_probability = float(
            probabilities[0]
        )

        if prediction == 1:
            classification = "suspicious"
            confidence = attack_probability
        else:
            classification = "normal"
            confidence = normal_probability

        result = {
            "classification": classification,
            "threat_score": round(
                attack_probability,
                4
            ),
            "confidence": round(
                confidence,
                4
            ),
            "model": "random_forest"
        }

        return result


if __name__ == "__main__":

    detector = MLThreatDetector()

    # Example normal command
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
        "recent_rejections": 0
    }

    # Example suspicious flooding-like command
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
        "recent_rejections": 0
    }

    print("Normal command assessment:")

    normal_result = detector.analyze(
        normal_command
    )

    print(
        json.dumps(
            normal_result,
            indent=4
        )
    )

    print()

    print("Suspicious command assessment:")

    suspicious_result = detector.analyze(
        suspicious_command
    )

    print(
        json.dumps(
            suspicious_result,
            indent=4
        )
    )