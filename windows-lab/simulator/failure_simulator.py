import pandas as pd
import random
from pathlib import Path

random.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

df = pd.read_csv(DATA_DIR / "transactions.csv")

scenarios = [
    "NORMAL",
    "MISSING_WEBHOOK",
    "DELAYED_CONFIRMATION",
    "DUPLICATE_EVENT",
    "AMOUNT_MISMATCH",
    "OUT_OF_ORDER"
]

weights = [70, 6, 6, 7, 6, 5]

events = []
labels = []

for row in df.itertuples(index=False):

    if row.transaction_type != "DEPOSIT":
        continue

    if row.status != "SUCCESS":
        continue

    scenario = random.choices(
        scenarios,
        weights=weights,
        k=1
    )[0]

    labels.append({
        "transaction_id": row.transaction_id,
        "scenario": scenario
    })

    if scenario == "MISSING_WEBHOOK":
        continue

    delay = random.randint(1, 15)
    amount = row.amount_cents

    if scenario == "DELAYED_CONFIRMATION":
        delay += 120

    if scenario == "AMOUNT_MISMATCH":
        amount += random.randint(1, 100)

    event = {
        "transaction_id": row.transaction_id,
        "event_id": f"EVT-{row.transaction_id}",
        "amount_cents": amount,
        "currency": row.currency,
        "event_status": "SETTLED",
        "arrival_seconds": delay
    }

    events.append(event)

    if scenario == "DUPLICATE_EVENT":
        duplicate = event.copy()
        duplicate["arrival_seconds"] += 3
        events.append(duplicate)

    if scenario == "OUT_OF_ORDER":
        pending = event.copy()
        pending["event_id"] += "-P"
        pending["event_status"] = "PENDING"
        pending["arrival_seconds"] += 5
        events.append(pending)

events_df = pd.DataFrame(events)
labels_df = pd.DataFrame(labels)

events_df.to_csv(
    DATA_DIR / "payment_events.csv",
    index=False
)

labels_df.to_csv(
    DATA_DIR / "scenario_labels.csv",
    index=False
)

print("\nRESOLVE AI - Failure Simulator")
print("--------------------------------")
print("Eligible deposits:", len(labels_df))
print("Total payment events:", len(events_df))

print("\nScenario distribution:")
print(labels_df["scenario"].value_counts())

print("\nSimulation completed successfully!")