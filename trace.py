"""Follow a single $500 deposit through two deliveries and a worker retry."""
from resolve import connect, replay, setup


def trace(db):
    db.execute("INSERT INTO deposits VALUES (10482, 7, 50000, 'USD', 'settled')")
    db.execute("""
        INSERT INTO deliveries(deposit_id,event_id,state,cents,currency,arrived_s)
        VALUES (10482,'e1','settled',50000,'USD',130),
               (10482,'e2','settled',50000,'USD',135)
    """)
    for second, description in [(60, "Waiting"), (130, "Confirmed"),
                                (135, "Second event ID"), (135, "Worker retry")]:
        posted = replay(db, second, key=10482)
        total = db.execute("SELECT coalesce(sum(cents),0) FROM journal WHERE wallet=7").fetchone()[0]
        print(f"T+{second:3}s  {description:18}  new credits {len(posted)}  wallet {total} cents")
    for row in db.execute("SELECT account,signed_cents FROM entries ORDER BY account"):
        print(f"{row[0]:12} {row[1]:+d} cents")


if __name__ == "__main__":
    with connect() as db, db.transaction():
        db.execute("SET LOCAL search_path TO pg_temp")
        db.execute("CREATE TEMP TABLE session_marker (id integer)")
        setup(db)
        trace(db)
