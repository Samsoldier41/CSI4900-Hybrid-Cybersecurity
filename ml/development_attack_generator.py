import random
from pathlib import Path

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

NORMAL_FILE = DATA_DIR / "ml_dataset.csv"
OUTPUT_FILE = DATA_DIR / "development_ml_dataset.csv"


def create_replay_attacks(normal_df, count=250):
    """Create development samples representing replay attacks."""

    attacks = normal_df.sample(
        n=count,
        replace=True,
        random_state=42
    ).copy()

    # Replay traffic reuses earlier sequence numbers.
    attacks["sequence_number"] = [
        random.randint(1, 100)
        for _ in range(count)
    ]

    attacks["time_since_previous_command"] = [
        random.uniform(0.1, 1.0)
        for _ in range(count)
    ]

    attacks["label"] = "attack"
    attacks["is_attack"] = 1
    attacks["attack_type"] = "replay"

    return attacks


def create_unauthorized_attacks(normal_df, count=250):
    """Create development samples representing unauthorized traffic."""

    attacks = normal_df.sample(
        n=count,
        replace=True,
        random_state=43
    ).copy()

    attacks["source"] = "unauthorized_user"
    attacks["authorized"] = 0

    attacks["label"] = "attack"
    attacks["is_attack"] = 1
    attacks["attack_type"] = "unauthorized"

    return attacks


def create_flooding_attacks(normal_df, count=250):
    """Create development samples representing command flooding."""

    attacks = normal_df.sample(
        n=count,
        replace=True,
        random_state=44
    ).copy()

    # Flooding produces commands much faster than normal traffic.
    attacks["time_since_previous_command"] = [
        random.uniform(0.001, 0.10)
        for _ in range(count)
    ]

    attacks["label"] = "attack"
    attacks["is_attack"] = 1
    attacks["attack_type"] = "flooding"

    return attacks


def build_development_dataset():

    print("Loading normal ML dataset...")

    normal_df = pd.read_csv(NORMAL_FILE)

    replay = create_replay_attacks(normal_df)
    unauthorized = create_unauthorized_attacks(normal_df)
    flooding = create_flooding_attacks(normal_df)

    combined = pd.concat(
        [
            normal_df,
            replay,
            unauthorized,
            flooding
        ],
        ignore_index=True
    )

    combined = combined.sample(
        frac=1,
        random_state=42
    ).reset_index(drop=True)

    combined.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print()
    print("Development dataset created.")
    print(f"Total records: {len(combined)}")

    print()
    print("Class distribution:")
    print(combined["label"].value_counts())

    print()
    print("Attack distribution:")
    print(combined["attack_type"].value_counts())

    print()
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    build_development_dataset()