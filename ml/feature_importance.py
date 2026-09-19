from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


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


X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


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
# Train
# --------------------------------------------------

print("Training Random Forest...")

pipeline.fit(
    X_train,
    y_train
)

print("Training complete.")


# --------------------------------------------------
# Extract transformed feature names
# --------------------------------------------------

trained_preprocessor = pipeline.named_steps[
    "preprocessor"
]

trained_model = pipeline.named_steps[
    "classifier"
]


feature_names = (
    trained_preprocessor
    .get_feature_names_out()
)


importances = trained_model.feature_importances_


importance_df = pd.DataFrame(
    {
        "Feature": feature_names,
        "Importance": importances
    }
)


importance_df = importance_df.sort_values(
    by="Importance",
    ascending=False
).reset_index(drop=True)


# --------------------------------------------------
# Display most important features
# --------------------------------------------------

print()
print("=" * 70)
print("TOP 15 RANDOM FOREST FEATURES")
print("=" * 70)

print(
    importance_df.head(15).to_string(
        index=False
    )
)


# --------------------------------------------------
# Save results
# --------------------------------------------------

csv_file = (
    RESULTS_DIR /
    "random_forest_feature_importance.csv"
)

importance_df.to_csv(
    csv_file,
    index=False
)


# --------------------------------------------------
# Plot top 15
# --------------------------------------------------

top_features = importance_df.head(15).copy()

top_features = top_features.sort_values(
    by="Importance",
    ascending=True
)


plt.figure(
    figsize=(10, 7)
)

plt.barh(
    top_features["Feature"],
    top_features["Importance"]
)

plt.xlabel("Feature Importance")
plt.ylabel("Feature")

plt.title(
    "Random Forest - Top 15 Feature Importances"
)

plt.tight_layout()


plot_file = (
    RESULTS_DIR /
    "random_forest_feature_importance.png"
)

plt.savefig(
    plot_file,
    dpi=300
)

plt.close()


print()
print(f"Feature importance CSV saved to: {csv_file}")
print(f"Feature importance graph saved to: {plot_file}")