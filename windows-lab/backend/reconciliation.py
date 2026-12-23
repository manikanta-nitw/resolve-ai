from database.connection import get_connection
from collections import Counter


def reconcile_transactions(cutoff_seconds=60):

    query = """
        SELECT
            t.transaction_id,
            t.customer_id,
            t.amount_cents,
            t.currency,

            COUNT(e.id) AS event_count,

            COUNT(e.id) FILTER (
                WHERE e.event_status = 'SETTLED'
            ) AS settled_count,

            COALESCE(
                BOOL_OR(
                    e.amount_cents <> t.amount_cents
                    OR e.currency <> t.currency
                ),
                FALSE
            ) AS mismatch,

            EXISTS (
                SELECT 1
                FROM ledger l
                WHERE l.transaction_id = t.transaction_id
            ) AS already_credited

        FROM transactions t

        LEFT JOIN payment_events e
            ON t.transaction_id = e.transaction_id
            AND e.arrival_seconds <= %s

        WHERE t.transaction_type = 'DEPOSIT'
          AND t.status = 'SUCCESS'

        GROUP BY
            t.transaction_id,
            t.customer_id,
            t.amount_cents,
            t.currency

        ORDER BY t.transaction_id
    """

    results = []

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute(query, (cutoff_seconds,))

            transactions = cursor.fetchall()

            for row in transactions:

                (
                    transaction_id,
                    customer_id,
                    amount_cents,
                    currency,
                    event_count,
                    settled_count,
                    mismatch,
                    already_credited
                ) = row

                if mismatch:
                    decision = "MANUAL_REVIEW"

                elif already_credited:
                    decision = "ALREADY_CREDITED"

                elif settled_count == 0:

                    if cutoff_seconds < 180:
                        decision = "WAIT"

                    else:
                        decision = "ESCALATE"

                elif settled_count > 1:
                    decision = "DUPLICATE_DETECTED"

                else:
                    decision = "READY_FOR_CREDIT"

                results.append({
                    "transaction_id": str(transaction_id),
                    "customer_id": customer_id,
                    "amount_cents": amount_cents,
                    "currency": currency,
                    "event_count": event_count,
                    "decision": decision
                })

    return results


def display_report(results, cutoff_seconds):

    summary = Counter(
        item["decision"] for item in results
    )

    print("\n" + "=" * 55)
    print("      RESOLVE AI - RECONCILIATION ENGINE")
    print("=" * 55)

    print(f"Observation time: {cutoff_seconds} seconds")
    print(f"Total deposits investigated: {len(results)}")

    print("-" * 55)

    for decision, count in sorted(summary.items()):
        print(f"{decision:<35} {count}")

    print("=" * 55)


if __name__ == "__main__":

    results_60 = reconcile_transactions(60)
    display_report(results_60, 60)

    results_180 = reconcile_transactions(180)
    display_report(results_180, 180)