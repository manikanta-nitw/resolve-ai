"""Start from project root with python -m uvicorn backend.console:app --reload"""
import json
import os
from uuid import UUID
from pathlib import Path

import httpx
from fastapi import HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.main import app, rows, investigate

WEB = Path(__file__).resolve().parents[1] / "frontend"
app.version = "1.3.0"
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method == "POST" and origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail": "Local console only"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/console", include_in_schema=False)
def console():
    return FileResponse(WEB / "resolve.html")


@app.get("/console.js", include_in_schema=False)
def javascript():
    return FileResponse(WEB / "resolve.js", media_type="text/javascript")


@app.get("/lab/samples", tags=["Console"])
def samples():
    # Labels populate the demonstration picker only. Never send them to a predictor.
    cases = rows("""
        SELECT DISTINCT ON (s.scenario) s.scenario, s.transaction_id, t.amount_cents
        FROM scenario_labels s JOIN transactions t USING(transaction_id)
        LEFT JOIN ledger l USING(transaction_id)
        ORDER BY s.scenario,(l.transaction_id IS NOT NULL),s.transaction_id
    """)
    return {"cases":cases, "model_enabled":bool(os.getenv("RESOLVE_API_KEY"))}


OPTIONS = ("WAIT", "MANUAL_REVIEW", "ESCALATE", "DUPLICATE_DETECTED",
           "ALREADY_CREDITED", "PENDING_HUMAN_APPROVAL", "UNSUPPORTED")


@app.post("/lab/opinion/{transaction_id}", tags=["Console"])
def opinion(transaction_id: UUID, cutoff_seconds: int = Query(60, ge=0, le=180)):
    """Optional paid, read-only assessment. Only sends anonymised synthetic facts."""
    key = os.getenv("RESOLVE_API_KEY")
    if not key:
        raise HTTPException(409, "External model disabled")
    state = investigate(transaction_id, cutoff_seconds, None)["result"]
    tx = state["transaction"]
    facts = {
        "type":tx["transaction_type"], "status":tx["status"],
        "amount_cents":tx["amount_cents"], "currency":tx["currency"],
        "elapsed_seconds":cutoff_seconds, "credited":state["already_credited"],
        "messages":[{k:e[k] for k in ("amount_cents","currency","event_status","arrival_seconds")}
                    for e in state["payment_events"]]
    }
    instructions = (
        "Classify this fictional case. Return exactly one label, no punctuation. "
        "First matching rule wins. Non-deposit UNSUPPORTED. Non-success ESCALATE. "
        "Amount or currency discrepancy MANUAL_REVIEW. Credited ALREADY_CREDITED. "
        "Multiple settled messages DUPLICATE_DETECTED. No settled messages WAIT "
        "before 180 seconds or ESCALATE from 180. Otherwise PENDING_HUMAN_APPROVAL."
    )
    try:
        response = httpx.post("https://api.openai.com/v1/chat/completions",
            headers={"Authorization":"Bearer " + key}, timeout=15,
            json={"model":os.getenv("RESOLVE_MODEL","gpt-4o-mini"),
                  "messages":[{"role":"system","content":instructions},
                              {"role":"user","content":json.dumps(facts)}]})
        response.raise_for_status()
        result = response.json()["choices"][0]["message"]["content"].strip()
        if result not in OPTIONS:
            raise ValueError()
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "Model unavailable or invalid reply. No credit issued.") from None
    return {"opinion":result, "policy":state["decision"], "agrees":result==state["decision"],
            "automatic_credit_authorized":False}
