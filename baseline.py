"""Measure delayed confirmations in Day 1 without exposing future evidence to the model."""
from resolve import connect, generate, setup
from triage import CUTOFF, HORIZON


def measure(db):
    # No delivery by 60s excludes normal, duplicate, stale and mismatched cases.
    # Only the outcome query may look beyond that cutoff.
    return db.execute("""
        WITH waiting AS (
            SELECT d.id FROM deposits d
            WHERE d.provider_state = 'settled' AND NOT EXISTS (
                SELECT 1 FROM deliveries e WHERE e.deposit_id = d.id AND e.arrived_s <= %s
            )
        )
        SELECT count(*), count(*) FILTER (WHERE EXISTS (
            SELECT 1 FROM deliveries e WHERE e.deposit_id = waiting.id
            AND e.state = 'settled' AND e.arrived_s <= %s
        )) FROM waiting
    """, (CUTOFF, HORIZON)).fetchone()


if __name__ == "__main__":
    with connect() as db, db.transaction():
        db.execute("SET LOCAL search_path TO pg_temp")
        db.execute("CREATE TEMP TABLE session_marker (id integer)")
        setup(db)
        generate(db, 10000, 42)
        waiting, later = measure(db)
        print(f"Day 1 | waiting {waiting} | later confirmed {later} | observed rate {later/waiting:.1%}")
