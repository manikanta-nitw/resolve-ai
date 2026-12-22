import joblib
import pandas as pd

from pathlib import Path
from functools import lru_cache

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "models" / "resolve_model.joblib"


@lru_cache(maxsize=1)
def load_model():
    return joblib.load(MODEL_PATH)


def predict_confirmation(data):

    model = load_model()

    features = pd.DataFrame([{
        "latency_ms": data["latency_ms"],
        "failed_checks": data["failed_checks"],
        "retry_count": data["retry_count"],
        "queue_size": data["queue_size"],
        "provider_health": data["provider_health"]
    }])

    probability = float(
        model.predict_proba(features)[0][1]
    )

    if probability >= 0.75:
        recommendation = "MONITOR"

    elif probability >= 0.40:
        recommendation = "INVESTIGATE"

    else:
        recommendation = "ESCALATE"

    return {
        "confirmation_probability": round(
            probability, 4
        ),
        "confidence_percentage": round(
            probability * 100, 2
        ),
        "recommendation": recommendation,
        "model": "Logistic Regression",
        "automatic_credit_authorized": False
    }


if __name__ == "__main__":

    sample = {
        "latency_ms": 450,
        "failed_checks": 1,
        "retry_count": 1,
        "queue_size": 100,
        "provider_health": 85
    }

    print(predict_confirmation(sample))