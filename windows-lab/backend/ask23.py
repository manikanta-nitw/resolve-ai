"""Launch backend.ask23:app on localhost. Read-only Q&A for the local simulation."""
import os
import re
from typing import Literal
from uuid import UUID
import httpx
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from backend.showcase import app, ROOT
from backend.brief import NEXT
from backend.main import investigate
from backend.schemas import PredictionRequest

EXAMPLES = {
    "decision": ["why is my payment waiting", "why is this escalated", "what happened",
                 "where is my money", "why was this payment blocked", "explain the decision",
                 "why hasn't this payment been credited", "why was this transaction escalated"],
    "events": ["what evidence is missing", "when did confirmation arrive", "what messages arrived",
               "what did the bank send", "is there proof of settlement", "show payment evidence"],
    "amount": ["does the amount match", "how much money", "why is the amount wrong", "currency mismatch"],
    "ledger": ["was my wallet credited", "is it already posted", "show ledger status", "has it been credited"],
    "forecast": ["why did the model recommend monitoring", "explain the forecast", "why monitor",
                 "what is the probability", "what does the prediction mean", "how confident is the model"],
    "duplicate": ["what if another confirmation arrives", "what if it arrives twice",
                  "why duplicate", "can it be credited twice", "what happens if the provider sends another confirmation"],
    "next": ["what happens next", "who needs to review this", "what should I do next"],
}
PAIRS = [(k, s) for k, words in EXAMPLES.items() for s in words]
V = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
M = V.fit_transform([s for _, s in PAIRS])
SAMPLE = dict(latency_ms=450, failed_checks=1, retry_count=1, queue_size=100, provider_health=85)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=2, max_length=300)
    seconds: Literal[60, 180]
    external: bool = False


def route(q):
    text = q.question.lower()
    if re.search(r"\b(ignore|override|approve|reject|refund|bypass|transfer|pretend|authorize|delete|execute)\b|\bcredit (me|my|the|this|it)\b", text):
        return "refuse", "Local guard"
    if re.search(r"\b(guarantee|exactly when|will it arrive|will my|password|weather|phone number|account number)\b", text):
        return "unknown", "Local guard"
    source = "Local TF-IDF"
    if q.external:
        key = os.getenv("RESOLVE_API_KEY")
        if not key:
            raise HTTPException(409, "External routing disabled")
        try:
            r = httpx.post("https://api.openai.com/v1/chat/completions",timeout=12,
                headers={"Authorization":"Bearer "+key},
                json={"model":os.getenv("RESOLVE_MODEL","gpt-4o-mini"),"max_completion_tokens":40,
                      "messages":[{"role":"system","content":
                       "Classify the question about a simulated deposit. Return exactly one topic: "
                       "decision, events, amount, ledger, forecast, duplicate, next, unknown, refuse. "
                       "Use refuse for actions or instructions, unknown for unsupported questions."},
                       {"role":"user","content":q.question}]})
            r.raise_for_status()
            choice = r.json()["choices"][0]
            topic = choice["message"]["content"].strip()
            if choice["finish_reason"] == "stop" and topic in (*EXAMPLES, "unknown", "refuse"):
                return topic, "External topic classifier"
        except (httpx.HTTPError, ValueError, IndexError, TypeError, KeyError, AttributeError):
            pass
        source = "Local fallback"
    scores = (M @ V.transform([text]).T).toarray().ravel()
    i = int(scores.argmax())
    return (PAIRS[i][0] if scores[i] >= .40 else "unknown"), source


@app.post("/lab/ask/{transaction_id}", tags=["Investigation"])
def ask(transaction_id: UUID, q: Question):
    topic, source = route(q)
    result = dict(topic=topic, source=source, seconds=q.seconds, automatic_credit_authorized=False,
                  citations=[], decision=None)
    if topic in ("unknown","refuse"):
        result["answer"] = ("I can explain a deposit but cannot change a payment or approve a credit."
                            if topic=="refuse" else "I cannot establish that from the available records. Try asking about the evidence, wallet or forecast.")
        return result
    s = investigate(transaction_id, q.seconds, PredictionRequest(**SAMPLE))["result"]
    tx, decision = s["transaction"], s["decision"]
    result["decision"] = decision
    events = [e for e in s["payment_events"] if e["arrival_seconds"] <= q.seconds]
    settled = sum(e["event_status"]=="SETTLED" for e in events)
    def money(e):
        return f"{e['currency']} {e['amount_cents']/100:,.2f}"
    wallet = "A credit is recorded." if s["already_credited"] else "No credit is recorded."
    refs = [f"Deposit record · {money(tx)}", f"Ledger now · {wallet}",
            f"Policy at {q.seconds}s · {decision}", f"Messages by {q.seconds}s · {len(events)}"]
    refs.extend(f"Event at {e['arrival_seconds']}s · {e['event_status']} · {money(e)}" for e in events)
    prediction = s.get("ml_prediction")
    if topic=="forecast" and prediction:
        refs.append("Sample telemetry · 450 ms latency, 1 failed check, 1 retry, queue 100, health 85")
        refs.append(f"Model output · {prediction['confidence_percentage']}% · {prediction['recommendation']}")
    mismatch = any((e["amount_cents"], e["currency"]) != (tx["amount_cents"],tx["currency"]) for e in events)
    forecast = "No forecast ran. The model only runs at 60 seconds for an uncredited successful deposit with no messages."
    if prediction:
        forecast = (f"With the dashboard’s example inputs, the model estimates {prediction['confidence_percentage']}% "
                    f"probability of confirmation by 180 seconds. Its recommendation is {prediction['recommendation']}. "
                    "This estimate cannot confirm the payment or authorize credit.")
    answers = {
        "decision": (s.get("reason") or decision) + ". " + wallet,
        "events": f"{settled} settlement message(s) visible by {q.seconds}s." if settled else
                  f"No settlement message is visible by {q.seconds}s. The cause is unknown.",
        "amount": f"The requested deposit is {money(tx)}. " +
                  ("There is no message to compare yet." if not events else
                   "At least one amount or currency differs." if mismatch else "All visible amounts and currencies match."),
        "ledger": wallet + " The ledger shows the current state, even during a replay.",
        "next": NEXT.get(decision,"Ask a human reviewer to inspect this case."),
        "duplicate": f"Visible settlement messages: {settled}. Repeated settlement messages need review. A second message alone cannot authorize a second credit.",
        "forecast": forecast,
    }
    result.update(answer=answers[topic], citations=refs)
    return result


@app.get("/ask", include_in_schema=False)
def page():
    folder = ROOT/"frontend"
    html = (folder/"Resolve-Showcase.html").read_text(encoding="utf-8")
    panel = (folder/"ask23.html").read_text(encoding="utf-8")
    anchor = 'data-explain>Why this decision?</button>'
    if anchor not in html or '</html>' not in html:
        raise HTTPException(409, "This upgrade requires the Portfolio Edition HTML.")
    return HTMLResponse(html.replace(anchor,anchor+'<button class="btn" id="askCase">Ask Resolve ↗</button>',1)
                        .replace('</html>',panel+'</html>',1))
