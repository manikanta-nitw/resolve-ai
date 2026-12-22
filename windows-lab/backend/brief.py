"""Read-only investigation briefs. Launch backend.brief:app on localhost."""
import json
import os
from uuid import UUID
import httpx
from fastapi import HTTPException, Query
from fastapi.responses import HTMLResponse, FileResponse
from backend.console import app, WEB, investigate


@app.get("/brief", include_in_schema=False)
def page():
    html = (WEB / "resolve.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("/console.js", "/brief.js"))


@app.get("/brief.js", include_in_schema=False)
def javascript18():
    return FileResponse(WEB / "brief.js", media_type="text/javascript")


NEXT = {
    "WAIT": "Wait for more evidence and recheck at 180 seconds.",
    "PENDING_HUMAN_APPROVAL": "A human must review the evidence before posting.",
    "DUPLICATE_DETECTED": "Reconcile repeated messages before any further action.",
    "MANUAL_REVIEW": "Compare provider and transaction records manually.",
    "ESCALATE": "Escalate the unresolved case to operations.",
    "ALREADY_CREDITED": "Do not post another credit.",
    "UNSUPPORTED": "Route this case outside the deposit workflow."
}


@app.post("/lab/brief/{transaction_id}", tags=["Console"])
def brief(transaction_id: UUID, cutoff_seconds: int = Query(60, ge=0, le=180),
          external: bool = False):
    state = investigate(transaction_id, cutoff_seconds, None)["result"]
    decision = state["decision"]
    events = [e for e in state["payment_events"] if e["arrival_seconds"] <= cutoff_seconds]
    tx = state["transaction"]
    evidence = [
        f"At {cutoff_seconds}s, {len(events)} payment message(s) were visible.",
        "Ledger credit recorded." if state["already_credited"] else "No ledger credit recorded."
    ]
    for e in events:
        match = (e["amount_cents"], e["currency"]) == (tx["amount_cents"], tx["currency"])
        evidence.append(f"At {e['arrival_seconds']}s: {e['event_status']}. Amount and currency "
                        + ("match." if match else "do not match."))
    out = dict(decision=decision, evidence=evidence, source="Local rules",
               summary=state.get("reason") or decision, next_step=NEXT.get(decision,"Refer to operations."),
               automatic_credit_authorized=False)
    if not external:
        return out
    key = os.getenv("RESOLVE_API_KEY")
    if not key:
        raise HTTPException(409, "External model disabled. Use the local brief.")
    facts = dict(policy=decision, observations=evidence)
    try:
        r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=15,
            headers={"Authorization": "Bearer " + key},
            json={"model":os.getenv("RESOLVE_MODEL","gpt-4o-mini"), "max_completion_tokens":180,
                  "messages":[{"role":"system","content":
                    "Explain the supplied policy outcome to a payment reviewer in one or two short "
                    "sentences using only these observations. Describe evidence and uncertainty. "
                    "Do not recommend actions, invent details or claim authorization."},
                    {"role":"user","content":json.dumps(facts)}]})
        r.raise_for_status()
        choice = r.json()["choices"][0]
        note = choice["message"]["content"].strip()
        if choice.get("finish_reason") != "stop" or not 1 <= len(note) <= 500:
            raise ValueError()
        out.update(source="AI draft · verify against evidence", summary=note)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, AttributeError, ValueError):
        out["source"] = "Local rules · AI unavailable"
    return out
