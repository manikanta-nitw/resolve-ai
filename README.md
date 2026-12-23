# Resolve AI

![Resolve AI by Manikanta Mommileti. Two fictional receipts for the same deposit show $360.00 at 25 seconds and $360.01 at 135 seconds.](docs/media/cover.png)

**[Open Streamlit lab](https://resolve-ai-manikanta.streamlit.app/)**　·　**[Payment stories](https://resolve-ai-manikanta.awakebuffalo64.chatgpt.site/)**　·　**[Try the one-cent case](https://resolve-ai-manikanta.awakebuffalo64.chatgpt.site/console.html)**　·　[Offline replay](docs/replay/open-me.html)　·　**[Watch the 1m 56s demo](https://resolve-ai-manikanta.awakebuffalo64.chatgpt.site/walkthrough.mp4)**　·　[Run locally](#run-locally)　·　[Engineering notes](GUIDE.md)

A customer asks, **“The bank says settled. Where’s my money?”** Resolve AI reconstructs the evidence available at that instant, estimates whether a missing confirmation will arrive, and leaves the credit decision with a human reviewer. All payments are fictional.

> **Start in [Streamlit](https://resolve-ai-manikanta.streamlit.app/).** Run the investigation graph on seven cases and compare two approval histories. Credits stay within your session. [Payment stories](https://resolve-ai-manikanta.awakebuffalo64.chatgpt.site/) shows the companion lab’s six scenarios. [Review console](https://resolve-ai-manikanta.awakebuffalo64.chatgpt.site/console.html) opens this repository’s seven-case replay. The replay uses precomputed decisions and resets on refresh. The Docker version runs the graph and verifies writes in PostgreSQL.

## 01　The one-cent experiment

Select **Late conflict · #10487**. The first receipt matches the $360 deposit. At 135 seconds a second receipt arrives for $360.01. Try both histories.

| | A · Approve early | B · Wait for both receipts |
|---|---|---|
| At 60 seconds | Investigate → Review credit → Approve credit | Create a fresh **Late conflict** for $360 and leave it unapproved |
| At 180 seconds | Advance twice and investigate | Advance twice and investigate |
| Decision | Review the discrepancy | Review the discrepancy |
| Wallet | **$360 remains posted** | **$0 posted** |

The same two receipts lead to the same warning but different balances. [The conflict rule](investigation.py) runs before the existing-credit check. That ordering keeps the discrepancy visible even after a credit has posted. A reversal would require a separate process.

## 02　A prediction is not a receipt

![The local replay shows a $500 delayed deposit with a 72.4% forecast and no wallet credit.](docs/media/console.jpg)

In **Delayed confirmation · #10482**, the model estimates a **72.4%** chance of confirmation by 180 seconds from ten simulated provider checks. At 60 seconds the wallet still has no credit. At 130 seconds a matching receipt makes the case eligible for human approval.

| Question | Where to inspect it |
|---|---|
| Can the agent see a future message? | [Case reader](service.py) filters the event stream at the simulated clock. |
| What can the model influence? | [LangGraph workflow](investigation.py) routes eligible waiting cases to a forecast. An optional model cross-check can block a proposal but cannot approve it. |
| What if the evidence changes during review? | [Service tests](test_service.py) exercise changed receipts, stale requests, declined cases and repeated approvals. |
| What prevents double posting? | [Database schema](schema.sql) enforces journal uniqueness per deposit. [Two-worker test](test_resolve.py) checks that only one worker posts. |

## 03　Can the forecast beat a simple guess?

The [forecast experiment](DAY2.md) trains on 8,000 synthetic cases and tests on another 2,000. A lower Brier score means less squared error in the predicted probabilities.

| Input to the forecast | Test Brier score |
|---|---:|
| Constant probability from training data | 0.25000 |
| **Logistic regression with provider checks** | **0.20948** |
| Same model with shuffled checks | 0.28599 |

Shuffling breaks the connection between the checks and the outcome. The worse score supports the value of those signals **in this simulator**. Real provider data could behave differently.

The [separate reconciliation replay](DAY1.md) starts with 10,000 fictional deposits. The first pass credits 8,214. Repeating it adds **zero**. Another 575 qualify later, leaving 1,211 open. These counts measure posting behavior, not prediction accuracy.

## 04　Six reviewers, one credit

In a [separate Windows lab](docs/windows-lab.md), six concurrent requests returned the same approval ID. Six overlapping approval attempts then produced **one approved credit, five blocked retries and two balanced entries**. The original ledger summary stayed unchanged.

[Run the Windows lab](windows-lab/README.md) · [Inspect the approval function](windows-lab/database/approval_schema.sql) · [Reproduce the race](windows-lab/tests/check_step24.py)

| Choose a version | What to try | Where state lives |
| --- | --- | --- |
| [Public Streamlit app](https://resolve-ai-manikanta.streamlit.app/) | Compare two decisions on the same one-cent discrepancy | Visitor session |
| [Root Docker lab](#run-locally) | Test the two-feature forecast and two concurrent workers | PostgreSQL |
| [Windows lab](windows-lab/) | Ask about a delayed deposit, compare five-feature forecasts and race six approvals | Separate PostgreSQL schema and Redis cache |

The Windows run passed 120 scenario checks. Those checks measure expected workflow decisions on synthetic cases. Forecast quality is reported separately in the [evaluation notes](docs/windows-lab.md).

## Run the Streamlit edition

The [Streamlit app](streamlit_demo/app.py) runs the same seven-case LangGraph investigation and recomputes the two-feature forecast. Each visitor gets a session-only simulation. Approvals disappear when the session resets. Use the Docker lab below for database-backed settlement.

From the repository root in a Python 3.12 virtual environment, run

```sh
python -m pip install -r streamlit_demo/requirements.txt
python streamlit_demo/check.py
python -m streamlit run streamlit_demo/app.py
```

For Streamlit Community Cloud, choose branch `main` and entrypoint `streamlit_demo/app.py`. No secrets are needed. Leave `RESOLVE_API_KEY` unset.

[Set up the Windows lab in VS Code](windows-lab/README.md)

## Run locally

From a clone with Docker Compose installed, start the simulation on port 8000.

```sh
docker compose up --build console
```

Open the [investigation console](http://127.0.0.1:8000) or [API explorer](http://127.0.0.1:8000/docs). The default path needs no model key. In a second terminal, run the test suite and the 63-case policy matrix.

```sh
docker compose run --build --rm lab python -m unittest -v
docker compose run --rm lab python evaluate.py
```

For a quick check with Python 3.12 alone, run the forecast experiment and its tests.

```sh
python triage.py
python -m unittest -v test_triage
```

[Architecture and setup](LAB.md)　·　[Demo script](GUIDE.md)　·　[CI workflow](.github/workflows/check.yml)　·　[Offline export](export_demo.py)

**Scope**　Local educational sandbox. Simulated USD deposits, trusted provider snapshots and a single operator. No real payment connections, production authentication, refunds or automatic reversals.

Built by [Manikanta Mommileti](https://github.com/manikanta-nitw) · NIT Warangal
