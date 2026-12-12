# FinSentra: real-time UPI fraud intelligence

Scores each payment 0–100, explains why, traces the money through linked accounts and gives investigators a case workflow.

![Command centre](docs/screens/overview.png)

> All data is **simulated**. Real UPI fraud data is not public. The results show the method works on this
> simulation; they are not evidence of performance on real traffic.

## Run it

Create a root `.env` from `.env.example` and set `ADMIN_PASSWORD`, `ANALYST_PASSWORD`,
`VIEWER_PASSWORD`, and `SECRET_KEY` before starting the backend. The backend reads these
values from that file without printing passwords; `.env` is ignored by Git.

```bash
# backend
cd backend
pip install -r requirements.txt
python -m ml.train                       # generates data, trains, evaluates (about a minute)
uvicorn app.main:app --port 8000

# frontend (second terminal)
cd frontend
npm ci
npm run dev                              # http://localhost:3000
```

Or everything with Docker: `cp .env.example .env`, edit it, `docker compose up --build`.

## Architecture

```mermaid
flowchart TD
  S[Synthetic UPI records / CSV / simulated API] --> F[FastAPI: validation and feature engineering]
  F --> M[ML engine: XGBoost + Isolation Forest]
  F --> G[Account-network rules]
  M --> R[Risk engine: 0-100 score + SHAP evidence]
  G --> R
  R --> D[(PostgreSQL: cases and audit log)]
  D --> U[Next.js dashboard: alerts, network graph, reports]
  S -. optional .-> N[(Neo4j: Cypher mule query)]
```

The live graph is built in memory. Neo4j is a separate, optional loader and query.

## Security
Signed HttpOnly, SameSite=Strict session cookie; admin, analyst and viewer roles; audit log; input validation;
login lock after 5 failures. Demo level: fixed users from environment variables, no MFA. Use HTTPS and set
`COOKIE_SECURE=1` when deployed. API reference: [docs/API.md](docs/API.md), interactive at `:8000/docs`.

## Tests
`cd backend && python -m pytest` (features, scoring, batch, roles, audit, case workflow).

## Results (test = last 12 of 60 days, split by time)

| Model | PR-AUC | Precision | Recall | F1 | False alarms / 1,000 |
|---|---|---|---|---|---|
| Hand-written rules | 0.075 | 0.260 | 0.195 | 0.223 | 4.93 |
| Isolation Forest (unsupervised) | 0.290 | 0.308 | 0.397 | 0.347 | 7.88 |
| Logistic regression | 0.605 | 0.885 | 0.489 | 0.630 | 0.56 |
| XGBoost | 0.799 | 0.852 | 0.695 | 0.766 | 1.07 |
| FinSentra ensemble | 0.795 | 0.850 | 0.684 | 0.758 | 1.07 |

Confusion matrix (ensemble): 119 caught, 55 missed, 21 false alarms, 19,647 genuine passed.

Honest findings:
- Compare the XGBoost and ensemble rows: the extra signals add little on this data.
- Fake collect requests are hard: 31% caught, because the victim uses their own phone and city.
- Mule accounts, PR-AUC: MLP (account features only) 0.991, GraphSAGE (uses network) 0.988. GraphSAGE is not in the live score.
- "Shared device" is a very strong signal partly because the simulator reuses a small set of fraud devices.

## Load test
`python scripts/load_test.py 500 20` on a cloud development container, one API worker: **38 requests/s, p50 529 ms,
p95 700 ms, 0 failures**. That is modest. Likely cause (not yet profiled): per-row pandas and Isolation Forest overhead. Next steps would be
micro-batching and moving feature state to Redis so several workers can run.

## Design decisions
- **One feature engine for training and serving**, so features cannot drift apart or see the future.
- **Time-based split**, thresholds picked on validation only.
- **PR-AUC and false alarms**, not accuracy: fraud is under 1% of payments.
- **Exact TreeSHAP** reasons from XGBoost. They explain the classifier, not the small anomaly and network terms.

## Optional parts
- Gemini: set `GEMINI_API_KEY` (and `GEMINI_MODEL` if the default is retired). Without it a rule-based summary is shown.
- GNN: `pip install -r requirements-gnn.txt && python -m ml.gnn`
- Neo4j: `docker compose exec backend python -m ml.neo4j_load`

## Limits
Single API worker (state is in memory), demo database is rebuilt on each start, replayed
rather than real payment stream. Production would need Kafka, a feature store (Redis), auth and monitoring.

Map: [@svg-maps/india](https://www.npmjs.com/package/@svg-maps/india), CC BY 4.0.
