"""Local-only presentation layer for the Step 18 API."""
import json
from pathlib import Path
from fastapi.responses import FileResponse
from backend.brief import app

ROOT = Path(__file__).resolve().parents[1]

@app.get("/showcase", include_in_schema=False)
def showcase():
    return FileResponse(ROOT / "frontend" / "Resolve-Showcase.html")

@app.get("/lab/latest-benchmark")
def benchmark():
    latest = max((ROOT / "reports").glob("step19_*.json"), default=None)
    if latest:
        try:
            data = json.loads(latest.read_text(encoding="utf-8"))
            s = data["summary"]
            return {"file": latest.name, "summary": {k:s[k] for k in
                ("passed","total","median_ms","p95_ms","ledger_balanced","ledger_summary_unchanged")}}
        except (KeyError, TypeError, ValueError, OSError):
            pass
    return {"summary": None}
