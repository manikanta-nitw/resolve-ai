from database.connection import get_connection
from ml.predict import predict_confirmation


def collect_evidence(state):

    transaction_id = state["transaction_id"]
    cutoff = state["cutoff_seconds"]

    with get_connection() as conn:

        conn.execute(
            "SET TRANSACTION ISOLATION LEVEL "
            "REPEATABLE READ, READ ONLY"
        )

        cursor = conn.execute("""
            SELECT
                transaction_id,
                customer_id,
                amount_cents,
                currency,
                transaction_type,
                status
            FROM transactions
            WHERE transaction_id = %s
        """, (transaction_id,))

        row = cursor.fetchone()

        if row is None:
            raise LookupError("Transaction not found")

        columns = [
            column.name
            for column in cursor.description
        ]

        transaction = dict(zip(columns, row))

        transaction["transaction_id"] = str(
            transaction["transaction_id"]
        )

        cursor = conn.execute("""
            SELECT
                event_id,
                amount_cents,
                currency,
                event_status,
                arrival_seconds
            FROM payment_events
            WHERE transaction_id = %s
              AND arrival_seconds <= %s
            ORDER BY arrival_seconds, id
        """, (transaction_id, cutoff))

        columns = [
            column.name
            for column in cursor.description
        ]

        events = [
            dict(zip(columns, event))
            for event in cursor.fetchall()
        ]

        credited = conn.execute("""
            SELECT EXISTS (
                SELECT 1
                FROM ledger
                WHERE transaction_id = %s
            )
        """, (transaction_id,)).fetchone()[0]

    return {
        "transaction": transaction,
        "payment_events": events,
        "already_credited": credited,
        "investigation_trace": [
            "Transaction retrieved",
            "Payment events retrieved",
            "Ledger verification completed"
        ]
    }


def analyze_events(state):

    transaction = state["transaction"]
    events = state["payment_events"]

    mismatch = any(
        event["amount_cents"] != transaction["amount_cents"]
        or event["currency"] != transaction["currency"]
        for event in events
    )

    settled_count = sum(
        event["event_status"] == "SETTLED"
        for event in events
    )

    return {
        "mismatch": mismatch,
        "settled_count": settled_count,
        "investigation_trace": (
            state["investigation_trace"]
            + ["Payment event analysis completed"]
        )
    }


def run_prediction(state):

    prediction = predict_confirmation(
        state["telemetry"]
    )

    return {
        "ml_prediction": prediction,
        "investigation_trace": (
            state["investigation_trace"]
            + ["ML prediction completed"]
        )
    }


def policy_validation(state):

    transaction = state["transaction"]

    requires_approval = False

    if transaction["transaction_type"] != "DEPOSIT":

        decision = "UNSUPPORTED"
        reason = "Only deposits are supported"

    elif transaction["status"] != "SUCCESS":

        decision = "ESCALATE"
        reason = "Transaction is not successful"

    elif state["mismatch"]:

        decision = "MANUAL_REVIEW"
        reason = "Payment amount or currency mismatch"

    elif state["already_credited"]:

        decision = "ALREADY_CREDITED"
        reason = "Existing ledger entry detected"

    elif state["settled_count"] > 1:

        decision = "DUPLICATE_DETECTED"
        reason = "Multiple settlement events detected"

    elif state["settled_count"] == 0:

        if state["cutoff_seconds"] >= 180:

            decision = "ESCALATE"
            reason = "Confirmation deadline exceeded"

        else:

            decision = "WAIT"
            reason = "Waiting for payment confirmation"

    else:

        decision = "PENDING_HUMAN_APPROVAL"
        reason = "Payment verified successfully"
        requires_approval = True

    return {
        "decision": decision,
        "reason": reason,
        "requires_approval": requires_approval,
        "investigation_trace": (
            state["investigation_trace"]
            + ["Policy validation completed"]
        )
    }