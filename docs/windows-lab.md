# Windows lab · Evidence and limitations

[Back to the repository](../README.md) · This companion report describes a separate modular Windows build. The commands below apply only to that local checkout.

**Where’s my money?** A payment investigation simulator by Manikanta Mommileti, NIT Warangal.

A bank can report success while a wallet still shows no credit. A late message can look exactly like a missing one. Resolve AI replays what a reviewer could see at two points in time, explains the decision and checks the evidence again before recording a simulated credit.

**Local simulation · Synthetic USD deposits · No real funds**

## Try the hardest case in one minute

1. Open **Payments → Late confirmation** at one minute. The sample deposit is $4,667.07. No settlement message has arrived. The policy waits.
2. Select **Ask Resolve → Explain the forecast**. The example inputs produce an 85.01% chance of confirmation by three minutes. The forecast has no authority to move money.
3. Jump to three minutes. A matching settlement arrived at 131 seconds. The deposit can now go to a human reviewer. The wallet remains unchanged until approval.
4. Switch to **No confirmation** at three minutes. The system escalates the case. Compare the evidence behind the two outcomes.

The time controls replay payment events. The ledger always shows its current state. Dashboard telemetry is illustrative, so different cases can display the same forecast.

## Can six approvals create six credits?

In an isolated PostgreSQL test, six concurrent requests for one fictional $500 deposit returned the same approval ID. Six overlapping review attempts produced **one approval and five blocked retries**. The database recorded one credit, two offsetting ledger entries and two audit events. The original simulation’s ledger summary was unchanged.

The test exercises the database functions directly. It covers one contested deposit in a local environment. It does not establish production throughput or guarantee exactly-once processing across external systems.

### How the write path works

- The request and review functions lock the transaction first. A partial unique index permits one pending approval per deposit.
- Review compares the current evidence against the original snapshot. Changed evidence expires the request.
- A unique transaction ID protects the credit insert. The database verifies that the ledger view produces two opposite entries before completing the approval.
- The audit log records the request and its outcome. A second review of a completed approval is blocked.

## Architecture

```mermaid
flowchart TD
  UI["Payment dashboard"] --> API["FastAPI"]
  API --> G["LangGraph investigation"]
  DB[("PostgreSQL")] -->|"Deposit, visible events, ledger"| G
  G -->|"Eligible at 60 seconds"| ML["Confirmation forecast"]
  G --> Rules["Payment policy"]
  ML -->|"Advisory score"| Rules
  Rules --> QA["Ask Resolve · Read only"]
  Rules -->|"Eligible deposit"| Human["Human review"]
  Human -->|"Submit decision"| Check["Lock and recheck evidence"]
  Check -->|"Approved and unchanged"| Credit["Insert one credit"]
  Credit -->|"Verify two balanced entries"| DB
  Check -->|"Rejected or expired"| Audit["Audit outcome"]
  Credit --> Audit
  Audit --> DB
  API -->|"Cached predictions"| Cache[("Redis")]
```

The local assistant uses character-level TF-IDF to match questions to supported topics. Answers use templates and cite the selected case’s evidence. Unknown questions can lead to abstention. The optional paid classifier can select a topic from a fixed list. The separate review console offers optional model-generated drafts. Neither model path can approve a credit. The local checks below did not evaluate paid model quality.

## What was measured

| Local test | Observed result | Scope |
|---|---|---|
| Simulation | 10,000 transactions, 2,961 events, 2,805 eligible deposits | Six synthetic scenarios |
| Decision and evidence regression | 120/120 checks passed | 60 distinct deposits observed at 60 and 180 seconds |
| Local brief response time | Median 21.47 ms, p95 30.17 ms | Sequential local requests in one recorded run |
| Assistant checks | 11 questions passed and an invalid cutoff was rejected | Selected examples and input validation |
| Additional question probes | 12/12 passed | Topic matching, event citations and authorization flag on selected prompts |
| Concurrent settlement | 1 approved, 5 blocked | Six overlapping PostgreSQL review sessions |

These checks measure workflow behavior. Predictive accuracy is measured separately.

## Why keep the simpler model?

The forecast estimates whether a pending payment will be confirmed by 180 seconds. The original logistic regression model achieved **71.13% accuracy**, **0.7823 ROC-AUC** and a **0.1907 Brier score** on held-out synthetic data.

A later experiment compared five configurations on a fresh split of 50,000 synthetic examples. It kept 301 repeated feature rows grouped with identical input patterns. The split contained 35,034 training, 7,487 validation and 7,479 test rows. The best alternative by validation Brier score was isotonic-calibrated logistic regression.

| Same-split test metric | Retrained logistic baseline | Isotonic alternative |
|---|---:|---:|
| Accuracy | 71.80% | 71.85% |
| Recall | 74.02% | 75.50% |
| Precision | 72.66% | 72.09% |
| ROC-AUC | 0.78626 | 0.78613 |
| Brier score, lower is better | 0.188425 | 0.188352 |

The alternative caught 58 more confirmations and produced 54 more false positives. Its Brier improvement was 0.000073. The paired 95% bootstrap interval across 1,500 resamples ran from −0.000358 to +0.000504. The interval included zero, so the existing model stayed in place. Comparing the original accuracy with the new experiment directly would mix different splits.

## Run the existing Windows lab

These commands assume the modular VS Code project, an activated Python 3.12 environment with dependencies installed, the trained model and reports, and initialized PostgreSQL and Redis containers. The lab uses the local PostgreSQL container named `resolve_ai_db`. This is a restart guide for a configured lab. A clean-machine installation still needs verification.

**PowerShell terminal 1**

```powershell
python -m uvicorn backend.ask23:app --host 127.0.0.1 --port 8000
```

Open [Ask Resolve](http://127.0.0.1:8000/ask) or the [review console](http://127.0.0.1:8000/brief). Keep paid options off for the local demo. Review actions persist simulated changes.

**PowerShell terminal 2**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
python tests/check_step18.py
python tests/benchmark_step19.py
python tests/check_step23.py
python tests/check_step24.py --race
Invoke-RestMethod http://127.0.0.1:8000/ledger/summary
```

The race test needs Docker and permission to create a temporary database. It copies only the public schema, inserts a synthetic fixture and removes the test database after the run. Avoid simultaneous manual reviews while comparing ledger summaries. Run `python -m ml.step22_compare` separately to reproduce the model experiment without replacing the active model.

## Limits and next validation

- Synthetic timing and telemetry cannot establish reliability on a real payment provider. A future evaluation should use independent provider and time splits.
- The reviewer name is a label in a single-operator lab. Keep the server bound to localhost. Public use would require authentication, authorization and additional safeguards.
- The ledger view derives matching entries from a credit record. This is a simplified accounting simulation.
- The assistant’s local tests cover selected questions. New phrasing and questions that mix several intents can still be misclassified.
