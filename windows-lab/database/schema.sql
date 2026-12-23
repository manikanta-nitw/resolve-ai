CREATE TABLE IF NOT EXISTS transactions (
    transaction_id UUID PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount_cents BIGINT NOT NULL
        CHECK (amount_cents > 0),
    currency VARCHAR(3) NOT NULL,
    transaction_type VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    transaction_time TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS payment_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    transaction_id UUID NOT NULL
        REFERENCES transactions(transaction_id),
    event_id VARCHAR(100) NOT NULL,
    amount_cents BIGINT NOT NULL
        CHECK (amount_cents > 0),
    currency VARCHAR(3) NOT NULL,
    event_status VARCHAR(20) NOT NULL,
    arrival_seconds INTEGER NOT NULL
        CHECK (arrival_seconds >= 0)
);

CREATE TABLE IF NOT EXISTS scenario_labels (
    transaction_id UUID PRIMARY KEY
        REFERENCES transactions(transaction_id),
    scenario VARCHAR(50) NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
    transaction_id UUID PRIMARY KEY
        REFERENCES transactions(transaction_id),
    customer_id INTEGER NOT NULL,
    amount_cents BIGINT NOT NULL
        CHECK (amount_cents > 0),
    currency VARCHAR(3) NOT NULL,
    posted_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    transaction_id UUID
        REFERENCES transactions(transaction_id),
    action VARCHAR(100) NOT NULL,
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_payment_events
ON payment_events(transaction_id);

CREATE INDEX IF NOT EXISTS idx_customer
ON transactions(customer_id);

CREATE INDEX IF NOT EXISTS idx_transaction_status
ON transactions(status);

CREATE INDEX IF NOT EXISTS idx_audit_transaction
ON audit_logs(transaction_id);