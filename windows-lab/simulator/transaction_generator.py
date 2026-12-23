import random
import pandas as pd
from faker import Faker
from pathlib import Path
from datetime import datetime

fake = Faker()

random.seed(42)
Faker.seed(42)

TOTAL_TRANSACTIONS = 10000

def generate_transaction():

    transaction = {
        "transaction_id": fake.uuid4(),

        "customer_id": random.randint(1000, 9999),

        "amount_cents": random.randint(1000, 500000),

        "currency": "USD",

        "transaction_type": random.choice([
            "DEPOSIT",
            "WITHDRAWAL",
            "TRANSFER"
        ]),

        "status": random.choices(
            ["SUCCESS", "PENDING", "FAILED"],
            weights=[85, 10, 5],
            k=1
        )[0],

        "timestamp": fake.date_time_between(
            start_date=datetime(2026, 11, 1),
            end_date=datetime(2026, 12, 21)
        )
    }

    return transaction


def main():

    transactions = []

    for _ in range(TOTAL_TRANSACTIONS):
        transactions.append(generate_transaction())

    df = pd.DataFrame(transactions)

    data_folder = Path(__file__).resolve().parent.parent / "data"

    data_folder.mkdir(parents=True, exist_ok=True)

    output_file = data_folder / "transactions.csv"

    df.to_csv(output_file, index=False)

    print("\nRESOLVE AI - Transaction Generator")
    print("----------------------------------")
    print(df.head())

    print("\nTotal transactions:", len(df))

    print("\nTransaction status distribution:")
    print(df["status"].value_counts())

    print("\nDataset saved successfully!")
    print("Location:", output_file)


if __name__ == "__main__":
    main()