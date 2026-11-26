import json
import os
import subprocess
from pathlib import Path

from integration.spark_adapter import normalize_spark_response

ROOT_DIR = Path(__file__).resolve().parent.parent

# gprbuild adds .exe on Windows only
SPARK_BINARY = ROOT_DIR / "spark" / "bin" / (
    "spark_security_main.exe" if os.name == "nt" else "spark_security_main"
)


class SparkSecurityLayer:
    """
    Runs the compiled Ada/SPARK decision layer as a child process.

    Requests are the dictionaries produced by build_spark_request();
    one JSON object is sent per line and one decision is read back.

    stateful=False: each request carries Previous_Sequence and
    Current_State (used to evaluate dataset rows independently).

    stateful=True: SPARK keeps the last sequence number, the system
    state and the safe state itself (used for live simulation).
    """

    def __init__(self, stateful=False, binary=SPARK_BINARY):
        binary = Path(binary)

        if not binary.exists():
            raise FileNotFoundError(
                f"SPARK binary not found at {binary}. "
                "Build it with 'alr build' in the spark/ directory."
            )

        arguments = [str(binary)]
        if stateful:
            arguments.append("--stateful")

        self.process = subprocess.Popen(
            arguments,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def decide_raw(self, request):
        """Send one request and return SPARK's response unchanged."""

        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()

        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("SPARK process stopped unexpectedly")

        return json.loads(line)

    def decide(self, request):
        """Send one request and return the normalized decision."""

        response = self.decide_raw(request)
        result = normalize_spark_response(response)

        # Keep the extra fields (ml_status, state, safe_mode, ...)
        for key, value in response.items():
            result.setdefault(key, value)

        return result

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()


if __name__ == "__main__":
    example_request = {
        "Command": "START",
        "Authorized": True,
        "Message_Valid": True,
        "Sequence_Number": 1,
        "Previous_Sequence": 0,
        "Requested_Temperature": None,
        "Current_State": "STOPPED",
        "Classification": "NORMAL",
        "Threat_Score": 0.35,
        "Confidence": 0.65,
    }

    with SparkSecurityLayer() as spark:
        print(json.dumps(spark.decide(example_request), indent=4))
