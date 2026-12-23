CREATE OR REPLACE VIEW ledger_entries AS

SELECT
    transaction_id,
    customer_id,
    'CLEARING_ACCOUNT' AS account_name,
    'DEBIT' AS entry_type,
    amount_cents AS signed_amount,
    currency,
    posted_at
FROM ledger

UNION ALL

SELECT
    transaction_id,
    customer_id,
    'CUSTOMER_WALLET' AS account_name,
    'CREDIT' AS entry_type,
    -amount_cents AS signed_amount,
    currency,
    posted_at
FROM ledger;