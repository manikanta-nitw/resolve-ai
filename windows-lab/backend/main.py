"""RESOLVE AI · Windows lab. Bind to 127.0.0.1 only."""
import json
from pathlib import Path
from collections import Counter
from uuid import UUID

from fastapi import FastAPI, Body, Query, HTTPException
from psycopg.rows import dict_row
from agents.workflow import investigate_transaction
from backend.approval_engine import request_approval, review_approval
from backend.cache import get_cached_prediction, save_prediction
from backend.reconciliation import reconcile_transactions
from backend.schemas import PredictionRequest, ApprovalReview
from database.connection import get_connection, get_redis
from ml.predict import predict_confirmation

BASE_DIR = Path(__file__).resolve().parent.parent
app = FastAPI(title="RESOLVE AI", version="1.2.0",
              description="Local simulated payment investigation and human review")


def rows(sql, params=()):
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


@app.get("/", tags=["System"])
def home():
    return {"application": app.title, "version": app.version, "status": "Running",
            "environment": "Simulation", "documentation": "/docs"}


@app.get("/health", tags=["System"])
def health_check():
    try:
        pg = bool(rows("SELECT 1"))
    except Exception:
        pg = False
    try:
        cache = bool(get_redis().ping())
    except Exception:
        cache = False
    return {"postgresql": pg, "redis": cache,
            "status": "Healthy" if pg and cache else "Degraded"}


@app.get("/dashboard", tags=["Dashboard"])
def dashboard():
    return rows("""
        SELECT count(*) AS total_transactions,
            count(*) FILTER (WHERE status='SUCCESS') AS successful_transactions,
            count(*) FILTER (WHERE status='FAILED') AS failed_transactions,
            count(*) FILTER (WHERE status='PENDING') AS pending_transactions,
            count(*) FILTER (WHERE transaction_type='DEPOSIT' AND status='SUCCESS')
                AS eligible_deposits,
            coalesce(sum(amount_cents),0)/100.0 AS total_transaction_volume_usd,
            (SELECT count(*) FROM payment_events) AS payment_events,
            (SELECT count(*) FROM ledger) AS ledger_credits,
            (SELECT count(*) FROM audit_logs) AS audit_logs,
            (SELECT count(*) FROM approval_requests WHERE status='PENDING') AS pending_approvals
        FROM transactions
    """)[0]


@app.get("/transactions", tags=["Transactions"])
def get_transactions(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    return rows("""SELECT * FROM transactions ORDER BY transaction_time DESC,
                   transaction_id LIMIT %s OFFSET %s""", (limit, offset))


@app.get("/transactions/{transaction_id}", tags=["Transactions"])
def get_transaction(transaction_id: UUID):
    items = rows("SELECT * FROM transactions WHERE transaction_id=%s", (transaction_id,))
    if not items:
        raise HTTPException(404, "Transaction not found")
    return items[0]


@app.get("/payment-events/{transaction_id}", tags=["Transactions"])
def get_payment_events(transaction_id: UUID, cutoff_seconds: int = Query(60, ge=0, le=3600)):
    get_transaction(transaction_id)
    events = rows("""
        SELECT event_id, transaction_id, amount_cents, currency, event_status, arrival_seconds
        FROM payment_events WHERE transaction_id=%s AND arrival_seconds<=%s
        ORDER BY arrival_seconds,id
    """, (transaction_id, cutoff_seconds))
    return {"transaction_id": transaction_id, "cutoff_seconds": cutoff_seconds,
            "total_events": len(events), "events": events}


@app.get("/reconciliation", tags=["Reconciliation"])
def reconciliation(cutoff_seconds: int = Query(60, ge=0, le=3600)):
    results = reconcile_transactions(cutoff_seconds)
    return {"cutoff_seconds": cutoff_seconds, "total_investigated": len(results),
            "decisions": dict(Counter(item["decision"] for item in results))}


@app.post("/predict", tags=["Machine Learning"])
def predict(request: PredictionRequest):
    data = request.model_dump()
    key = "resolve:prediction:v1:" + json.dumps(data, sort_keys=True)
    cached = get_cached_prediction(key)
    if cached is not None:
        return {**cached, "cached": True}
    result = predict_confirmation(data)
    save_prediction(key, result)
    return {**result, "cached": False}


@app.get("/model/metrics", tags=["Machine Learning"])
def model_metrics():
    path = BASE_DIR / "reports" / "test_metrics.json"
    if not path.is_file():
        raise HTTPException(404, "Model metrics unavailable")
    return json.loads(path.read_text(encoding="utf-8"))


@app.post("/investigate/{transaction_id}", tags=["AI Investigation Agent"])
def investigate(transaction_id: UUID, cutoff_seconds: int = Query(60, ge=0, le=3600),
                telemetry: PredictionRequest | None = Body(default=None)):
    try:
        report = investigate_transaction(
            transaction_id=transaction_id, cutoff_seconds=cutoff_seconds,
            telemetry=telemetry.model_dump() if telemetry else None,
        )
    except LookupError as exc:
        raise HTTPException(404, "Transaction not found") from exc
    return {"success": True, "agent": "RESOLVE AI Investigator",
            "transaction_id": transaction_id, "cutoff_seconds": cutoff_seconds, "result": report}


@app.get("/ledger/summary", tags=["Ledger"])
def ledger_summary():
    result = rows("""
        WITH checks AS (
            SELECT transaction_id,count(*) AS n,sum(signed_amount) AS net
            FROM ledger_entries GROUP BY transaction_id
        )
        SELECT (SELECT count(*) FROM ledger) AS total_credits,
               (SELECT coalesce(sum(amount_cents),0)/100.0 FROM ledger) AS total_credited_usd,
               coalesce(sum(n),0)::bigint AS total_ledger_entries,
               coalesce(sum(net),0)::bigint AS net_balance_cents,
               count(*) FILTER (WHERE n<>2 OR net<>0) AS unbalanced_transactions
        FROM checks
    """)[0]
    balanced = (result["total_ledger_entries"] == result["total_credits"] * 2
                and result["net_balance_cents"] == 0 and result["unbalanced_transactions"] == 0)
    return {**result, "ledger_status": "BALANCED" if balanced else "UNBALANCED"}


@app.get("/audit-logs", tags=["Audit Logs"])
def get_audit_logs(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    logs = rows("SELECT * FROM audit_logs ORDER BY created_at DESC,id DESC LIMIT %s OFFSET %s",
                (limit, offset))
    return {"total_returned": len(logs), "logs": logs}


@app.post("/approvals/request/{transaction_id}", tags=["Human Approval"])
def create_approval(transaction_id: UUID):
    """Create or reuse a proposal at the final 180-second simulation snapshot."""
    return request_approval(transaction_id)


@app.get("/approvals", tags=["Human Approval"])
def list_approvals(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    approvals = rows("""SELECT * FROM approval_requests ORDER BY approval_id DESC
                        LIMIT %s OFFSET %s""", (limit, offset))
    return {"total_returned": len(approvals), "approvals": approvals}


@app.post("/approvals/{approval_id}/review", tags=["Human Approval"])
def process_approval(approval_id: int, request: ApprovalReview):
    return review_approval(approval_id, request.decision, request.reviewer, request.comment)
