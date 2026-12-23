"""Read-only smoke check. Run from the project root while Uvicorn is running."""
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=15) as client:
    def get(path):
        return client.get(path).raise_for_status().json()

    paths = get("/openapi.json")["paths"]
    for path in ["/approvals", "/approvals/request/{transaction_id}", "/approvals/{approval_id}/review"]:
        assert path in paths, path
    print("API paths:", len(paths))
    health = get("/health")
    assert health["postgresql"] and health["redis"], health
    print("Health:", health["status"])
    print("Pending approvals:", get("/dashboard")["pending_approvals"])
    print("Approvals returned:", get("/approvals")["total_returned"])
    ledger = get("/ledger/summary")
    assert ledger["ledger_status"] == "BALANCED", ledger
    print("Ledger:", ledger)
    print("Step 14 read-only checks passed")
