# One deposit, six reviewers

**What happens if six people click Approve at once?** In the [concurrency test](tests/check_step24.py), six independent PostgreSQL sessions race to approve the same fictional $500 deposit. The test checks for one approved request, five blocked attempts, two offsetting ledger entries and two audit events.

[Watch the evidence change in Streamlit](https://resolve-ai-manikanta.streamlit.app/) · [Read the Windows results](../docs/windows-lab.md) · [Inspect the SQL](database/approval_schema.sql)

The public demo keeps credits in each visitor’s session. This local edition uses PostgreSQL and Redis, six synthetic scenarios, a five-feature forecast and a read-only question panel. Run it on localhost with fictional data only.

## Follow a deposit through the code

| Question | Start here |
| --- | --- |
| What can arrive late or twice? | [Event simulator](simulator/failure_simulator.py) |
| What was known after 60 seconds? | [Investigation graph](agents/workflow.py) and [tools](agents/tools.py) |
| How reliable is the forecast? | [Model comparison](ml/step22_compare.py) |
| Can the assistant post a credit? | [Read-only question handler](backend/ask23.py) |
| What if the amount changes after review starts? | [Stale evidence test](tests/approval_rollback.sql) |

## First run on Windows

Use Python 3.12, Docker Desktop with Linux containers and PowerShell. Start in the repository root. If a previous copy already owns containers named `resolve_ai_db` and `resolve_ai_redis`, use that configured checkout or a separate Docker environment. Keep its volumes intact.

### Terminal 1 · Prepare a fresh copy

```powershell
Set-Location windows-lab
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
if (!(Test-Path .env)) { Copy-Item .env.example .env }
code .env
```

Set `DB_PASSWORD` locally before starting the containers. Keep the API key and model blank for local questions. For optional remote matching, supply both a key and an available model name. Keep the environment file private. The default host ports are 5433 for PostgreSQL and 6380 for Redis.

### Terminal 1 · Generate fixtures and train

Run these commands only on a fresh lab. Stop on any error. The CSV files, model and reports are generated locally.

```powershell
docker compose up -d --wait
python database/connection.py
New-Item -ItemType Directory -Force -Path data, models, reports | Out-Null
python simulator/transaction_generator.py
python simulator/failure_simulator.py
python database/init_db.py
python database/import_data.py
foreach ($file in @("database/ledger_schema.sql", "database/approval_schema.sql", "tests/approval_rollback.sql")) {
    Get-Content -Raw $file | docker exec -i resolve_ai_db psql -X -v ON_ERROR_STOP=1 -U resolve_user -d resolve_ai
    if ($LASTEXITCODE) { throw "Failed to apply $file" }
}
python ml/generate_ml_dataset.py
python ml/train_model.py
python -m uvicorn backend.ask23:app --host 127.0.0.1 --port 8000
```

Leave this terminal running. Open [Ask Resolve](http://127.0.0.1:8000/ask). Compare a delayed confirmation and a missing webhook at 60 seconds, then again at 180 seconds. Both initially wait. Only the delayed case becomes eligible for human approval.

### Terminal 2 · Verify from the repository root

```powershell
Set-Location windows-lab
.\.venv\Scripts\Activate.ps1
Invoke-RestMethod http://127.0.0.1:8000/health
python tests/check_step23.py
python tests/benchmark_step19.py
python tests/check_step24.py --race
Invoke-RestMethod http://127.0.0.1:8000/ledger/summary
```

Pause manual reviews during the checks. The race creates a temporary database from the local schema and removes it afterward. The checks compare the original ledger summary before and after. The two ledger entries are derived from one credit through a SQL view. These tests measure behavior on synthetic cases in this lab.

For later sessions, start Docker Compose and Uvicorn from this directory with the virtual environment activated. Retain the existing database and generated model.
