"""Local, single-operator sandbox. All amounts are fictional."""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from investigation import CASES, fixture, investigate, policy
from resolve import connect, setup, replay


def add(db, name, cents):
    key = db.execute("INSERT INTO cases(name) VALUES (%s) RETURNING id", (name,)).fetchone()[0]
    c = fixture(name, key, cents)
    db.execute("INSERT INTO deposits VALUES(%s,%s,%s,'USD',%s)", (key,key,cents,c["provider"]))
    for i,e in enumerate(c["events"]):
        db.execute("""INSERT INTO deliveries(deposit_id,event_id,state,cents,currency,arrived_s)
                      VALUES(%s,%s,%s,%s,'USD',%s)""",
                   (key,f"{key}-{i}",e["state"],e["cents"],e["second"]))
    return key


def initialise(db):
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(421398)")
        if db.execute("SELECT to_regclass('cases')").fetchone()[0]:
            return
        setup(db)
        db.execute("""CREATE TABLE cases(
            id bigint GENERATED ALWAYS AS IDENTITY (START WITH 10482) PRIMARY KEY,
            name text NOT NULL, elapsed int DEFAULT 60, version int DEFAULT 0,
            report jsonb, snapshot jsonb);
            CREATE TABLE history(seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                case_id bigint REFERENCES cases, label text, moment int,
                created timestamptz DEFAULT clock_timestamp())""")
        for i,name in enumerate(CASES):
            add(db, name, [50000,8250,27500,14900,9600,36000,68000][i])


def read(db, key):
    row = db.execute("""SELECT name,elapsed,version,report,cents,provider_state,
         EXISTS (SELECT 1 FROM journal WHERE deposit_id=id)
         FROM cases JOIN deposits USING(id) WHERE id=%s""", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Case not found")
    name, second, version, report, cents, provider, posted = row
    events = [dict(second=t,state=s,cents=a,currency=u) for t,s,a,u in db.execute(
        """SELECT arrived_s,state,cents,currency FROM deliveries WHERE deposit_id=%s
           AND arrived_s<=%s ORDER BY arrived_s,attempt""", (key,second))]
    audit = [f"{t}s · {label}" for t,label in db.execute(
        "SELECT moment,label FROM history WHERE case_id=%s ORDER BY seq",(key,))]
    return dict(id=key,name=name,second=second,version=version,report=report,cents=cents,
                provider=provider,posted=posted,events=events,audit=audit,
                probe=[1,4] if key % 2 == 0 else [7,1])


def evidence(c):
    return {k:c[k] for k in ("second","provider","cents","events","posted")}


def apply(db, key, version, op):
    with db.transaction():
        row = db.execute("SELECT snapshot FROM cases WHERE id=%s FOR UPDATE", (key,)).fetchone()
        c = read(db,key)
        if version != c["version"]:
            raise HTTPException(409,"Case changed. Refresh before deciding.")
        seconds, report, snapshot = c["second"], None, None
        if op == "advance":
            if seconds >= 180:
                raise HTTPException(409,"End of simulation")
            seconds = 130 if seconds == 60 else 180
            label = "Clock advanced"
        elif op == "investigate":
            report = investigate(c)
            snapshot = evidence(c)
            label = report["rule"] + " · " + report["action"]
        elif op == "decline":
            if (c["report"] or {}).get("action") != "Approval":
                raise HTTPException(409,"No pending approval")
            report = {**c["report"], "action":"Review", "reason":"Operator declined this proposal."}
            label = "Operator declined"
        else:
            if op != "approve" or (c["report"] or {}).get("action") != "Approval" or (
                    row[0] != evidence(c) or policy(c) != "P6"):
                raise HTTPException(409,"Approval blocked. Reinvestigate the case.")
            if replay(db,seconds,key) != [(key,)]:
                raise HTTPException(409,"No new credit allowed")
            legs, net = db.execute("""SELECT count(*),sum(signed_cents) FROM entries
                                       WHERE deposit_id=%s""",(key,)).fetchone()
            if legs != 2 or net != 0:
                raise HTTPException(409,"Ledger verification failed")
            label = "Approved · 2 entries verified"
        db.execute("""UPDATE cases SET elapsed=%s,version=version+1,report=%s,snapshot=%s
                      WHERE id=%s""",(seconds,Jsonb(report),Jsonb(snapshot),key))
        db.execute("INSERT INTO history(case_id,label,moment) VALUES(%s,%s,%s)",(key,label,seconds))
        return read(db,key)


@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        initialise(db)
    yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def local_ui(request: Request, call_next):
    if request.method == "POST" and request.headers.get("x-resolve") != "sandbox":
        return JSONResponse({"detail":"Sandbox header required"},status_code=403)
    return await call_next(request)


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/app.js")
def script():
    return FileResponse("app.js",media_type="text/javascript")


@app.get("/api/cases")
def cases():
    with connect() as db, db.transaction():
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return [read(db,k) for k, in db.execute("SELECT id FROM cases ORDER BY id DESC LIMIT 100")][::-1]


class New(BaseModel):
    name: str
    cents: int = Field(ge=2, le=10000000, strict=True)


@app.post("/api/cases")
def create(data: New):
    if data.name not in CASES:
        raise HTTPException(422, "Unknown scenario")
    with connect() as db, db.transaction():
        return read(db,add(db,data.name,data.cents))


class Change(BaseModel):
    version: int
    op: Literal["advance","investigate","approve","decline"]


@app.post("/api/cases/{key}")
def change(key: int, data: Change):
    with connect() as db:
        return apply(db,key,data.version,data.op)
