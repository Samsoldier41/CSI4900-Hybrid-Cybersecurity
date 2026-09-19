from pathlib import Path

import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "development_ml_dataset.csv"
RESULTS_DIR = ROOT_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)


# Load dataset
df = pd.read_csv(DATA_FILE)


features = [
    "time_since_previous_command",
    "sequence_number",
    "source",
    "command",
    "previous_command",
    "requested_temperature",
    "current_temperature",
    "target_temperature",
    "previous_state",
    "system_state",
    "authorized",
    "message_valid",
    "recent_rejections"
]


numeric_features = [
    "time_since_previous_command",
    "sequence_number",
    "requested_temperature",
    "current_temperature",
    "target_temperature",
    "authorized",
    "message_valid",
    "recent_rejections"
]


categorical_features = [
    "source",
    "command",
    "previous_command",
    "previous_state",
    "system_state"
]


X = df[features]
y = df["is_attack"]


# Keep row indices so we can recover attack types after splitting
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


numeric_transformer = Pipeline(
    steps=[
        (
            "imputer",
            SimpleImputer(strategy="median")
        )
    ]
)


categorical_transformer = Pipeline(
    steps=[
        (
            "imputer",
            SimpleImputer(strategy="most_frequent")
        ),
        (
            "onehot",
            OneHotEncoder(handle_unknown="ignore")
        )
    ]
)


preprocessor = ColumnTransformer(
    transformers=[
        (
            "numeric",
            numeric_transformer,
            numeric_features
        ),
        (
            "categorical",
            categorical_transformer,
            categorical_features
        )
    ]
)


pipeline = Pipeline(
    steps=[
        (
            "preprocessor",
            preprocessor
        ),
        (
            "classifier",
            RandomForestClassifier(
                n_estimators=200,
                random_state=42,
                class_weight="balanced"
            )
        )
    ]
)


print("Training Random Forest for attack-type evaluation...")

pipeline.fit(
    X_train,
    y_train
)


predictions = pipeline.predict(
    X_test
)


# Build test-results dataframe
test_results = df.loc[X_test.index, [
    "attack_type",
    "is_attack"
]].copy()

test_results["prediction"] = predictions


results = []


# Normal traffic performance
normal_rows = test_results[
    test_results["attack_type"] == "none"
]

normal_correct = (
    normal_rows["prediction"] == 0
).sum()

results.append(
    {
        "Traffic Type": "normal",
        "Samples": len(normal_rows),
        "Correctly Classified": normal_correct,
        "Detection Rate": (
            normal_correct / len(normal_rows)
            if len(normal_rows) > 0
            else 0
        )
    }
)


# Attack detection by attack type
attack_types = [
    "replay",
    "unauthorized",
    "flooding"
]


for attack_type in attack_types:

    rows = test_results[
        test_results["attack_type"] == attack_type
    ]

    detected = (
        rows["prediction"] == 1
    ).sum()

    rate = (
        detected / len(rows)
        if len(rows) > 0
        else 0
    )

    results.append(
        {
            "Traffic Type": attack_type,
            "Samples": len(rows),
            "Correctly Classified": detected,
            "Detection Rate": rate
        }
    )


results_df = pd.DataFrame(results)


print()
print("=" * 70)
print("ATTACK-TYPE DETECTION RESULTS")
print("=" * 70)

print(
    results_df.to_string(
        index=False
    )
)


output_file = (
    RESULTS_DIR /
    "attack_type_detection.csv"
)

results_df.to_csv(
    output_file,
    index=False
)

print()
print(
    f"Results saved to: {output_file}"
)