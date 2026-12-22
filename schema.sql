-- Only synthetic USD deposits. Each deposit represents one business operation.
CREATE TABLE deposits (
    id bigint PRIMARY KEY,
    wallet bigint NOT NULL CHECK (wallet > 0),
    cents bigint NOT NULL CHECK (cents > 0),
    currency text NOT NULL CHECK (currency = 'USD'),
    provider_state text NOT NULL CHECK (provider_state IN ('settled','pending'))
);

-- One row represents one delivery attempt. Redelivery can reuse the event ID.
CREATE TABLE deliveries (
    attempt bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    deposit_id bigint NOT NULL REFERENCES deposits,
    event_id text NOT NULL,
    state text NOT NULL CHECK (state IN ('settled','pending')),
    cents bigint NOT NULL CHECK (cents > 0),
    currency text NOT NULL,
    arrived_s integer NOT NULL CHECK (arrived_s >= 0)
);
CREATE INDEX delivery_order ON deliveries(deposit_id, arrived_s, attempt);

-- One immutable-by-convention receipt per credited deposit. The amount and
-- beneficiary are copied at posting time and constrained to match the deposit.
ALTER TABLE deposits ADD UNIQUE(id, wallet, cents, currency);
CREATE TABLE journal (
    deposit_id bigint PRIMARY KEY,
    wallet bigint NOT NULL,
    cents bigint NOT NULL,
    currency text NOT NULL,
    posted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (deposit_id,wallet,cents,currency)
        REFERENCES deposits(id,wallet,cents,currency)
);

-- A single journal row always projects to two equal and opposite legs.
CREATE VIEW entries AS
    SELECT deposit_id, 'clearing' AS account, currency, cents AS signed_cents FROM journal
    UNION ALL
    SELECT deposit_id, 'wallet/' || wallet::text, currency, -cents FROM journal;

-- Kept separate from operational data. Never pass these labels to a predictor.
CREATE TABLE truth (
    deposit_id bigint PRIMARY KEY REFERENCES deposits,
    scenario text NOT NULL
);
