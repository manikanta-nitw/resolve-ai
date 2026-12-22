# Resolve AI · Architecture and experiment notebook

[Back to the project overview](README.md)

**What happens when a second receipt disagrees by one cent?** Run the same case twice. Approve before the conflicting receipt arrives, then try again after it arrives. The two histories demand different responses.

[Demo and interview guide](GUIDE.md) · [PostgreSQL](schema.sql) · [LangGraph](investigation.py) · [FastAPI](service.py) · [TypeScript](app.ts) · [Build evidence](https://github.com/manikanta-nitw/resolve-ai/actions)

## Start the local console

From a fresh clone, start Docker Desktop and run the following in the project directory.

```sh
docker compose up --build console
```

Open [the console](http://127.0.0.1:8000) once startup finishes. Select **Delayed confirmation → Investigate → Advance to 130s → Investigate → Review credit → Approve credit**. Start a fresh scenario with **Simulate case**. Inspect the local API at [Swagger UI](http://127.0.0.1:8000/docs). Stop with Ctrl+C. Use `docker compose down` when finished. Removing the database volume with `docker compose down -v` discards lab history.

For an offline walkthrough, download the **resolve-demo** artifact from a successful push in [Actions](https://github.com/manikanta-nitw/resolve-ai/actions), extract it and open Resolve-AI.html in a browser. This export uses precomputed graph decisions. Reloading clears edits. Only the running server uses PostgreSQL to verify approvals.

## Decision flow

```mermaid
flowchart TD
  A[Simulated provider and notifications] --> B[Read evidence at case time]
  B --> C{Waiting at 60 seconds?}
  C -->|Yes| D[Logistic forecast]
  D --> E[Policy lookup]
  C -->|No| E
  E --> F[Optional LLM cross-check]
  F --> G{Eligible?}
  G -->|No| H[Wait, review or report existing credit]
  G -->|Yes| I[Operator approval]
  I --> J[Lock, check version and compare evidence]
  J --> K[Post and verify in one transaction]
```

The graph runs without credentials by default. Its decision path is deterministic. To opt in to an external policy cross-check, set RESOLVE_API_KEY in the local shell before starting Compose. RESOLVE_MODEL defaults to gpt-4o-mini. Only the synthetic amount, current provider status, visible message fields, elapsed seconds, credit status and rule text are sent. External API charges may apply. Never commit a key. The optional integration is tested with mocks. It cannot invoke SQL or grant an approval. No real payment connection exists.

## Reproduce the checks

```sh
docker compose run --build --rm lab python -m unittest -v
docker compose run --rm lab python evaluate.py
docker compose run --rm lab python baseline.py
docker compose run --rm lab python triage.py
```

[Policy matrix](evaluate.py) checks 7 scenarios × 3 amounts × 3 decision times. The UI shows the latest 100 cases and a fixed benchmark. Each case has an isolated synthetic wallet. The server persists the current proposal and activity in PostgreSQL. Simulated timestamps move only when the operator advances the clock.

For frontend edits, regenerate app.js with `npx --yes --package typescript@7.1.2 tsc app.ts --target es2022 --module es2022 --strict --ignoreConfig`. To export offline, install requirements.txt in Python 3.12 and run `python export_demo.py` without model credentials. [Chrome checks](smoke_browser.py) exercise the offline file and a fresh local service.

## Experiment notebook · Day 1

**One deposit. Two confirmations. One credit.**

An experiment in reconciling delayed and repeated payment events. Start with the [single deposit](trace.py), then replay 10,000 synthetic deposits on PostgreSQL 16. Everything runs on fictional records. The baseline makes no network calls to payment or model providers.

[Walkthrough](DAY1.md) · [Posting rules](resolve.py) · [Schema](schema.sql) · [Tests](test_resolve.py) · [CI runs](https://github.com/manikanta-nitw/resolve-ai/actions)

## Day 2 · Will a confirmation arrive by 180 seconds?

Run `python triage.py` with Python 3.12. Compare a constant prediction, a trained logistic model and a shuffled control. This separate simulation tests the value of provider health readings. It has no ledger access.

[Step-by-step experiment](DAY2.md) · [Training code](triage.py) · [Day 1 waiting cohort](baseline.py) · [Leakage tests](test_triage.py)

## Follow $500 through the system

| Simulated time | Information available | New credits | Wallet |
|---|---|---:|---:|
| 60 s | Provider settled, notification missing | 0 | $0 |
| 130 s | First matching confirmation | 1 | $500 |
| 135 s | Second confirmation, different event ID | 0 | $500 |
| 135 s | Worker retries the same job | 0 | $500 |

The database enforces one journal row per deposit. A second notification may have a new event ID, so treating the event ID alone as unique would miss this case.

## Run it

From the repository root with Docker Compose v2 and a running Docker engine, run these in order. The first command builds the lab and starts a private PostgreSQL service. No API keys or host database ports are needed.

```sh
docker compose run --build --rm lab python trace.py
docker compose run --rm lab
docker compose run --rm lab python -m unittest -v
docker compose down -v
```

The final command removes the disposable Compose database. Each demo uses a fresh temporary schema. To change the experiment, run `docker compose run --rm lab python resolve.py --count 2000 --seed 9` before cleanup.

Alternatively use Python 3.12, install with `python -m pip install -r requirements.txt`, and set DATABASE_URL to a **disposable** PostgreSQL 16 database. Tests require permission to create schemas. Run `python trace.py`, `python resolve.py` and `python -m unittest -v`.

## Baseline run · seed 42

[Recorded run](https://github.com/manikanta-nitw/resolve-ai/actions/runs/51016406947) · 10,000 synthetic deposits · 8 integration tests

| Scenario | Deposits | Posted by 60 s | Posted by 180 s |
|---|---:|---:|---:|
| Normal | 7,044 | 7,044 | 7,044 |
| Duplicate | 688 | 688 | 688 |
| Out of order | 482 | 482 | 482 |
| Delayed | 575 | 0 | 575 |
| Missing | 602 | 0 | 0 |
| Amount mismatch | 609 | 0 | 0 |
| **Total** | **10,000** | **8,214** | **8,789** |

Replaying the 60-second snapshot added **zero** credits. At 180 seconds 1,211 deposits remained open. Every journal row produced two balanced legs. These counts describe a controlled simulation. They say nothing about model accuracy or real payment traffic.

## Architecture

```mermaid
flowchart TD
  A[Seeded generator] --> B[Provider records]
  A --> C[Timed notifications]
  B --> D[Check settlement and matching evidence]
  C --> D
  D -->|Insufficient or conflicting| E[Leave open]
  D -->|Eligible| F[Unique deposit journal]
  F --> G[Clearing and wallet entries]
  A --> H[Scenario labels]
  H --> I[Evaluation report]
  F --> I
```

## Boundaries

Day 1 implements the deterministic baseline. Day 2 adds an offline predictive experiment. The local console adds investigation and approval on top of these experiments. The simulator assumes trusted provider snapshots, one complete USD settlement per deposit and no refunds, reversals or partial payments. A later conflict does not undo a posted deposit. A separate review process would be required. The demo credential is local only.
