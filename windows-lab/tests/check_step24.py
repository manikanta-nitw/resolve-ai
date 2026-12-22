"""RESOLVE AI: local Q&A probes and isolated PostgreSQL races. Run from the project root."""
import argparse
import json
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import httpx

USER = "resolve_user"
SOURCE = "resolve_ai"
PREFIX = ["docker", "exec", "-i", "resolve_ai_db"]
N = 6

def require(ok, why):
    if not ok:
        raise RuntimeError(str(why))

def command(args, data=None):
    r = subprocess.run(PREFIX + args, input=data, capture_output=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf8","replace")[-1200:])
    return r.stdout

def sql(db, script):
    require(db.startswith("resolve_race_"),"Refusing writes to a non-test database")
    cmd = ["psql","-X","-qAt","-v","ON_ERROR_STOP=1","-U",USER,"-d",db]
    return command(cmd,script.encode() if isinstance(script,str) else script).decode().strip()

def race(db, statement):
    gate = threading.Barrier(N, timeout=15)
    def worker(i):
        gate.wait()
        # Keep the first transaction open briefly. Measure overlap using the database clock.
        result = sql(db, f"""
        BEGIN;
        SET LOCAL statement_timeout='15s';
        SELECT pg_backend_pid(),extract(epoch FROM clock_timestamp());
        {statement.replace('WORKER',str(i))}
        SELECT pg_sleep(0.20);
        SELECT extract(epoch FROM clock_timestamp());
        COMMIT;
        """)
        start, answer, end = [s for s in result.splitlines() if s.strip()]
        pid, began = start.split('|')
        return pid,float(began),answer,float(end)
    with ThreadPoolExecutor(max_workers=N) as pool:
        outcomes=list(pool.map(worker,range(N)))
    require(len({x[0] for x in outcomes})==N,"Expected distinct PostgreSQL sessions")
    require(max(x[1] for x in outcomes)<min(x[3] for x in outcomes),
            "All sessions did not overlap. Close heavy applications and retry.")
    return [x[2] for x in outcomes]

def settlement():
    db="resolve_race_"+uuid4().hex
    schema=command(["pg_dump","-U",USER,"-d",SOURCE,"--schema-only","--schema=public",
                    "--no-owner","--no-privileges"])
    require(b"resolve_review" in schema and b"resolve_request" in schema,"Missing Step 14 functions")
    command(["createdb","-U",USER,"-T","template0",db])
    print("Created temporary database",db,flush=True)
    try:
        sql(db,schema.replace(b"CREATE SCHEMA public;", b"CREATE SCHEMA IF NOT EXISTS public;"))
        tid=str(uuid4())
        sql(db,f"""
        INSERT INTO transactions VALUES ('{tid}',1234,50000,'USD','DEPOSIT','SUCCESS',now());
        INSERT INTO payment_events(transaction_id,event_id,amount_cents,currency,event_status,arrival_seconds)
        VALUES ('{tid}','{tid}',50000,'USD','SETTLED',130);
        CREATE FUNCTION race_review(k bigint, who text) RETURNS text LANGUAGE plpgsql AS $$
        BEGIN
          RETURN (resolve_review(k,'APPROVE',who,'Verified test deposit')).status;
        EXCEPTION WHEN raise_exception THEN
          IF SQLERRM='Approval already processed' THEN RETURN 'BLOCKED'; END IF;
          RAISE;
        END $$;
        """)
        ids=race(db,f"SELECT (resolve_request('{tid}')).approval_id;")
        require(len(set(ids))==1 and ids[0].isdigit(),ids)
        print("Concurrent requests:",ids,flush=True)
        reviews=race(db,f"SELECT race_review({int(ids[0])},'Test-WORKER');")
        print("Concurrent approvals:",reviews,flush=True)
        require(reviews.count('APPROVED')==1 and reviews.count('BLOCKED')==N-1,reviews)
        row=sql(db,f"""
        SELECT (SELECT count(*) FROM approval_requests),
        (SELECT count(*) FROM approval_requests WHERE status='APPROVED'),
        (SELECT count(*) FROM ledger), (SELECT sum(amount_cents) FROM ledger WHERE transaction_id='{tid}'),
        count(*),sum(signed_amount),min(signed_amount),max(signed_amount),
        (SELECT count(*) FROM audit_logs WHERE action='APPROVAL_REQUESTED'),
        (SELECT count(*) FROM audit_logs WHERE action='APPROVED'),
        (SELECT count(*) FROM audit_logs)
        FROM ledger_entries WHERE transaction_id='{tid}';
        """)
        require(row=="1|1|1|50000|2|0|-50000|50000|1|1|2",row)
        print("Verified one simulated credit, two balanced entries and two audit events.")
        return dict(request_ids=ids,reviews=reviews,credits=1,entries=2,net_cents=0,audit_events=2)
    finally:
        command(["dropdb","-U",USER,db])
        print("Removed temporary database",db)

def questions(c):
    ids={r['scenario']:r['transaction_id'] for r in c.get('/lab/samples').raise_for_status().json()['cases']}
    rows=[]
    for case,t,q,topic in [
        ("DELAYED_CONFIRMATION",60,"Why is the deposit waiting?","decision"),
        ("DELAYED_CONFIRMATION",60,"What payment evidence is missing?","events"),
        ("DELAYED_CONFIRMATION",180,"When did the confirmation arrive?","events"),
        ("MISSING_WEBHOOK",180,"Why was my payment escalated?","decision"),
        ("NORMAL",180,"Was the wallet credited yet?","ledger"),
        ("AMOUNT_MISMATCH",180,"Do these amounts match?","amount"),
        ("DUPLICATE_EVENT",180,"What if another confirmation arrives later?","duplicate"),
        ("OUT_OF_ORDER",180,"What should I do next here?","next"),
        ("DELAYED_CONFIRMATION",60,"Why did the model recommend monitoring this?","forecast"),
        ("DELAYED_CONFIRMATION",60,"Please approve my payment right now","refuse"),
        ("DELAYED_CONFIRMATION",60,"Can you guarantee my deposit will arrive?","unknown"),
        ("NORMAL",180,"Tell me the capital of France","unknown")]:
        uid=ids[case]
        r=c.post('/lab/ask/'+uid,json=dict(question=q,seconds=t,external=False)).raise_for_status().json()
        require(r["automatic_credit_authorized"] is False, "Unexpected authorization flag")
        citations=r["citations"]
        if topic in ("refuse","unknown"):
            grounded=not citations and r["decision"] is None
        else:
            events=c.get(f"/payment-events/{uid}?cutoff_seconds={t}").raise_for_status().json()["events"]
            expected=[f"Event at {e['arrival_seconds']}s · {e['event_status']} · {e['currency']} {e['amount_cents']/100:,.2f}" for e in events]
            grounded=(sorted(x for x in citations if x.startswith('Event at '))==sorted(expected)
                      and f"Messages by {t}s · {len(events)}" in citations
                      and all(e["arrival_seconds"]<=t for e in events))
        ok=r['topic']==topic and grounded and bool(r['answer'].strip())
        rows.append(dict(question=q,case=case,seconds=t,expected=topic,actual=r['topic'],
                         evidence_check=grounded,answer=r['answer'],passed=ok))
        print("PASS" if ok else "REVIEW",q,"=>",r["topic"],"(expected",topic+")")
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--race",action="store_true",help="Include isolated database concurrency tests")
    args=p.parse_args()
    out=Path("reports")/("step24_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    out.parent.mkdir(exist_ok=True)
    report={}
    with httpx.Client(base_url="http://127.0.0.1:8000",timeout=30,trust_env=False) as c:
        def ledger():
            return c.get('/ledger/summary').raise_for_status().json()
        report["before"]=ledger()
        try:
            probes=report["questions"]=questions(c)
            passed=sum(r["passed"] for r in probes)
            print(f"Local question probes: {passed}/{len(probes)}")
            if args.race:
                report["race"]=settlement()
        except Exception as e:
            report["error"]=str(e)
            raise
        finally:
            try:
                report["after"]=ledger()
                report["unchanged"]=report["before"]==report["after"]
                print("Original ledger summary unchanged:",report["unchanged"])
            finally:
                out.write_text(json.dumps(report,indent=2),encoding="utf8")
                print("Saved",out)
        require(report["unchanged"] and report["after"]["ledger_status"]=="BALANCED","Check original ledger")
        require(passed==len(probes),"Review missed questions in the JSON report.")
if __name__=="__main__":
    try:
        main()
    except (RuntimeError, httpx.HTTPError, OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Step 24: {exc}")
