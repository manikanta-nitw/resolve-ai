from fastapi import HTTPException
from psycopg.errors import NoDataFound, RaiseException
from psycopg.rows import dict_row
from database.connection import get_connection


def _execute(sql, params):
    try:
        with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchone()
    except NoDataFound as exc:
        raise HTTPException(404, exc.diag.message_primary) from exc
    except RaiseException as exc:
        raise HTTPException(409, exc.diag.message_primary) from exc


def request_approval(transaction_id):
    return _execute("SELECT * FROM resolve_request(%s)", (transaction_id,))


def review_approval(approval_id, decision, reviewer, comment):
    result = _execute(
        "SELECT * FROM resolve_review(%s,%s,%s,%s)",
        (approval_id, decision, reviewer, comment),
    )
    result["credit_executed"] = result["status"] == "APPROVED"
    return result
