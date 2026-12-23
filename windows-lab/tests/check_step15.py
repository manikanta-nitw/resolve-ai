"""Local console smoke test. Does not request or approve credits."""
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=30) as client:
    def get(path):
        return client.get(path).raise_for_status().json()

    assert 'console.js' in client.get('/console').raise_for_status().text
    assert 'caseView' in client.get('/console.js').raise_for_status().text
    assert get('/health')['status']=='Healthy'
    info = get('/lab/samples')
    print("External model enabled:", info['model_enabled'])
    print("Sample scenarios:", len(info["cases"]))
    case = next(c for c in info["cases"] if c["scenario"]=="DELAYED_CONFIRMATION")
    data = dict(latency_ms=450,failed_checks=1,retry_count=1,queue_size=100,provider_health=85)
    for t, expected in [(60,"WAIT"), (180,"PENDING_HUMAN_APPROVAL")]:
        result = client.post(f"/investigate/{case['transaction_id']}?cutoff_seconds={t}",
                             json=data).raise_for_status().json()["result"]
        print(t, result["decision"])
        assert result["decision"]==expected, "Check that an uncredited delayed deposit exists"
    for path in ['/dashboard','/ledger/summary','/audit-logs','/approvals','/model/metrics',
                 '/reconciliation?cutoff_seconds=180']:
        get(path)
    print("Step 15 console checks passed")
