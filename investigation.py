"""Read-only case investigation. No database handle or payment tools."""
import json
import os
from functools import lru_cache
from typing import TypedDict

import httpx
from langgraph.graph import StateGraph, START, END
from triage import benchmark, probability, features, Observation

# Synthetic fixtures. Scheduled deliveries are filtered before investigation.
CASES = {
    "Delayed confirmation": [(130, "settled", 0)],
    "Duplicate event": [(8, "settled", 0), (14, "settled", 0)],
    "Amount mismatch": [(12, "settled", -1)],
    "Missing notification": [],
    "Stale status": [(9, "settled", 0), (24, "pending", 0)],
    "Late conflict": [(25, "settled", 0), (135, "settled", 1)],
    "Provider pending": [(25, "settled", 0)],
}
POLICY = {
    "P1": ("Review", "Amounts or currencies disagree. Freeze further action and review the evidence."),
    "P2": ("Posted", "A journal entry already exists. Do not post again."),
    "P3": ("Review", "The provider has not confirmed settlement. Request independent verification."),
    "P4": ("Wait", "No settlement message yet. Check again at 180 seconds."),
    "P5": ("Review", "The confirmation window closed. Escalate to provider support."),
    "P6": ("Approval", "Settlement and receipt match. A human must approve the simulated credit."),
}


def fixture(name, key, cents=50000):
    return dict(id=key, name=name, cents=cents, provider="pending" if name == "Provider pending" else "settled",
                events=[dict(second=t, state=s, cents=cents+d, currency="USD") for t,s,d in CASES[name]],
                posted=False, second=60, version=0, audit=[], probe=[1,4] if key % 2 == 0 else [7,1])


def visible(case):
    return {**case, "events": [e for e in case["events"] if e["second"] <= case["second"]]}


def policy(c):
    if any(e["cents"] != c["cents"] or e["currency"] != "USD" for e in c["events"]):
        return "P1"
    if c["posted"]:
        return "P2"
    if c["provider"] != "settled":
        return "P3"
    if any(e["state"] == "settled" for e in c["events"]):
        return "P6"
    return "P4" if c["second"] < 180 else "P5"


@lru_cache
def weights():
    return benchmark()[0]


class Investigation(TypedDict, total=False):
    case: dict
    score: float | None
    rule: str
    trace: list[str]
    mode: str
    proposal: str


def inspect(state):
    c = state["case"]
    return {"score": None, "trace": [f"Provider {c['provider']}", f"{len(c['events'])} visible messages",
                                   "Credit found" if c["posted"] else "No credit found"]}


def forecast(state):
    # Fixture probes are for demonstration only. The ML horizon is fixed.
    x = features([Observation(55, *state["case"]["probe"])])
    return {"score": round(probability(weights(), x)*100, 1),
            "trace": state["trace"] + ["Estimated arrival by 180s"]}


def retrieve(state):
    rule = policy(state["case"])
    return {"rule": rule, "trace": state["trace"] + [f"Retrieved {rule}"]}


def consult(c, key):
    # No case identifiers, credentials, complaint text or fixture names in model input.
    facts = {k: c[k] for k in ("provider", "events", "second", "posted", "cents")}
    response = httpx.post("https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"}, timeout=8,
        json={"model": os.getenv("RESOLVE_MODEL", "gpt-4o-mini"),
              "messages": [{"role": "system", "content":
                  "Select the first applicable policy in order. Return only its ID, e.g. P4. "
                  "P4 applies before 180 seconds, P5 from 180. " + json.dumps(POLICY)},
                  {"role": "user", "content": json.dumps(facts)}]})
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def advise(state):
    key = os.getenv("RESOLVE_API_KEY")
    rule, mode = state["rule"], "Rules"
    suggestion = rule
    if key:
        try:
            suggestion = consult(state["case"], key)
            mode = "Model agreed" if suggestion == rule else "Model disagreed"
        except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError, AttributeError):
            mode, suggestion = "Model unavailable", "Unavailable"
    return {"mode": mode, "proposal": suggestion if suggestion in POLICY else "Unavailable",
            "trace": state["trace"] + [mode]}


graph = StateGraph(Investigation)
for step in (inspect, forecast, retrieve, advise):
    graph.add_node(step.__name__, step)
graph.add_edge(START, "inspect")
graph.add_conditional_edges("inspect", lambda s: "forecast" if
    s["case"]["second"] == 60 and not s["case"]["events"] and
    s["case"]["provider"] == "settled" and not s["case"]["posted"] else "retrieve")
graph.add_edge("forecast", "retrieve")
graph.add_edge("retrieve", "advise")
graph.add_edge("advise", END)
agent = graph.compile()


def investigate(case):
    clean = visible(case)
    # Keep scenario labels and history out of the decision graph.
    state = agent.invoke({"case": {k: clean[k] for k in
        ("provider", "events", "second", "posted", "cents", "probe")}})
    action, reason = POLICY[state["rule"]]
    if state["proposal"] != state["rule"] and action == "Approval":
        action, reason = "Review", "Model agreement unavailable. Escalate for review."
    state.pop("case")
    return dict(**state, action=action, reason=reason)
