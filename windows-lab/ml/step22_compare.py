import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.calibration import CalibratedClassifierCV

from sklearn.ensemble import (
    HistGradientBoostingClassifier
)

from sklearn.linear_model import LogisticRegression

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    brier_score_loss,
    confusion_matrix,
    log_loss
)

from sklearn.model_selection import (
    train_test_split,
    StratifiedGroupKFold
)

from sklearn.pipeline import make_pipeline

from sklearn.preprocessing import (
    StandardScaler,
    PolynomialFeatures
)

from threadpoolctl import threadpool_limits


# ============================================
# CONFIGURATION
# ============================================

ROOT = Path(__file__).resolve().parents[1]

SEED = 2207

FEATURES = [
    "latency_ms",
    "failed_checks",
    "retry_count",
    "queue_size",
    "provider_health"
]

TARGET = "confirmed_by_180s"


# ============================================
# DATASET DISCOVERY
# ============================================

def locate_dataset(explicit_path=None):

    if explicit_path:
        return Path(explicit_path).resolve()

    matches = []

    folders = [
        "data",
        "ml",
        "datasets",
        "simulator",
        "models"
    ]

    for folder in folders:

        directory = ROOT / folder

        if not directory.exists():
            continue

        for file in directory.rglob("*.csv"):

            try:
                columns = pd.read_csv(
                    file,
                    nrows=0
                ).columns

            except (ValueError, OSError):
                continue

            required = set(FEATURES + [TARGET])

            if required.issubset(columns):
                matches.append(file)

    if len(matches) != 1:

        raise ValueError(
            f"Expected one ML dataset. Found: {matches}. "
            "Use --csv followed by the correct CSV path."
        )

    return matches[0]


# ============================================
# DATA VALIDATION
# ============================================

def load_dataset(path):

    df = pd.read_csv(path)

    required = FEATURES + [TARGET]

    if not set(required).issubset(df.columns):
        raise ValueError("Required columns missing.")

    if "case_id" in df.columns:

        if df["case_id"].isna().any():
            raise ValueError("Missing case IDs.")

        if df["case_id"].duplicated().any():
            raise ValueError("Duplicate case IDs.")

    X = df[FEATURES].apply(
        pd.to_numeric,
        errors="raise"
    ).astype(float)

    y = pd.to_numeric(
        df[TARGET],
        errors="raise"
    )

    if not np.isfinite(X.to_numpy()).all():
        raise ValueError("Invalid numeric values.")

    if set(y.unique()) != {0, 1}:
        raise ValueError("Target must contain 0 and 1.")

    if y.value_counts().min() < 50:
        raise ValueError("Insufficient class samples.")

    limits = {
        "latency_ms": 60000,
        "failed_checks": 10,
        "retry_count": 100,
        "queue_size": 100000,
        "provider_health": 100
    }

    for column, maximum in limits.items():

        if not X[column].between(0, maximum).all():

            raise ValueError(
                f"{column} outside valid range."
            )

    for column in [
        "failed_checks",
        "retry_count",
        "queue_size"
    ]:

        if (X[column] % 1 != 0).any():
            raise ValueError(
                f"{column} must contain integers."
            )

    return X, y.astype(int).to_numpy()


# ============================================
# LEAKAGE-RESISTANT DATA SPLITTING
# ============================================

def split_dataset(X, y):

    groups = X.groupby(
        FEATURES,
        sort=False
    ).ngroup().to_numpy()

    unique_groups, first = np.unique(
        groups,
        return_index=True
    )

    labels = y[first]

    train_groups, remaining_groups = train_test_split(
        unique_groups,
        test_size=0.30,
        random_state=SEED,
        stratify=labels
    )

    validation_groups, test_groups = train_test_split(
        remaining_groups,
        test_size=0.50,
        random_state=SEED,
        stratify=labels[remaining_groups]
    )

    train_idx = np.flatnonzero(
        np.isin(groups, train_groups)
    )

    validation_idx = np.flatnonzero(
        np.isin(groups, validation_groups)
    )

    test_idx = np.flatnonzero(
        np.isin(groups, test_groups)
    )

    for idx in [
        train_idx,
        validation_idx,
        test_idx
    ]:

        if len(np.unique(y[idx])) != 2:
            raise ValueError(
                "A split does not contain both classes."
            )

    return train_idx, validation_idx, test_idx, groups


# ============================================
# MODEL CREATION
# ============================================

