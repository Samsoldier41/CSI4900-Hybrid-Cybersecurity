import json
import random
from datetime import datetime
from pathlib import Path


class TemperatureControlSystem:
    """Software simulation of a smart temperature-control system."""

    MIN_TEMPERATURE = 10.0
    MAX_TEMPERATURE = 35.0

    def __init__(self):
        self.current_temperature = 22.0
        self.target_temperature = 22.0
        self.system_state = "STOPPED"
        self.sequence_number = 0
        self.logs = []

    def generate_temperature(self):
        """Generate a simulated temperature sensor reading."""

        change = random.uniform(-0.5, 0.5)
        self.current_temperature += change
        self.current_temperature = round(self.current_temperature, 2)

        return self.current_temperature

    def process_command(
        self,
        command,
        source="authorized_user",
        value=None
    ):
        """Process a command received by the simulated system."""

        self.sequence_number += 1

        accepted = True
        reason = "Valid command"

        if command == "SET_TEMPERATURE":

            if value is None:
                accepted = False
                reason = "Temperature value missing"

            elif not self.MIN_TEMPERATURE <= value <= self.MAX_TEMPERATURE:
                accepted = False
                reason = "Temperature outside permitted range"

            else:
                self.target_temperature = value

        elif command == "START":

            if self.system_state == "RUNNING":
                accepted = False
                reason = "System already running"
            else:
                self.system_state = "RUNNING"

        elif command == "STOP":

            if self.system_state == "STOPPED":
                accepted = False
                reason = "System already stopped"
            else:
                self.system_state = "STOPPED"

        elif command == "STATUS":
            reason = "Status requested"

        else:
            accepted = False
            reason = "Unknown command"

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "sequence_number": self.sequence_number,
            "source": source,
            "command": command,
            "requested_temperature": value,
            "current_temperature": self.current_temperature,
            "target_temperature": self.target_temperature,
            "system_state": self.system_state,
            "accepted": accepted,
            "reason": reason
        }

        self.logs.append(log_entry)

        return log_entry

    def save_logs(self, filename="normal_traffic.json"):
        """Save simulation logs as structured JSON data."""

        data_directory = Path(__file__).resolve().parent.parent / "data"
        data_directory.mkdir(exist_ok=True)

        output_file = data_directory / filename

        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(self.logs, file, indent=4)

        return output_file


if __name__ == "__main__":

    system = TemperatureControlSystem()

    print("CSI 4900 - Smart Temperature Control Simulator")
    print("=" * 55)

    commands = [
        ("START", None),
        ("STATUS", None),
        ("STATUS", None),
        ("SET_TEMPERATURE", 24.0),
        ("STATUS", None),
        ("STATUS", None),
        ("SET_TEMPERATURE", 21.0),
        ("STATUS", None),
        ("STATUS", None),
        ("STOP", None)
    ]

    for command, value in commands:

        temperature = system.generate_temperature()

        result = system.process_command(
            command=command,
            value=value
        )

        print(
            f"Temp: {temperature:5.2f} C | "
            f"Command: {command:15} | "
            f"Accepted: {str(result['accepted']):5} | "
            f"State: {result['system_state']}"
        )

    output_file = system.save_logs()

    print("=" * 55)
    print("Simulation completed.")
    print(f"Logs saved to: {output_file}")