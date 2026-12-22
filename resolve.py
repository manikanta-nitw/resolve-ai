"""Synthetic deposit replay. Run with Python 3.11+ and a disposable PostgreSQL DB."""
import argparse
import os
import random
from pathlib import Path

import psycopg

SCENARIOS = ("normal", "missing", "delayed", "duplicate", "out_of_order", "mismatch")


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def setup(db):
    db.execute(Path(__file__).with_name("schema.sql").read_text())


def generate(db, count, seed):
    """Snapshot at 60 seconds. Provider state is a trusted simulator observation."""
    if not 1 <= count <= 100_000:
        raise ValueError("Choose 1 to 100000 deposits")
    rng = random.Random(seed)
    with db.transaction():
        with db.cursor() as cur:
            rows, events, labels = [], [], []
            for key in range(1, count + 1):
                scenario = rng.choices(SCENARIOS, weights=(70, 6, 6, 7, 5, 6))[0]
                cents = rng.randint(100, 100000)
                rows.append((key, rng.randint(1, 500), cents, "USD", "settled"))
                labels.append((key, scenario))
                if scenario == "missing":
                    continue
                delay = rng.randint(1, 15)
                if scenario == "delayed":
                    delay += 120
                amount = cents + (1 if scenario == "mismatch" else 0)
                event = (key, f"e{key}", "settled", amount, "USD")
                events.append((*event, delay))
                if scenario == "duplicate":
                    events.append((*event, delay + 3))
                if scenario == "out_of_order":
                    events.append((key, f"p{key}", "pending", cents, "USD", delay + 5))
            for command, data in [
                ("COPY deposits FROM STDIN", rows),
                ("COPY truth FROM STDIN", labels),
                ("COPY deliveries(deposit_id,event_id,state,cents,currency,arrived_s) FROM STDIN", events),
            ]:
                with cur.copy(command) as stream:
                    for row in data:
                        stream.write_row(row)


def replay(db, seconds, key=None):
    """Credit each eligible deposit once. Return only newly inserted IDs."""
    if seconds < 0:
        raise ValueError("Snapshot time must be non-negative")
    # A pending update never reverses a settlement. Conflicting evidence
    # observed by the cutoff vetoes a new post, even if a valid event exists.
    return db.execute("""
        INSERT INTO journal(deposit_id,wallet,cents,currency)
        SELECT d.id,d.wallet,d.cents,d.currency
        FROM deposits d JOIN deliveries e ON e.deposit_id=d.id
        WHERE d.provider_state='settled' AND e.arrived_s <= %s
          AND (%s::bigint IS NULL OR d.id=%s)
        GROUP BY d.id
        HAVING bool_or(e.state='settled')
           AND bool_and(e.cents=d.cents AND e.currency=d.currency)
        ORDER BY d.id
        ON CONFLICT (deposit_id) DO NOTHING
        RETURNING deposit_id
    """, (seconds, key, key)).fetchall()


def report(db):
    print("Scenario          Deposits    Credited      Held")
    for label, total, posted in db.execute("""
        SELECT scenario,count(*),count(j.deposit_id)
        FROM truth t LEFT JOIN journal j USING(deposit_id)
        GROUP BY scenario ORDER BY scenario
    """):
        print(f"{label:16} {total:9} {posted:11} {total-posted:9}")
    print("Unbalanced deposits:", db.execute("""
        SELECT count(*) FROM (SELECT deposit_id FROM entries GROUP BY deposit_id
        HAVING count(*) <> 2 OR sum(signed_cents) <> 0) broken
    """).fetchone()[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()
    with connect() as db, db.transaction():
        # A temporary schema isolates each demo. No existing table is dropped.
        db.execute("SET LOCAL search_path TO pg_temp")
        db.execute("CREATE TEMP TABLE session_marker (id integer)")
        setup(db)
        generate(db, args.count, args.seed)
        for seconds in (60, 60, 180):
            print(f"\nT+{seconds}s | {len(replay(db, seconds))} new credits")
            report(db)


if __name__ == "__main__":
    main()
