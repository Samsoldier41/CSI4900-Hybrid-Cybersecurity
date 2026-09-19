from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
    precision_score,
    recall_score,
    f1_score
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"

DATASET_FILE = DATA_DIR / "development_ml_dataset.csv"

RESULTS_DIR.mkdir(exist_ok=True)


# --------------------------------------------------
# Load dataset
# --------------------------------------------------

print("Loading development ML dataset...")

df = pd.read_csv(DATASET_FILE)

print(f"Records loaded: {len(df)}")


# --------------------------------------------------
# Select ML features
# --------------------------------------------------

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

target = "is_attack"

X = df[features]
y = df[target]


# --------------------------------------------------
# Separate numeric and categorical features
# --------------------------------------------------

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


# --------------------------------------------------
# Preprocessing
# --------------------------------------------------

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
            OneHotEncoder(
                handle_unknown="ignore"
            )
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


# --------------------------------------------------
# Random Forest model
# --------------------------------------------------

model = RandomForestClassifier(
    n_estimators=200,
    random_state=42,
    class_weight="balanced"
)


pipeline = Pipeline(
    steps=[
        ("preprocessor", preprocessor),
        ("classifier", model)
    ]
)


# --------------------------------------------------
# Train/test split
# --------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

print()
print(f"Training records: {len(X_train)}")
print(f"Testing records: {len(X_test)}")


# --------------------------------------------------
# Train
# --------------------------------------------------

print()
print("Training Random Forest...")

pipeline.fit(
    X_train,
    y_train
)

print("Training complete.")


# --------------------------------------------------
# Predictions
# --------------------------------------------------

predictions = pipeline.predict(X_test)


# --------------------------------------------------
# Metrics
# --------------------------------------------------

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

false_positive_rate = (
    fp / (fp + tn)
    if (fp + tn) > 0
    else 0
)

false_negative_rate = (
    fn / (fn + tp)
    if (fn + tp) > 0
    else 0
)


print()
print("=" * 55)
print("RANDOM FOREST RESULTS")
print("=" * 55)

print(f"Accuracy:            {accuracy:.4f}")
print(f"Precision:           {precision:.4f}")
print(f"Recall:              {recall:.4f}")
print(f"F1-score:            {f1:.4f}")
print(f"False Positive Rate: {false_positive_rate:.4f}")
print(f"False Negative Rate: {false_negative_rate:.4f}")

print()
print("Confusion Matrix:")
print(cm)

print()
print("Classification Report:")
print(
    classification_report(
        y_test,
        predictions,
        target_names=[
            "Normal",
            "Attack"
        ],
        zero_division=0
    )
)


# --------------------------------------------------
# Save confusion matrix
# --------------------------------------------------

display = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=[
        "Normal",
        "Attack"
    ]
)

display.plot()

plt.title(
    "Random Forest - Confusion Matrix"
)

plt.tight_layout()

confusion_matrix_file = (
    RESULTS_DIR /
    "random_forest_confusion_matrix.png"
)

plt.savefig(
    confusion_matrix_file,
    dpi=300
)

plt.close()


# --------------------------------------------------
# Save trained pipeline
# --------------------------------------------------

model_file = (
    RESULTS_DIR /
    "random_forest_model.joblib"
)

joblib.dump(
    pipeline,
    model_file
)


print()
print(f"Confusion matrix saved to: {confusion_matrix_file}")
print(f"Model saved to: {model_file}")