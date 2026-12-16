import random
import time

from simulator import TemperatureControlSystem


class NormalCommandGenerator:
    """Generate normal command traffic for the simulator."""

    def __init__(self, system):
        self.system = system

    def generate_command(self):
        """Generate one realistic normal command."""

        state = self.system.system_state

        # Choose commands based partly on the current system state
        if state == "STOPPED":
            commands = ["START", "STATUS", "SET_TEMPERATURE"]
            weights = [0.50, 0.30, 0.20]
        else:
            commands = ["STATUS", "SET_TEMPERATURE", "STOP"]
            weights = [0.55, 0.30, 0.15]

        command = random.choices(
            commands,
            weights=weights,
            k=1
        )[0]

        value = None

        if command == "SET_TEMPERATURE":
            value = round(
                random.uniform(18.0, 26.0),
                1
            )

        return command, value

    def generate_traffic(self, number_of_commands=1000):
        """Generate normal system traffic."""

        print(
            f"Generating {number_of_commands} normal commands..."
        )

        for _ in range(number_of_commands):

            self.system.generate_temperature()

            command, value = self.generate_command()

            self.system.process_command(
                command=command,
                source="authorized_user",
                value=value
            )

        return self.system.logs


if __name__ == "__main__":

    random.seed(42)   # fixed seed: same dataset on every run

    system = TemperatureControlSystem()

    generator = NormalCommandGenerator(system)

    logs = generator.generate_traffic(
        number_of_commands=1000
    )

    output_file = system.save_logs(
        "normal_dataset.json"
    )

    print(f"Generated records: {len(logs)}")
    print(f"Dataset saved to: {output_file}")

    print()
    print("Sample records:")

    for record in logs[:5]:
        print(record)