def build_models(folds):

    def logistic(c=1.0):

        return LogisticRegression(
            C=c,
            max_iter=1500,
            random_state=SEED
        )

    def boosting():

        return HistGradientBoostingClassifier(
            max_iter=100,
            max_leaf_nodes=9,
            learning_rate=0.06,
            min_samples_leaf=70,
            l2_regularization=3,
            early_stopping=False,
            random_state=SEED
        )

    return {

        "logistic": make_pipeline(
            StandardScaler(),
            logistic()
        ),

        "quadratic": make_pipeline(
            StandardScaler(),
            PolynomialFeatures(
                degree=2,
                include_bias=False
            ),
            StandardScaler(),
            logistic(0.05)
        ),

        "boosted": boosting(),

        "sigmoid_boosted": CalibratedClassifierCV(
            estimator=boosting(),
            method="sigmoid",
            cv=folds,
            n_jobs=1
        ),

        "isotonic_logistic": CalibratedClassifierCV(
            estimator=make_pipeline(
                StandardScaler(),
                logistic()
            ),
            method="isotonic",
            cv=folds,
            n_jobs=1
        )
    }


# ============================================
# EVALUATION
# ============================================

def evaluate(y_true, probabilities):

    predictions = (
        probabilities >= 0.5
    ).astype(int)

    return {
        "accuracy": float(
            accuracy_score(y_true, predictions)
        ),

        "precision": float(
            precision_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "recall": float(
            recall_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "f1_score": float(
            f1_score(
                y_true,
                predictions,
                zero_division=0
            )
        ),

        "roc_auc": float(
            roc_auc_score(y_true, probabilities)
        ),

        "brier_score": float(
            brier_score_loss(y_true, probabilities)
        ),

        "log_loss": float(
            log_loss(y_true, probabilities)
        )
    }


# ============================================
# STATISTICAL RELIABILITY
# ============================================

def bootstrap_interval(
    y_true,
    baseline_probabilities,
    candidate_probabilities,
    groups
):

    baseline_error = (
        baseline_probabilities - y_true
    ) ** 2

    candidate_error = (
        candidate_probabilities - y_true
    ) ** 2

    improvement = baseline_error - candidate_error

    _, group_indices = np.unique(
        groups,
        return_inverse=True
    )

    totals = np.bincount(
        group_indices,
        weights=improvement
    )

    counts = np.bincount(group_indices)

    rng = np.random.default_rng(SEED)

    samples = []

    for _ in range(1500):

        selected = rng.integers(
            0,
            len(counts),
            len(counts)
        )

        samples.append(
            totals[selected].sum()
            / counts[selected].sum()
        )

    lower, upper = np.quantile(
        samples,
        [0.025, 0.975]
    )

    return float(lower), float(upper)


# ============================================
# MAIN TRAINING WORKFLOW
# ============================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--csv",
        help="Optional ML dataset path"
    )

    args = parser.parse_args()

    print("\n" + "=" * 65)
    print("RESOLVE AI - ADVANCED ML EXPERIMENT")
    print("=" * 65)

    dataset_path = locate_dataset(args.csv)

    X, y = load_dataset(dataset_path)

    train_idx, val_idx, test_idx, groups = (
        split_dataset(X, y)
    )

    print("\nDATASET INFORMATION")
    print("-" * 50)

    print("Dataset:", dataset_path)
    print("Total samples:", len(X))
    print("Training samples:", len(train_idx))
    print("Validation samples:", len(val_idx))
    print("Testing samples:", len(test_idx))

    print(
        "Repeated feature rows:",
        len(X) - len(np.unique(groups))
    )

    if len(np.unique(groups[train_idx])) < len(train_idx):

        splitter = StratifiedGroupKFold(
            n_splits=3,
            shuffle=True,
            random_state=SEED
        )

        folds = list(
            splitter.split(
                X.iloc[train_idx],
                y[train_idx],
                groups=groups[train_idx]
            )
        )

    else:
        folds = 3

    models = build_models(folds)

    validation_results = {}

    print("\nMODEL TRAINING")
    print("-" * 50)

    for name, model in models.items():

        print(f"Training {name}...", flush=True)

        model.fit(
            X.iloc[train_idx],
            y[train_idx]
        )

        probabilities = model.predict_proba(
            X.iloc[val_idx]
        )[:, 1]

        validation_results[name] = evaluate(
            y[val_idx],
            probabilities
        )

        print(f"{name} completed.")

    comparison = pd.DataFrame(
        validation_results
    ).T.sort_values("brier_score")

    print("\nVALIDATION RESULTS")
    print("=" * 80)

    print(
        comparison.round(5).to_string()
    )

    baseline_name = "logistic"

    candidate_name = min(
        (
            name for name in models
            if name != baseline_name
        ),
        key=lambda name:
        validation_results[name]["brier_score"]
    )

    print("\nBaseline:", baseline_name)
    print("Best alternative:", candidate_name)

    selected = [
        baseline_name,
        candidate_name
    ]

    probabilities = {}

    test_results = {}

    for name in selected:

        probabilities[name] = (
            models[name].predict_proba(
                X.iloc[test_idx]
            )[:, 1]
        )

        test_results[name] = evaluate(
            y[test_idx],
            probabilities[name]
        )

    print("\nFINAL TEST RESULTS")
    print("=" * 80)

    print(
        pd.DataFrame(
            test_results
        ).T.round(5).to_string()
    )

    lower, upper = bootstrap_interval(
        y[test_idx],
        probabilities[baseline_name],
        probabilities[candidate_name],
        groups[test_idx]
    )

    improvement = (
        test_results[baseline_name]["brier_score"]
        - test_results[candidate_name]["brier_score"]
    )

    gates = {

        "Better validation Brier score": (
            validation_results[candidate_name]["brier_score"]
            < validation_results[baseline_name]["brier_score"]
        ),

        "Positive lower confidence bound": (
            lower > 0
        ),

        "ROC-AUC within tolerance": (
            test_results[candidate_name]["roc_auc"]
            >= test_results[baseline_name]["roc_auc"]
            - 0.005
        ),

        "Recall within tolerance": (
            test_results[candidate_name]["recall"]
            >= test_results[baseline_name]["recall"]
            - 0.01
        )
    }

    recommendation = (
        "REVIEW_CHALLENGER"
        if all(gates.values())
        else "KEEP_CURRENT"
    )

    print("\nMODEL RELIABILITY REPORT")
    print("=" * 65)

    print(
        f"Brier score improvement: {improvement:+.6f}"
    )

    print(
        f"95% confidence interval: "
        f"[{lower:+.6f}, {upper:+.6f}]"
    )

    for check, passed in gates.items():

        result = "PASS" if passed else "FAIL"

        print(f"{check}: {result}")

    # ========================================
    # SAVE EXPERIMENT ARTIFACTS
    # ========================================

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S%fZ")

    output_dir = (
        ROOT
        / "reports"
        / "step22"
        / timestamp
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=False
    )

    comparison.to_csv(
        output_dir / "validation.csv"
    )

    calibration_results = []

    matrices = {}

    for name in selected:

        model_path = output_dir / f"{name}.joblib"

        joblib.dump(
            models[name],
            model_path
        )

        reloaded_model = joblib.load(
            model_path
        )

        reloaded_predictions = (
            reloaded_model.predict_proba(
                X.iloc[test_idx]
            )[:, 1]
        )

        np.testing.assert_allclose(
            reloaded_predictions,
            probabilities[name],
            atol=1e-10
        )

        p = probabilities[name]

        matrices[name] = confusion_matrix(
            y[test_idx],
            p >= 0.5,
            labels=[0, 1]
        ).tolist()

        for i in range(10):

            mask = (
                np.minimum(
                    (p * 10).astype(int),
                    9
                ) == i
            )

            if mask.any():

                calibration_results.append({

                    "model": name,

                    "lower_probability": i / 10,

                    "upper_probability": (i + 1) / 10,

                    "sample_count": int(mask.sum()),

                    "mean_prediction": float(
                        p[mask].mean()
                    ),

                    "actual_confirmation_rate": float(
                        y[test_idx][mask].mean()
                    )
                })

    pd.DataFrame(
        calibration_results
    ).to_csv(
        output_dir / "calibration.csv",
        index=False
    )

    np.savez_compressed(
        output_dir / "split_indices.npz",
        train=train_idx,
        validation=val_idx,
        test=test_idx
    )

    report = {

        "dataset": dataset_path.name,

        "dataset_sha256": hashlib.sha256(
            dataset_path.read_bytes()
        ).hexdigest(),

        "sklearn_version": sklearn.__version__,

        "seed": SEED,

        "features": FEATURES,

        "target": TARGET,

        "threshold": 0.5,

        "training_samples": len(train_idx),

        "validation_samples": len(val_idx),

        "testing_samples": len(test_idx),

        "baseline": baseline_name,

        "challenger": candidate_name,

        "validation_results": validation_results,

        "test_results": test_results,

        "confusion_matrices": matrices,

        "brier_improvement": improvement,

        "confidence_interval": [
            lower,
            upper
        ],

        "quality_checks": gates,

        "recommendation": recommendation,

        "deployed": False
    }

    with open(
        output_dir / "results.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            allow_nan=False
        )

    print("\n" + "=" * 65)
    print("FINAL RECOMMENDATION")
    print("=" * 65)

    print(recommendation)

    print("\nReports saved to:")
    print(output_dir)

    print("\nModel serialization verification: PASSED")

    print("Existing model preserved.")
    print("Existing dashboard preserved.")
    print("Ledger unchanged by this experiment.")

    print("\nRESOLVE AI ML EXPERIMENT COMPLETED")


if __name__ == "__main__":

    try:

        with threadpool_limits(limits=2):
            main()

    except (ValueError, OSError) as error:

        raise SystemExit(
            f"Step 22 stopped: {error}"
        )