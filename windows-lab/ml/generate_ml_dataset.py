import numpy as np
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

rng = np.random.default_rng(42)

TOTAL_RECORDS = 50000

records = []

for i in range(TOTAL_RECORDS):

    severity = rng.uniform(0, 1)

    latency = max(
        20,
        rng.normal(150 + severity * 1800, 350)
    )

    failed_checks = rng.binomial(
        10,
        0.65 * severity
    )

    retry_count = rng.poisson(
        0.5 + severity * 4
    )

    queue_size = rng.poisson(
        50 + severity * 450
    )

    provider_health = np.clip(
        rng.normal(100 - severity * 70, 15),
        0,
        100
    )

    confirmation_probability = np.clip(
        0.95 - severity * 0.85,
        0.05,
        0.95
    )

    confirmed = rng.binomial(
        1,
        confirmation_probability
    )

    records.append({
        "case_id": i + 1,
        "latency_ms": round(latency, 2),
        "failed_checks": failed_checks,
        "retry_count": retry_count,
        "queue_size": queue_size,
        "provider_health": round(provider_health, 2),
        "confirmed_by_180s": confirmed
    })

df = pd.DataFrame(records)

output_file = DATA_DIR / "ml_dataset.csv"

df.to_csv(output_file, index=False)

print("\nRESOLVE AI - ML DATASET GENERATOR")
print("=" * 50)

print("\nTotal records:", len(df))
print("Total columns:", len(df.columns))

print("\nTarget distribution:")
print(df["confirmed_by_180s"].value_counts())

print("\nMissing values:")
print(df.isnull().sum())

print("\nSample records:")
print(df.head())

print("\nDataset saved successfully!")