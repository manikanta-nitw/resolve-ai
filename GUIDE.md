# From a complaint to a verified credit

This lab asks what an investigator can safely conclude at a particular instant. The $500 case is fictional. The payment provider never receives a request.

## The two-minute demo

1. Open **Investigations**. Select delayed confirmation #10482, or simulate a fresh delayed case for $500. At 60 seconds, the provider says settled. The wallet has no credit and the settlement message is absent.
2. Click **Investigate**. The original case shows 72.4% because its ten illustrative probes include one failure and four slow requests. A new ID may have different probes. Try explaining why the credit button is unavailable.
3. Click **Advance to 130s** and **Investigate**. The matching receipt makes the case eligible. The earlier recommendation has expired. Check the amount and ID under **Review credit**.
4. Click **Approve credit**. The server checks the evidence again, posts once and verifies two offsetting entries. The downloaded HTML simulates this transition in memory. Click **Investigate** again. The existing journal row prevents a second proposal.
5. Select **Late conflict**. Approve it at 60 seconds. Advance twice to 180 seconds and investigate again. A second receipt differs by one cent. The system flags it for review. The earlier entry remains on the ledger.
6. Simulate another **Late conflict**. Advance to 180 *before* approving. Investigate. A conflicting receipt now prevents the first posting. Same evidence at 180 seconds, different history. This is the central experiment.
7. Open **Audit log** to compare both cases. Open **Evaluation** to discuss why a shuffled control matters.

## Read the implementation in this order

| Question | File and function | Important distinction |
|---|---|---|
| Which messages have arrived? | service.py · read | The server filters future events in SQL. Offline replay contains future fixtures and is only a teaching aid. |
| What can we predict? | triage.py · fit, probability | Two features estimate confirmation by 180 seconds. They cannot prove payment. |
| Who picks the next step? | investigation.py · graph | A conditional edge requests a forecast only for eligible cases at the trained horizon. |
| Which rule applies? | investigation.py · policy | P1 checks conflicting evidence before P2 checks an existing credit. This ordering preserves the late conflict. |
| What does a model do? | investigation.py · consult | Optional second opinion on a policy ID. Missing or conflicting model advice blocks a new approval when enabled. |
| What if another operator acts first? | service.py · apply | A row lock serialises changes. The version check rejects stale browser requests. Reload on HTTP 409. |
| What if two workers both try to credit? | resolve.py · replay | The journal key is the deposit ID. Repeated event IDs are insufficient protection. |
| What if verification fails? | service.py · apply | An exception rolls back the database transaction, including the credit. |

## Interview practice

**Why use LangGraph when rules can solve this?**

For seven cases an ordinary function is simpler. The graph makes the conditional forecast, rule lookup and optional model review separately observable. That brings dependency and runtime overhead. The SQL transaction is still the authority on whether a posting succeeds.

**What failed while building it?**

The first Docker HTTP smoke check hit a connection reset during startup. A retry configured only for refused connections missed that case. A bounded readiness check now retries transient failures on a read-only endpoint. Retrying a write would require checking idempotency first.

**What does the performance evidence mean?**

The policy matrix checks seven templates at three amounts and three times. These 63 combinations share templates. They do not measure generalisation. The timing excludes the database, cold start, model API and user interaction. The ML benchmark uses a different synthetic generator. A real evaluation would need time-separated incidents, verified outcomes and a review of error costs.

**Which parts did you personally solve?**

Write your own answer after running a change. Distinguish code generated with AI from your own hypothesis, implementation, debugging and tests. Do not claim production traffic or work you have not done.

## A change to own

Predict the result if a provider reports pending after a valid confirmation. Try the stale status case, then compare it with provider pending. Explain why an old message and the current provider record have different authority. Add a new test for the case where a later notification differs in currency. Record your expectation, observed response and the smallest code change needed. Keep the test even if the implementation already passes.

## Limits and next experiments

The demo assumes trusted synthetic records. The role is one local operator. Declining a proposal leaves the case in review and a subsequent investigation can reopen it. There is no authentication, external payout, refund, dispute resolution or ongoing monitoring. A live system would require authenticated operators, protected event ingestion, durable access logs and explicit separation of duties. Do not expose the demo service publicly.

## Rehearse before the interview

Use the [recorded build](https://github.com/manikanta-nitw/resolve-ai/actions/runs/51025415640) for the exact code tested. The demo artifact includes the self-contained HTML and browser screenshots. Download the video when available. The repository is private, so a recruiter cannot open these links unless you grant access. Use the exported demo for private review.

First explain the problem in 20 seconds. Then demonstrate the two timelines in one minute. Finish with what the experiment leaves unresolved, including real provider evidence, operator authentication and why you would independently validate the optional language model.
