from pathlib import Path
from connection import get_connection

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

imports = [
    (
        "transactions.csv",
        """
        COPY transactions (
            transaction_id,
            customer_id,
            amount_cents,
            currency,
            transaction_type,
            status,
            transaction_time
        )
        FROM STDIN WITH (FORMAT CSV, HEADER TRUE)
        """
    ),
    (
        "payment_events.csv",
        """
        COPY payment_events (
            transaction_id,
            event_id,
            amount_cents,
            currency,
            event_status,
            arrival_seconds
        )
        FROM STDIN WITH (FORMAT CSV, HEADER TRUE)
        """
    ),
    (
        "scenario_labels.csv",
        """
        COPY scenario_labels (
            transaction_id,
            scenario
        )
        FROM STDIN WITH (FORMAT CSV, HEADER TRUE)
        """
    )
]

with get_connection() as conn:

    with conn.cursor() as cursor:

        cursor.execute("""
            SELECT EXISTS (SELECT 1 FROM transactions)
                OR EXISTS (SELECT 1 FROM payment_events)
                OR EXISTS (SELECT 1 FROM scenario_labels)
        """)

        if cursor.fetchone()[0]:
            raise SystemExit("Data already exists. Import skipped.")

        for filename, query in imports:

            file_path = DATA_DIR / filename

            with file_path.open("rb") as file:

                with cursor.copy(query) as copy:

                    while chunk := file.read(65536):
                        copy.write(chunk)

            print("Loaded:", filename)

        cursor.execute("""
            SELECT
                (SELECT COUNT(*) FROM transactions),
                (SELECT COUNT(*) FROM payment_events),
                (SELECT COUNT(*) FROM scenario_labels)
        """)

        counts = cursor.fetchone()

        if counts != (10000, 2961, 2805):
            raise ValueError(
                f"Unexpected row counts: {counts}"
            )

print("\nRESOLVE AI - Database Import Successful")
print("---------------------------------------")
print("Transactions:", counts[0])
print("Payment events:", counts[1])
print("Scenario labels:", counts[2])