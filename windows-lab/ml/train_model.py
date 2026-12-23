import pandas as pd
import joblib
import json
import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path

from sklearn.model_selection import train_test_split

from sklearn.linear_model import LogisticRegression

from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier
)

from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.dummy import DummyClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    brier_score_loss,
    confusion_matrix
)

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

df = pd.read_csv(DATA_DIR / "ml_dataset.csv")

features = [
    "latency_ms",
    "failed_checks",
    "retry_count",
    "queue_size",
    "provider_health"
]

X = df[features]
y = df["confirmed_by_180s"]

X_train, X_temp, y_train, y_temp = train_test_split(
    X,
    y,
    test_size=0.30,
    random_state=42,
    stratify=y
)

X_val, X_test, y_val, y_test = train_test_split(
    X_temp,
    y_temp,
    test_size=0.50,
    random_state=42,
    stratify=y_temp
)

models = {

    "Baseline": DummyClassifier(
        strategy="prior"
    ),

    "Logistic Regression": make_pipeline(
        StandardScaler(),
        LogisticRegression(
            max_iter=1000,
            random_state=42
        )
    ),

    "Random Forest": RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1
    ),

    "Gradient Boosting": GradientBoostingClassifier(
        n_estimators=100,
        max_depth=3,
        random_state=42
    )
}

results = []

best_model = None
best_name = None
best_score = float("inf")

print("\nRESOLVE AI - MODEL TRAINING")
print("=" * 55)

print("Training samples:", len(X_train))
print("Validation samples:", len(X_val))
print("Testing samples:", len(X_test))

for name, model in models.items():

    print(f"\nTraining {name}...")

    model.fit(X_train, y_train)

    predictions = model.predict(X_val)

    probabilities = model.predict_proba(X_val)[:, 1]

    accuracy = accuracy_score(y_val, predictions)

    precision = precision_score(
        y_val, predictions, zero_division=0
    )

    recall = recall_score(
        y_val, predictions, zero_division=0
    )

    f1 = f1_score(
        y_val, predictions, zero_division=0
    )

    auc = roc_auc_score(y_val, probabilities)

    brier = brier_score_loss(
        y_val, probabilities
    )

    results.append({
        "Model": name,
        "Accuracy": accuracy,
        "Precision": precision,
        "Recall": recall,
        "F1": f1,
        "ROC_AUC": auc,
        "Brier_Score": brier
    })

    if brier < best_score:

        best_score = brier
        best_model = model
        best_name = name


results_df = pd.DataFrame(results)

results_df.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False
)

print("\nMODEL COMPARISON")
print("=" * 75)

print(results_df.round(4).to_string(index=False))

print("\nBest model:", best_name)

test_predictions = best_model.predict(X_test)

test_probabilities = best_model.predict_proba(
    X_test
)[:, 1]

test_metrics = {
    "model": best_name,

    "accuracy": float(
        accuracy_score(y_test, test_predictions)
    ),

    "precision": float(
        precision_score(
            y_test,
            test_predictions,
            zero_division=0
        )
    ),

    "recall": float(
        recall_score(
            y_test,
            test_predictions,
            zero_division=0
        )
    ),

    "f1_score": float(
        f1_score(y_test, test_predictions)
    ),

    "roc_auc": float(
        roc_auc_score(y_test, test_probabilities)
    ),

    "brier_score": float(
        brier_score_loss(y_test, test_probabilities)
    )
}

joblib.dump(
    best_model,
    MODEL_DIR / "resolve_model.joblib"
)

with open(
    REPORT_DIR / "test_metrics.json",
    "w"
) as file:

    json.dump(test_metrics, file, indent=4)


cm = confusion_matrix(y_test, test_predictions)

plt.figure(figsize=(8, 6))

sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=["Missing", "Confirmed"],
    yticklabels=["Missing", "Confirmed"]
)

plt.title("RESOLVE AI - Confusion Matrix")
plt.xlabel("Predicted")
plt.ylabel("Actual")

plt.tight_layout()

plt.savefig(
    REPORT_DIR / "confusion_matrix.png",
    dpi=300
)

plt.close()


plt.figure(figsize=(10, 6))

sns.barplot(
    data=results_df,
    x="Model",
    y="Brier_Score",
    color="#2878B5"
)

plt.title("RESOLVE AI - Model Comparison")
plt.ylabel("Brier Score (Lower is Better)")
plt.xticks(rotation=15)

plt.tight_layout()

plt.savefig(
    REPORT_DIR / "model_comparison.png",
    dpi=300
)

plt.close()

print("\nFINAL TEST RESULTS")
print("=" * 50)

for key, value in test_metrics.items():

    if isinstance(value, float):
        print(f"{key}: {value:.4f}")
    else:
        print(f"{key}: {value}")

print("\nModel saved successfully!")
print("Reports generated successfully!")