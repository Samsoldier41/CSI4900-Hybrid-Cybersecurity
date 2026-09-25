import random
import sys
from pathlib import Path


sys.path.append(str(Path(__file__).resolve().parent.parent))
from simulator.simulator import TemperatureControlSystem

class AttackGenerator:
    """Drives the real simulator to produce actual attack traffic."""
    def __init__(self, system):
        self.system = system
        # seq nums we've used, for replay later
        self.used_sequence_numbers = []

        self.authorized_source = "authorized_user"


    def send_normal_command(self):
        # regular traffic, builds history

        command = random.choice(["START", "STOP", "STATUS", "SET_TEMPERATURE"])
        value = None
        if command == "SET_TEMPERATURE":
            value = round(random.uniform(18.0, 26.0), 1)
        self.system.generate_temperature()
        record = self.system.process_command(
            command,
            source=self.authorized_source,
            value=value
        )

        # save it, might steal later
        self.used_sequence_numbers.append(record["sequence_number"])
        return record


    def replay_attack(self, count=50):
        # resend an old cmd like it's new
        attacks = []
        for _ in range(count):
            self.send_normal_command()


            stolen_sequence = random.choice(self.used_sequence_numbers)
            self.system.generate_temperature()
            record = self.system.process_command(
                "STATUS",
                source=self.authorized_source
            )
            # swap in old seq num, that's the attack
            record["sequence_number"] = stolen_sequence
            record["authorized"] = 1
            record["message_valid"] = 1
            record["label"] = "attack"
            record["is_attack"] = 1
            record["attack_type"] = "replay"
            attacks.append(record)
        return attacks



    def unauthorized_attack(self, count=50):
        # untrusted source sends cmds
        attacks = []
        commands = ["START", "STOP", "STATUS", "SET_TEMPERATURE"]
        for _ in range(count):
            command = random.choice(commands)
            value = None
            if command == "SET_TEMPERATURE":
                value = round(random.uniform(18.0, 26.0), 1)

            self.system.generate_temperature()
            record = self.system.process_command(
                command,
                source="unauthorized_user",
                value=value
            )


            record["authorized"] = 0
            record["message_valid"] = 1
            record["label"] = "attack"
            record["is_attack"] = 1
            record["attack_type"] = "unauthorized"
            attacks.append(record)

        return attacks


    def flooding_attack(self, count=200):
        # spam it, fast
        attacks = []
        for _ in range(count):
            self.system.generate_temperature()
            record = self.system.process_command(
                "STATUS",
                source=self.authorized_source
            )
            record["authorized"] = 1
            record["message_valid"] = 1

            record["label"] = "attack"
            record["is_attack"] = 1
            record["attack_type"] = "flooding"
            attacks.append(record)
        return attacks



if __name__ == "__main__":
    system = TemperatureControlSystem()
    generator = AttackGenerator(system)
    print("Generating attack traffic...")



    replay = generator.replay_attack()
    unauthorized = generator.unauthorized_attack()
    flooding = generator.flooding_attack()
    total = len(replay) + len(unauthorized) + len(flooding)
    print(f"Replay attacks: {len(replay)}")
    print(f"Unauthorized attacks: {len(unauthorized)}")


    print(f"Flooding attacks: {len(flooding)}")
    print(f"Total attack records: {total}")

