# Day 2  /  A missing message is not a failed payment

A $500 deposit is settled at the provider. At 60 seconds our wallet has received no confirmation. Can we estimate the chance that one will arrive by 180 seconds?

## 1 · Establish what is observable

[baseline.py](baseline.py) replays the original generator. It selects only deposits with zero notifications by 60 seconds. Of 1,177 waiting cases, 575 later receive a settled notification and 602 do not. Another 609 have conflicting amounts. Those already have a message and need a different investigation.

The observed 48.9% applies to the waiting group as a whole. Day 1 picks the scenario independently of wallet and amount. There is no designed signal there to distinguish one waiting deposit from another. Never give the model the scenario name or a future timestamp.

## 2 · Change one assumption

[triage.py](triage.py) makes a separate synthetic population of waiting cases. A hidden random variable represents provider trouble. It changes both the results of ten service checks and the probability of a later confirmation. The model sees only the fractions of failed and slow checks at second 55. The other checks are healthy. These are simulated inputs, not real provider observations.

A confirmation in (60, 180] gives label 1. A later or absent confirmation gives label 0. Zero means the deadline passed without confirmation. It does not establish a permanent failure. Cases already confirmed by second 60 are ineligible.

## 3 · Learn a probability

Run these commands from the project directory with Python 3.12. The experiment needs no third-party packages.

```sh
python triage.py
python triage.py --probe 1 4
python triage.py --probe 7 1
python -m unittest -v test_triage
```

The three learned weights are an intercept and two coefficients. For one failed and four slow checks, the score is approximately 0.5447 − 2.6138 × 0.1 + 1.7075 × 0.4 = 0.9663. The logistic function 1 / (1 + exp(−score)) converts this to about 72.4%.

During training the model starts with zero weights. For each row it compares its probability with the actual 0 or 1 label, then adjusts each weight by subtracting learning rate × prediction error × feature. The intercept uses a constant feature of one. Training runs for 20 passes with decreasing step sizes. With two inputs, logistic regression is easy to inspect.

## 4 · Try to disprove the result

The experiment trains on 8,000 cases from seed 42 and evaluates on 2,000 different cases from seed 43. The generator is the same for both. The Brier score averages (probability − label)². A prediction of 0.8 costs 0.04 if confirmation arrives and 0.64 if it doesn't. Lower is better.

| Method on the same test cases | Brier score |
|---|---:|
| Constant probability from the training set | 0.25000 |
| Logistic regression using both probes | 0.20948 |
| Same model with randomly reassigned probes | 0.28599 |

The shuffled comparison breaks the relationship we built into the simulator. It checks whether correct pairing matters. It does not validate our assumptions about real provider outages. Try another run with `python triage.py --seed 99`.

## 5 · Decide what the model can do

A 72.4% prediction could inform investigation priority. It cannot authorise payment. The experiment has no database connection. The Day 1 ledger still requires matching evidence. Before using real telemetry, group related outages, split by time, check calibration, measure the cost of delaying review, and test against a fixed wait policy.

## Your turn

Keep the number of healthy probes at five. Change one failed and four slow to four failed and one slow. Predict the direction of change, run `python triage.py --probe 4 1`, and explain the result from the two coefficient signs. Then explain why a confident prediction cannot replace a receipt.

**Interview question** — Why didn't you train directly on the Day 1 labels?

At the decision time a late message and a missing one look identical. Using arrival time would reveal the answer. The experiment separates what is observable from what is learned later, and tests a new telemetry assumption on synthetic data. Production validation remains open.
