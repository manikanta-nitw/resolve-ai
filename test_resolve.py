"""Integration tests. Each test owns a unique disposable schema."""
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from baseline import measure
from resolve import connect, generate, replay, setup


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.schema = "test_" + uuid4().hex
        self.db = connect()
        self.addCleanup(self.db.close)
        self.db.execute(f"CREATE SCHEMA {self.schema}")
        self.addCleanup(self.db.execute, f"DROP SCHEMA {self.schema} CASCADE")
        self.db.execute(f"SET search_path TO {self.schema}")
        setup(self.db)

    def deposit(self, state="settled"):
        self.db.execute("INSERT INTO deposits VALUES(1,7,50000,'USD',%s)", (state,))

    def event(self, name="e1", state="settled", cents=50000, currency="USD", at=2):
        self.db.execute("""
            INSERT INTO deliveries(deposit_id,event_id,state,cents,currency,arrived_s)
            VALUES(1,%s,%s,%s,%s,%s)
        """, (name, state, cents, currency, at))

    def test_two_event_ids_one_effect(self):
        self.deposit()
        self.event()
        self.event()
        self.event("e2")
        self.assertEqual(replay(self.db, 60), [(1,)])
        self.assertEqual(replay(self.db, 60), [])
        self.assertEqual(self.db.execute(
            "SELECT account,signed_cents FROM entries ORDER BY account"
        ).fetchall(), [("clearing", 50000), ("wallet/7", -50000)])

    def test_missing_then_late(self):
        self.deposit()
        self.assertEqual(replay(self.db, 60), [])
        self.event(at=130)
        self.assertEqual(replay(self.db, 129), [])
        self.assertEqual(replay(self.db, 130), [(1,)])

    def test_stale_pending_cannot_reverse_credit(self):
        self.deposit()
        self.event()
        self.event("p1", "pending", at=10)
        self.assertEqual(replay(self.db, 5), [(1,)])
        self.assertEqual(replay(self.db, 12), [])
        self.assertEqual(self.db.execute("SELECT count(*) FROM journal").fetchone(), (1,))

    def test_unconfirmed_provider(self):
        self.deposit("pending")
        self.event()
        self.assertEqual(replay(self.db, 60), [])

    def test_inconsistent_amount(self):
        self.deposit()
        self.event()
        self.event("e2", cents=49999)
        self.assertEqual(replay(self.db, 60), [])

    def test_currency_conflict(self):
        self.deposit()
        self.event(currency="EUR")
        self.assertEqual(replay(self.db, 60), [])

    def test_concurrent_workers(self):
        self.deposit()
        self.event()
        start = threading.Barrier(2, timeout=10)

        def worker(_):
            with connect() as other:
                other.execute(f"SET search_path TO {self.schema}")
                other.execute("SET statement_timeout = '10s'")
                start.wait()
                return len(replay(other, 60, key=1))

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(worker, range(2))), [0, 1])

    def test_batch(self):
        generate(self.db, 10000, 42)
        self.assertEqual(measure(self.db), (1177, 575))
        self.assertEqual(len(replay(self.db, 60)), self.db.execute(
            "SELECT count(*) FROM truth WHERE scenario IN ('normal','duplicate','out_of_order')"
        ).fetchone()[0])
        self.assertEqual(replay(self.db, 60), [])
        replay(self.db, 180)
        self.assertEqual(self.db.execute("""
            SELECT count(*) FROM truth LEFT JOIN journal USING(deposit_id)
            WHERE (scenario IN ('missing','mismatch')) <> (wallet IS NULL)
        """).fetchone(), (0,))
