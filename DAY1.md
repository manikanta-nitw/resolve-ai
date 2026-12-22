# Day 1  /  Why a retry must be boring

**Learning goal** — Predict what happens after a crash, then test that prediction.

## 01 · Separate a payment from a message

A deposit is the business operation. A webhook is a message about it. A gateway can send two messages about one deposit. In [trace.py](trace.py), deposit 10482 has two event IDs, e1 and e2. Before running the trace, predict the wallet total at 60, 130 and 135 seconds.

## 02 · Read the tables in schema.sql

- **deposits** records what the simulated provider reports, including wallet, amount and settlement status. $500 becomes 50,000 cents so arithmetic stays exact.
- **deliveries** stores every notification attempt. Its arrival time controls which evidence the worker can see.
- **journal** records the financial effect. The primary key is the deposit ID. A composite foreign key also binds the amount, wallet and currency to the original deposit.
- **entries** projects each journal row into a debit to clearing and a credit to a wallet liability. With debits positive and credits negative, +50,000 and −50,000 net to zero. The liability increases by $500. The negative sign does not mean the customer lost money.
- **truth** holds the generator's answer key for reporting. Replay never consults it.

## 03 · Trace the decision in resolve.py

Read replay() from the SELECT upwards. Check the provider is settled. Limit notifications to the cutoff time. Group by deposit. Require at least one settlement message and require every visible amount and currency to match. A stale pending message cannot undo a settlement. A one-cent disagreement blocks a fresh credit.

At 60 seconds there is no eligible notification. At 130 seconds there is one. At 135 seconds there are two messages for the same deposit. GROUP BY combines both inside one query. The primary key protects across separate queries.

## 04 · Explain the race

Imagine two workers both read “no credit yet”. Both might then try to insert. A preliminary SELECT alone cannot close the gap between checking and writing. Here PostgreSQL enforces uniqueness during the insert. ON CONFLICT DO NOTHING lets the other worker finish without posting again. RETURNING tells each worker which rows it actually added.

If the worker loses the acknowledgement after commit, retrying still leaves one credit. If it fails before commit, the uncommitted write rolls back and a retry can post. This guarantee covers the local journal only. An external payout would need separate safeguards.

## 05 · Challenge the evidence

Run the concurrent worker test. It starts two connections with a barrier. The expected insertion counts are zero and one in either order. This exercises a race without proving all possible schedules. The balanced view alone cannot detect a double credit, because a duplicated pair would also balance. Check uniqueness and the expected wallet amount independently.

## 06 · Make one change yourself

In a local copy change the second amount in trace.py to 49999 and its arrival time to 125. Predict the result before you run it. At 130 seconds the two observations disagree, so no credit should be posted. Now move that conflicting event to 135. The first settlement has already posted at 130. The current code leaves it in place. Describe how you would flag this case for review without silently reversing a payment.

Record the input, your prediction, actual output and one design improvement. That gives you a specific engineering decision to discuss. Be clear about which work you implemented, tested or reviewed and where AI helped.

## 07 · Connect this to ML

At 60 seconds a delayed notification and a missing one can look identical. The generator samples amounts and wallet IDs independently of delay. A model that sees future arrival times or the scenario label would cheat. Before training, define the precise decision time, hide future observations and compare against a simple waiting rule. If predictive signals are missing, collect better observations or abstain.

## Practise aloud

**Why keep the database rule when an agent could check the balance?**

An agent can recommend a resolution. Between its check and its decision, another worker may post the same deposit. The database is where both writes meet, so it is the right place to enforce uniqueness.

**What did this experiment establish?**

The simulated ledger handled retries and matching delayed confirmations under the tested assumptions. The results do not cover real providers, changing provider state, chargebacks or the accuracy of a future model.
