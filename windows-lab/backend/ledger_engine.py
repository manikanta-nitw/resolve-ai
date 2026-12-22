from database.connection import get_connection


def process_credits(conn, cutoff_seconds):

    query = """
        INSERT INTO ledger (
            transaction_id,
            customer_id,
            amount_cents,
            currency
        )

        SELECT
            t.transaction_id,
            t.customer_id,
            t.amount_cents,
            t.currency

        FROM transactions t

        JOIN payment_events e
            ON t.transaction_id = e.transaction_id

        WHERE t.transaction_type = 'DEPOSIT'
          AND t.status = 'SUCCESS'
          AND e.arrival_seconds <= %s

        GROUP BY
            t.transaction_id,
            t.customer_id,
            t.amount_cents,
            t.currency

        HAVING
            COUNT(*) FILTER (
                WHERE e.event_status = 'SETTLED'
            ) = 1

            AND BOOL_AND(
                e.amount_cents = t.amount_cents
                AND e.currency = t.currency
            )

        ORDER BY t.transaction_id

        ON CONFLICT (transaction_id)
        DO NOTHING

        RETURNING transaction_id;
    """

    with conn.cursor() as cursor:

        cursor.execute(query, (cutoff_seconds,))

        credited = cursor.fetchall()

        audit_query = """
            INSERT INTO audit_logs (
                transaction_id,
                action,
                details
            )
            VALUES (
                %s,
                'SIMULATED_CREDIT',
                jsonb_build_object(
                    'cutoff_seconds',
                    %s::integer
                )
            )
        """

        cursor.executemany(
            audit_query,
            [
                (row[0], cutoff_seconds)
                for row in credited
            ]
        )

        return len(credited)


def verify_ledger(conn):

    with conn.cursor() as cursor:

        cursor.execute("""
            SELECT COUNT(*) FROM ledger
        """)

        credits = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*) FROM ledger_entries
        """)

        entries = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COALESCE(SUM(signed_amount), 0)
            FROM ledger_entries
        """)

        balance = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT transaction_id
                FROM ledger_entries
                GROUP BY transaction_id
                HAVING SUM(signed_amount) <> 0
                    OR COUNT(*) <> 2
            ) AS invalid_entries
        """)

        unbalanced = cursor.fetchone()[0]

        print("\nLEDGER VERIFICATION")
        print("-" * 45)
        print("Total credits:", credits)
        print("Total ledger entries:", entries)
        print("Net balance:", balance)
        print("Unbalanced transactions:", unbalanced)

        if balance != 0 or unbalanced != 0:
            raise ValueError("Ledger verification failed")

        print("Ledger verification: PASSED")


if __name__ == "__main__":

    with get_connection() as conn:

        try:

            print("\nRESOLVE AI - LEDGER ENGINE")
            print("=" * 50)

            first_run = process_credits(conn, 60)

            print("First execution:", first_run)

            second_run = process_credits(conn, 60)

            print("Repeated execution:", second_run)

            third_run = process_credits(conn, 180)

            print("Delayed credits:", third_run)

            fourth_run = process_credits(conn, 180)

            print("Final retry:", fourth_run)

            verify_ledger(conn)

            if (
                first_run == 2121
                and second_run == 0
                and third_run == 157
                and fourth_run == 0
            ):
                print("\nIDEMPOTENCY TEST: PASSED")
            else:
                raise ValueError("Unexpected credit counts")

        finally:

            conn.rollback()

            print("\nSimulation rolled back.")
            print("Original database preserved.")