import httpx

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=30) as client:
    def get(path):
        return client.get(path).raise_for_status().json()
    assert '/brief.js' in client.get('/brief').raise_for_status().text
    assert 'Explain locally' in client.get('/brief.js').raise_for_status().text
    before = get('/ledger/summary')
    count = 0
    expected = {
        'NORMAL': ('PENDING_HUMAN_APPROVAL',)*2,
        'OUT_OF_ORDER': ('PENDING_HUMAN_APPROVAL',)*2,
        'DELAYED_CONFIRMATION': ('WAIT','PENDING_HUMAN_APPROVAL'),
        'MISSING_WEBHOOK': ('WAIT','ESCALATE'),
        'DUPLICATE_EVENT': ('DUPLICATE_DETECTED',)*2,
        'AMOUNT_MISMATCH': ('MANUAL_REVIEW',)*2
    }
    cases = get('/lab/samples')['cases']
    assert {c['scenario'] for c in cases} == set(expected)
    for c in cases:
        for t, decision in zip((60,180),expected[c['scenario']]):
            b=client.post('/lab/brief/'+c['transaction_id'],params={'cutoff_seconds':t}).raise_for_status().json()
            assert b['decision']==decision, (c['scenario'],t,b)
            assert b['automatic_credit_authorized'] is False and b['source']=='Local rules'
            assert b['summary'] and b['evidence'] and b['next_step']
            print(c['scenario'],t,decision)
            count += 1
    assert count==12
    assert get('/ledger/summary')==before, 'Ledger summary changed'
    print('12 local checks passed. Ledger summary unchanged.')
