# FinSentra: High-Level Design (HLD)

| | |
|---|---|
| Product | FinSentra, a real-time UPI fraud intelligence platform |
| Earlier name | FraudLens |
| Document date | 19 Dec 2026 |

> Items marked **[match to code]** are design intent that could not be confirmed from the build notes. Check them against the repository before committing this file.

## 1. Purpose
This document describes the overall architecture of FinSentra: the main components, how they interact, and the key design decisions behind them.

## 2. Architecture overview

```
                +-------------------------+
                |  Analyst / Admin /      |
                |  Viewer (browser)       |
                +------------+------------+
                             |
                +------------v------------+
                |   Next.js dashboard     |
                |   (Risk Overview UI)    |
                +------------+------------+
                             | HTTPS / JSON
                +------------v------------+
                |    FastAPI backend      |
                |  auth | scoring | batch |
                |  case reports | audit   |
                +---+-----------+------+--+
                    |           |      |
        +-----------v--+   +----v---+  +--v-----------+
        |  ML models   |   |Postgres|  |   Neo4j      |
        |  XGBoost,    |   |(users, |  |  (account    |
        |  ensemble    |   | cases, |  |   graph)     |
        +------^-------+   | audit) |  +--------------+
               |           +--------+
   +-----------+-----------+          +----------------+
   |  Offline ML pipeline  |          |  Gemini API    |
   |  simulate, features,  |          |  (summaries)   |
   |  train, evaluate      |          +----------------+
   +-----------------------+
```

PostgreSQL, Neo4j and Gemini are part of the design. In the build notes they are marked **not yet run**.

## 3. Components

| Component | Responsibility | Status |
|---|---|---|
| Dashboard (Next.js) | Login, Risk Overview, alerts and cases, batch upload, report download, F1 and confusion matrix views | Built, build verified |
| Backend API (FastAPI) | Authentication and roles, single and batch scoring, case reports, audit logging, auto-generated API docs | Built, 6 tests pass |
| ML pipeline (Python) | Simulate data, build features, train and evaluate models, save artifacts | Built |
| Model layer | XGBoost, logistic regression baseline, ensemble. Isolation Forest is part of the ML work **[match to code]** | Built |
| PostgreSQL | Users, cases, audit log | Not yet run |
| Neo4j | Accounts and payments as a graph, to study fraud rings | Loader written, not yet run |
| Gemini API | Plain-language summaries of fraud patterns **[match to code]** | Live call not yet run |
| Docker Compose and AWS | Packaging and cloud hosting | Not yet run, no live URL |

## 4. Data flows

### 4.1 Real-time scoring
1. A transaction reaches the API.
2. The API builds the same features used in training.
3. The models return fraud probabilities.
4. The ensemble combines them into one risk score.
5. An explanation is attached to the score.
6. The result appears on the dashboard.
7. The action is written to the audit log.

### 4.2 Batch scoring
1. The user uploads a CSV file.
2. Each row goes through the same scoring path as a single transaction.
3. The results come back as a table with risk scores.

### 4.3 Training (offline)
1. Generate simulated transactions with planted fraud patterns.
2. Build features.
3. Split by time: train on earlier data, test on later data.
4. Train the models and evaluate them.
5. Save the model artifacts that the API loads.

## 5. Key design decisions

| Decision | Reason |
|---|---|
| Simulated data | Real UPI data is private |
| Time-based train/test split | Mimics real use (predict the future from the past) and avoids leakage |
| PR-AUC, precision, recall and F1 as metrics | Fraud is rare, so accuracy would mislead |
| XGBoost as the core model | Strong on tabular data and rare classes |
| Logistic regression baseline | Shows the added complexity is worth it (0.605 vs 0.799) |
| GraphSAGE kept out of the live score | It did not beat an MLP, so it added complexity without gain |
| Ensemble reported | Effectively tied with XGBoost (0.795 vs 0.799) and adds a second signal |
| Role-based access and audit log | Least privilege and accountability in a financial setting |
| FastAPI | Fast, typed, auto-generated API docs |

## 6. Model results (simulated data, time-split test)

| Model | PR-AUC | Notes |
|---|---|---|
| Logistic regression | 0.605 | Baseline |
| XGBoost | 0.799 | Best single model |
| Ensemble | 0.795 | Precision 0.850, recall 0.684, F1 0.758 |

Weakest case: fake collect requests, only 31% caught.

## 7. Security design
- Authentication with admin, analyst and viewer roles.
- Authorisation checked on the backend for every protected action.
- Audit log of who did what and when.
- Passwords stored hashed and API access token-based **[match to code]**.

## 8. Scalability and performance
One-worker load test: 38 requests per second, p50 529 ms, p95 700 ms, 0 failures.

Scaling path:
- Run multiple API workers or containers behind a load balancer.
- Optimise the feature-building and model steps to cut latency.
- Move state into PostgreSQL once it is verified.

## 9. Deployment view
The target is Docker Compose locally and AWS in the cloud. Neither has been run yet, so there is no live demo URL.

## 10. Testing strategy
Done: 6 backend tests, a frontend production build, a signed-in browser check, and a load test.

To do: end-to-end tests with PostgreSQL and Neo4j running in Docker, and a live Gemini call.

## 11. Limitations
- Simulated data only, so real-world performance is unproven.
- Fake collect requests are caught only 31% of the time.
- Latency is not yet bank-grade.
- Several infrastructure pieces are unverified.
- The demo video's dashboard screens are animated recreations, not screen recordings.
