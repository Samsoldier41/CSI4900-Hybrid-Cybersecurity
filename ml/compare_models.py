from pathlib import Path

import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "development_ml_dataset.csv"
RESULTS_DIR = ROOT_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)


# --------------------------------------------------
# Load dataset
# --------------------------------------------------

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


# --------------------------------------------------
# Same train/test split for both models
# --------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


def create_preprocessor(scale_numeric=False):

    numeric_steps = [
        (
            "imputer",
            SimpleImputer(strategy="median")
        )
    ]

    if scale_numeric:
        numeric_steps.append(
            (
                "scaler",
                StandardScaler()
            )
        )

    numeric_transformer = Pipeline(
        steps=numeric_steps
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

    return ColumnTransformer(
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


models = {
    "Random Forest": Pipeline(
        steps=[
            (
                "preprocessor",
                create_preprocessor(
                    scale_numeric=False
                )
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
    ),

    "Logistic Regression": Pipeline(
        steps=[
            (
                "preprocessor",
                create_preprocessor(
                    scale_numeric=True
                )
            ),
            (
                "classifier",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=42
                )
            )
        ]
    )
}


results = []


for name, model in models.items():

    print()
    print(f"Training {name}...")

    model.fit(
        X_train,
        y_train
    )

    predictions = model.predict(
        X_test
    )

    accuracy = accuracy_score(
        y_test,
        predictions
    )

    precision = precision_score(
        y_test,
        predictions,
        zero_division=0
    )

    recall = recall_score(
        y_test,
        predictions,
        zero_division=0
    )

    f1 = f1_score(
        y_test,
        predictions,
        zero_division=0
    )

    cm = confusion_matrix(
        y_test,
        predictions
    )

    tn, fp, fn, tp = cm.ravel()

    fpr = (
        fp / (fp + tn)
        if fp + tn > 0
        else 0
    )

    fnr = (
        fn / (fn + tp)
        if fn + tp > 0
        else 0
    )

    results.append(
        {
            "Model": name,
            "Accuracy": accuracy,
            "Precision": precision,
            "Recall": recall,
            "F1": f1,
            "False Positive Rate": fpr,
            "False Negative Rate": fnr,
            "True Negatives": tn,
            "False Positives": fp,
            "False Negatives": fn,
            "True Positives": tp
        }
    )


results_df = pd.DataFrame(
    results
)


print()
print("=" * 90)
print("MODEL COMPARISON")
print("=" * 90)

print(
    results_df.to_string(
        index=False
    )
)


output_file = (
    RESULTS_DIR /
    "model_comparison.csv"
)

results_df.to_csv(
    output_file,
    index=False
)

print()
print(
    f"Comparison saved to: {output_file}"
)