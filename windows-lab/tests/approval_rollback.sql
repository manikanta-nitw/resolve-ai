BEGIN;
DO $$
DECLARE
    a uuid := gen_random_uuid();
    b uuid := gen_random_uuid();
    c uuid := gen_random_uuid();
    d uuid := gen_random_uuid();
    x uuid;
    req approval_requests;
    res approval_requests;
BEGIN
    FOREACH x IN ARRAY ARRAY[a,b,c,d] LOOP
        INSERT INTO transactions VALUES (x,1234,50000,'USD','DEPOSIT','SUCCESS',now());
        INSERT INTO payment_events(transaction_id,event_id,amount_cents,currency,event_status,arrival_seconds)
            VALUES(x,x::text,50000,'USD','SETTLED',130);
    END LOOP;

    req := resolve_request(a);
    res := resolve_request(a);
    IF req.approval_id <> res.approval_id THEN RAISE EXCEPTION 'Duplicate request'; END IF;
    res := resolve_review(req.approval_id,'APPROVE','Tester','Checked amount');
    IF res.status <> 'APPROVED' THEN RAISE EXCEPTION 'Approval failed'; END IF;
    BEGIN
        PERFORM resolve_review(req.approval_id,'APPROVE','Tester','Repeat approval');
        RAISE EXCEPTION 'Retry was accepted';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM <> 'Approval already processed' THEN RAISE; END IF;
    END;

    req := resolve_request(b);
    res := resolve_review(req.approval_id,'REJECT','Tester','Manual rejection');
    IF res.status <> 'REJECTED' THEN RAISE EXCEPTION 'Rejection failed'; END IF;

    req := resolve_request(c);
    UPDATE payment_events SET amount_cents=49999 WHERE transaction_id=c;
    res := resolve_review(req.approval_id,'APPROVE','Tester','Changed evidence');
    IF res.status <> 'EXPIRED' THEN RAISE EXCEPTION 'Changed evidence accepted'; END IF;

    INSERT INTO payment_events(transaction_id,event_id,amount_cents,currency,event_status,arrival_seconds)
        VALUES(d,d::text,50000,'USD','SETTLED',135);
    BEGIN
        PERFORM resolve_request(d);
        RAISE EXCEPTION 'Duplicate settlement accepted';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM <> 'Already credited or ineligible payment evidence' THEN RAISE; END IF;
    END;
    IF (SELECT count(*) FROM ledger WHERE transaction_id IN (a,b,c,d)) <> 1
       OR (SELECT count(*) FROM ledger_entries WHERE transaction_id=a) <> 2
       OR (SELECT count(*) FROM audit_logs WHERE transaction_id IN (a,b,c,d)) <> 6
    THEN RAISE EXCEPTION 'Unexpected ledger or audit rows'; END IF;
    RAISE NOTICE 'PASS: request retry, approval, repeat review, rejection, stale evidence, duplicate settlement, ledger and audit';
END $$;
ROLLBACK;
