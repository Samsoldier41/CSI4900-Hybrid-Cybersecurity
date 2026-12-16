import random
import sys
from pathlib import Path

import pandas as pd



sys.path.append(str(Path(__file__).resolve().parent.parent))
from simulator.simulator import TemperatureControlSystem
from attack_generator import AttackGenerator

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
NORMAL_FILE = DATA_DIR / "ml_dataset.csv"
OUTPUT_FILE = DATA_DIR / "ml_dataset_full.csv"

# cols gotta match 
COLUMNS = [
    "timestamp", "simulated_time", "time_since_previous_command",
    "sequence_number", "source", "command", "previous_command",
    "requested_temperature", "current_temperature", "target_temperature",
    "previous_state", "system_state", "accepted", "authorized",
    "message_valid", "recent_rejections", "label", "is_attack", "attack_type"

]



def generate_attack_records():
    # runs real attacks against the sim
    system = TemperatureControlSystem()
    generator = AttackGenerator(system)
    records = []
    records += generator.replay_attack()
    records += generator.unauthorized_attack()

    records += generator.flooding_attack()
    return records


def add_timing_features(df, start_time=0.0):
    # flooding = tiny gaps, rest = normal spacing
    simulated_times = []
    current_time = start_time
    for _, row in df.iterrows():
        if row["attack_type"] == "flooding":
            interval = random.uniform(0.001, 0.05)
        else:
            interval = random.uniform(1.0, 5.0)
        current_time += interval
        simulated_times.append(current_time)


    df["simulated_time"] = simulated_times
    df["time_since_previous_command"] = df["simulated_time"].diff().fillna(0.0)
    return df



def add_behavior_features(df):
    # same idea as dataset_builder.py, kept separate so we don't touch Sami's file
    df["previous_command"] = df["command"].shift(1).fillna("NONE")
    df["previous_state"] = df["system_state"].shift(1).fillna("STOPPED")
    df["recent_rejections"] = (~df["accepted"]).astype(int).rolling(window=10, min_periods=1).sum()
    return df


def build_full_dataset():
    print("Loading normal dataset...")
    normal_df = pd.read_csv(NORMAL_FILE)


    print("Generating real attack traffic...")
    attack_records = generate_attack_records()
    attack_df = pd.DataFrame(attack_records)
    attack_df = attack_df.drop(columns=["reason"], errors="ignore")

    attack_df = add_timing_features(attack_df, start_time=normal_df["simulated_time"].max())
    attack_df = add_behavior_features(attack_df)
    attack_df = attack_df[COLUMNS]


    combined = pd.concat([normal_df, attack_df], ignore_index=True)
    # shuffle so attacks aren't just sitting at the bottom
    combined = combined.sample(frac=1, random_state=42).reset_index(drop=True)


    combined.to_csv(OUTPUT_FILE, index=False)
    print()
    print("Full dataset built.")
    print(f"Total records: {len(combined)}")
    print()
    print("Label counts:")
    print(combined["label"].value_counts())
    print()
    print("Attack type counts:")
    print(combined["attack_type"].value_counts())
    print()
    print(f"Saved to: {OUTPUT_FILE}")



if __name__ == "__main__":
    random.seed(42)   # fixed seed: same dataset on every run
    build_full_dataset()
