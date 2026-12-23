BEGIN;

CREATE TABLE IF NOT EXISTS approval_requests (
    approval_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id uuid NOT NULL REFERENCES transactions(transaction_id),
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    customer_id integer NOT NULL,
    currency varchar(3) NOT NULL,
    evidence jsonb NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING','APPROVED','REJECTED','EXPIRED')),
    reviewer varchar(100),
    review_comment text,
    created_at timestamptz NOT NULL DEFAULT now(),
    reviewed_at timestamptz
);

CREATE UNIQUE INDEX IF NOT EXISTS unique_pending_approval
    ON approval_requests(transaction_id) WHERE status='PENDING';
CREATE INDEX IF NOT EXISTS idx_approval_status ON approval_requests(status);

-- Single-operator simulation. Evaluate the complete 180-second observation window.
CREATE OR REPLACE FUNCTION resolve_evidence(p_id uuid)
RETURNS jsonb LANGUAGE sql STABLE AS $$
    SELECT jsonb_build_object(
        'transaction_id', t.transaction_id,
        'customer_id', t.customer_id,
        'amount_cents', t.amount_cents,
        'currency', t.currency,
        'events', jsonb_agg(jsonb_build_array(
            e.event_id,e.amount_cents,e.currency,e.event_status,e.arrival_seconds
        ) ORDER BY e.arrival_seconds,e.id)
    )
    FROM transactions t JOIN payment_events e USING(transaction_id)
    WHERE t.transaction_id=p_id AND t.transaction_type='DEPOSIT'
      AND t.status='SUCCESS' AND t.currency='USD'
      AND NOT EXISTS (SELECT 1 FROM ledger WHERE transaction_id=p_id)
    GROUP BY t.transaction_id
    HAVING count(*) FILTER (WHERE e.event_status='SETTLED')=1
       AND bool_and(e.amount_cents=t.amount_cents AND e.currency=t.currency
                    AND e.arrival_seconds BETWEEN 0 AND 180
                    AND e.event_status IN ('PENDING','SETTLED'))
$$;

CREATE OR REPLACE FUNCTION resolve_request(p_id uuid)
RETURNS approval_requests LANGUAGE plpgsql AS $$
DECLARE
    snap jsonb;
    req approval_requests;
BEGIN
    PERFORM 1 FROM transactions WHERE transaction_id=p_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Transaction not found' USING ERRCODE='P0002'; END IF;
    PERFORM 1 FROM payment_events WHERE transaction_id=p_id FOR SHARE;
    snap := resolve_evidence(p_id);
    IF snap IS NULL THEN
        RAISE EXCEPTION 'Already credited or ineligible payment evidence';
    END IF;
    SELECT * INTO req FROM approval_requests
        WHERE transaction_id=p_id AND status='PENDING' FOR UPDATE;
    IF FOUND THEN
        IF req.evidence = snap THEN RETURN req; END IF;
        UPDATE approval_requests SET status='EXPIRED', reviewed_at=now()
            WHERE approval_id=req.approval_id;
        INSERT INTO audit_logs(transaction_id,action,details)
            VALUES(p_id,'EXPIRED',jsonb_build_object('approval_id',req.approval_id));
    END IF;
    INSERT INTO approval_requests(transaction_id,amount_cents,customer_id,currency,evidence)
        SELECT transaction_id,amount_cents,customer_id,currency,snap
        FROM transactions WHERE transaction_id=p_id RETURNING * INTO req;
    INSERT INTO audit_logs(transaction_id,action,details)
        VALUES(p_id,'APPROVAL_REQUESTED',jsonb_build_object('approval_id',req.approval_id));
    RETURN req;
END $$;

CREATE OR REPLACE FUNCTION resolve_review(
    p_approval bigint, p_decision text, p_reviewer text, p_comment text
) RETURNS approval_requests LANGUAGE plpgsql AS $$
DECLARE
    tid uuid;
    req approval_requests;
    outcome text;
    snap jsonb;
BEGIN
    IF p_decision IS NULL OR p_decision NOT IN ('APPROVE','REJECT') THEN
        RAISE EXCEPTION 'Invalid decision';
    END IF;
    SELECT transaction_id INTO tid FROM approval_requests WHERE approval_id=p_approval;
    IF NOT FOUND THEN RAISE EXCEPTION 'Approval not found' USING ERRCODE='P0002'; END IF;
    -- Same lock order as resolve_request.
    PERFORM 1 FROM transactions WHERE transaction_id=tid FOR UPDATE;
    PERFORM 1 FROM payment_events WHERE transaction_id=tid FOR SHARE;
    SELECT * INTO req FROM approval_requests WHERE approval_id=p_approval FOR UPDATE;
    IF req.status <> 'PENDING' THEN RAISE EXCEPTION 'Approval already processed'; END IF;

    IF p_decision='REJECT' THEN
        outcome := 'REJECTED';
    ELSE
        snap := resolve_evidence(tid);
        outcome := 'EXPIRED';
        IF snap IS NOT NULL AND snap=req.evidence
           AND req.amount_cents=(snap->>'amount_cents')::bigint
           AND req.customer_id=(snap->>'customer_id')::integer
           AND req.currency=snap->>'currency' THEN
            INSERT INTO ledger(transaction_id,customer_id,amount_cents,currency)
                VALUES(tid,req.customer_id,req.amount_cents,req.currency)
                ON CONFLICT(transaction_id) DO NOTHING;
            IF FOUND THEN
                IF NOT EXISTS (
                    SELECT 1 FROM ledger_entries WHERE transaction_id=tid
                    HAVING count(*)=2 AND sum(signed_amount)=0
                       AND max(signed_amount)=req.amount_cents
                ) THEN RAISE EXCEPTION 'Ledger verification failed'; END IF;
                outcome := 'APPROVED';
            END IF;
        END IF;
    END IF;
    UPDATE approval_requests SET status=outcome,reviewer=p_reviewer,
        review_comment=p_comment,reviewed_at=now()
        WHERE approval_id=p_approval RETURNING * INTO req;
    INSERT INTO audit_logs(transaction_id,action,details)
        VALUES(tid,outcome,jsonb_build_object('approval_id',p_approval,
            'reviewer',p_reviewer,'comment',p_comment));
    RETURN req;
END $$;
COMMIT;
