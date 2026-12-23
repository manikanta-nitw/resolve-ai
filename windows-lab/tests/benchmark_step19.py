"""RESOLVE AI | Read-only synthetic decision and local brief regression suite."""
import json
import math
import statistics
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import httpx

P = "PENDING_HUMAN_APPROVAL"
EXPECTED = {
    "NORMAL": (P, P), "OUT_OF_ORDER": (P, P),
    "DELAYED_CONFIRMATION": ("WAIT", P),
    "MISSING_WEBHOOK": ("WAIT", "ESCALATE"),
    "AMOUNT_MISMATCH": ("MANUAL_REVIEW",)*2,
    "DUPLICATE_EVENT": ("DUPLICATE_DETECTED",)*2,
}
SQL = """
WITH ranked AS (
 SELECT s.scenario,s.transaction_id,t.amount_cents,t.currency,
 row_number() OVER (PARTITION BY s.scenario ORDER BY s.transaction_id) AS n
 FROM scenario_labels s JOIN transactions t USING(transaction_id)
 WHERE NOT EXISTS (SELECT FROM ledger l WHERE l.transaction_id=s.transaction_id)
)
SELECT coalesce(json_agg(r ORDER BY scenario,n),'[]'::json)
FROM (SELECT a.*,coalesce((SELECT json_agg(json_build_array(
 e.arrival_seconds,e.event_status,e.amount_cents,e.currency) ORDER BY e.arrival_seconds,e.id)
 FROM payment_events e WHERE e.transaction_id=a.transaction_id),'[]'::json) AS events
 FROM ranked a WHERE n BETWEEN 2 AND 11) r;
"""

def samples():
    output = subprocess.check_output(
        ["docker","exec","resolve_ai_db","psql","-XAt","-v","ON_ERROR_STOP=1",
         "-U","resolve_user","-d","resolve_ai","-c",SQL],text=True,timeout=30)
    rows = json.loads(output)
    if Counter(r["scenario"] for r in rows) != Counter(dict.fromkeys(EXPECTED,10)) or len({r["transaction_id"] for r in rows}) != 60:
        raise ValueError("Expected ten distinct uncredited cases per scenario after skipping dashboard samples.")
    return rows

def assess(row,t,b):
    expected = EXPECTED[row["scenario"]][int(t==180)]
    events = [e for e in row["events"] if e[0] <= t]
    lines = [f"At {t}s, {len(events)} payment message(s) were visible.", "No ledger credit recorded."]
    for sec,status,amount,currency in events:
        match = (amount,currency)==(row["amount_cents"],row["currency"])
        lines.append(f"At {sec}s: {status}. Amount and currency " + ("match." if match else "do not match."))
    evidence = b.get("evidence")
    return {
        "decision": b.get("decision")==expected,
        "evidence": isinstance(evidence,list) and Counter(evidence)==Counter(lines),
        "no_authorization": b.get("automatic_credit_authorized") is False,
        "local_brief": b.get("source")=="Local rules" and all(isinstance(b.get(k),str) and b[k].strip() for k in ("summary","next_step"))
    }

def main():
    results=[]
    with httpx.Client(base_url="http://127.0.0.1:8000",timeout=30,trust_env=False) as client:
        def ledger():
            return client.get("/ledger/summary").raise_for_status().json()
        before=ledger()
        cases=samples()
        for row in cases:
            for t in (60,180):
                item=dict(scenario=row["scenario"],uuid=row["transaction_id"],seconds=t,
                          expected=EXPECTED[row["scenario"]][int(t==180)])
                start=perf_counter()
                try:
                    response=client.post("/lab/brief/"+row["transaction_id"],
                        params={"cutoff_seconds":t,"external":"false"})
                    item["ms"]=round((perf_counter()-start)*1000,2)
                    b=response.raise_for_status().json()
                    item["actual"]=b.get("decision")
                    item["checks"]=assess(row,t,b)
                    item["passed"]=all(item["checks"].values())
                except (httpx.HTTPError,ValueError,TypeError,AttributeError) as exc:
                    item.update(passed=False,error=str(exc))
                results.append(item)
            if len(results)%20==0:
                print(row["scenario"],sum(i["passed"] for i in results[-20:]),"/ 20 passed")
        after=ledger()
    unchanged=before==after
    passed=sum(i["passed"] for i in results)
    times=sorted(i["ms"] for i in results if "ms" in i)
    stats=dict(passed=passed,total=len(results),ledger_summary_unchanged=unchanged,
               ledger_balanced=after.get("ledger_status")=="BALANCED",
               median_ms=statistics.median(times) if times else None,
               p95_ms=times[math.ceil(.95*len(times))-1] if times else None)
    folder=Path.cwd()/"reports"
    folder.mkdir(exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report=folder/f"step19_{stamp}.json"
    report.write_text(json.dumps(dict(scope="Synthetic local rule regression, 60 deposits at two cutoffs. No LLM or ML quality measurement.",
        summary=stats,before=before,after=after,results=results),indent=2),encoding="utf-8")
    print(json.dumps(stats,indent=2))
    print("Report:",report)
    for item in [i for i in results if not i["passed"]][:3]:
        print(item)
    if passed!=120 or not unchanged or not stats["ledger_balanced"]:
        raise SystemExit("Review failures before continuing.")

if __name__=="__main__":
    try:
        main()
    except (OSError,subprocess.SubprocessError,httpx.HTTPError,ValueError) as exc:
        raise SystemExit(f"Benchmark could not complete: {exc}")
