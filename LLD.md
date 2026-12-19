# FinSentra: Low-Level Design (LLD)

| | |
|---|---|
| Product | FinSentra, a real-time UPI fraud intelligence platform |
| Earlier name | FraudLens |
| Document date | 19 Dec 2026 |

> This is the reference design. Paths, field names, endpoints and schemas marked **[match to code]** could not be confirmed from the build notes. Replace them with the real names from the repository before committing this file. Numbers (metrics, load test, test counts) come straight from the build notes.

## 1. Repository layout (reference)

```
fraudlens/            # delivery zip is still named fraudlens.zip
  ml/                 # data simulation, features, training, evaluation
  backend/            # FastAPI app, auth, routes, services, tests
  frontend/           # Next.js dashboard
  docs/               # architecture diagram, API docs, PRD / HLD / LLD
  docker-compose.yml  # written, not yet run
```

## 2. ML pipeline

### 2.1 Data simulation
Generates transactions with a timestamp, sender, receiver, amount and a fraud label, and plants fraud patterns in them, including fake collect requests. **[match to code]** which fraud types the simulator creates.

### 2.2 Feature building
Turns raw fields into numbers the model can use. Typical examples:
- Amount compared with the sender's usual amount.
- Number of transactions in a recent time window.
- Whether the receiver is new to the sender.
- Time of day.

**[match to code]** the actual feature list. The same feature code must run in training and in the API, so training and live scoring never disagree.

### 2.3 Time-based split
Sort by time, train on the earlier portion, test on the later portion. This mimics real use and avoids data leakage.

### 2.4 Models

| Model | Role | PR-AUC |
|---|---|---|
| Logistic regression | Baseline | 0.605 |
| XGBoost | Best single model | 0.799 |
| Ensemble | Combined score used by the system | 0.795 |
| Isolation Forest | Unsupervised anomaly signal **[match to code]** how it enters the score | n/a |
| GraphSAGE (PyTorch Geometric) | Tested, not in the live score | No gain over MLP |

Ensemble operating point: precision 0.850, recall 0.684, F1 0.758. **[match to code]** which models are in the ensemble and how they are weighted.

### 2.5 Threshold
A probability cut-off turns the risk score into an alert. A lower cut-off catches more fraud but raises false alarms; a higher cut-off does the opposite. **[match to code]** the chosen value.

### 2.6 Artifacts
Trained models and any scalers or encoders are saved to disk and loaded by the backend at startup. **[match to code]** file names and format.

## 3. Backend (FastAPI)

### 3.1 Endpoints (reference)

| Method | Path | Roles | Purpose |
|---|---|---|---|
| POST | /auth/login | any | Exchange credentials for an access token |
| POST | /score | analyst, admin | Score one transaction |
| POST | /score/batch | analyst, admin | Score every row of an uploaded CSV |
| GET | /transactions | all | List scored transactions and alerts |
| GET | /cases/{id}/report | analyst, admin | Download a case report |
| GET | /metrics | all | F1, confusion matrix and evaluation results |
| GET | /audit | admin | Read the audit log |
| GET | /docs | any | Auto-generated API documentation |

**[match to code]** actual paths and request/response shapes.

### 3.2 Single-score request and response (reference)

Request:
```json
{
  "txn_id": "T123",
  "timestamp": "2026-12-01T10:15:00",
  "sender": "user_a",
  "receiver": "user_b",
  "amount": 24500.0,
  "type": "collect"
}
```

Response:
```json
{
  "txn_id": "T123",
  "risk_score": 87,
  "risk_level": "high",
  "reasons": ["amount far above sender's usual", "receiver is new"]
}
```

### 3.3 Scoring service flow
1. Validate the input.
2. Build features.
3. Run the models.
4. Combine into the ensemble score.
5. Compare with the threshold to set the risk level.
6. Attach the explanation.
7. Write an audit-log entry.
8. Return the response.

### 3.4 Batch scoring flow
1. Accept the CSV and check the required columns.
2. Score each row through the same service as 3.3.
3. Collect the results and return them as a table.
4. Reject or report bad rows instead of failing the whole file.
5. Write one audit-log entry for the batch.

### 3.5 Case report
Builds a downloadable report for one suspicious case: transaction details, risk score, reasons and analyst notes. **[match to code]** the file format.

### 3.6 Error handling
| Situation | Response |
|---|---|
| Missing or invalid token | 401 |
| Role not allowed | 403 |
| Invalid input or bad CSV | 422 with a clear message |
| Unexpected failure | 500, logged, no internal details leaked |

## 4. Authentication and authorisation

### 4.1 Role permission matrix

| Action | Admin | Analyst | Viewer |
|---|---|---|---|
| View dashboards | Yes | Yes | Yes |
| Score a transaction | Yes | Yes | No |
| Batch score a CSV | Yes | Yes | No |
| Handle cases and download reports | Yes | Yes | No |
| Read the audit log | Yes | No | No |
| Manage users | Yes | No | No |

### 4.2 Rules
- Passwords are stored hashed, never as plain text, and API calls carry a token **[match to code]**.
- Authorisation is enforced on the backend, not only hidden in the UI.

## 5. Data model (reference, for PostgreSQL)

**users**
| Column | Type | Notes |
|---|---|---|
| id | integer, primary key | |
| username | text, unique | |
| password_hash | text | |
| role | text | admin, analyst or viewer |
| created_at | timestamp | |

**transactions**
| Column | Type | Notes |
|---|---|---|
| id | text, primary key | |
| timestamp | timestamp | |
| sender | text | |
| receiver | text | |
| amount | numeric | |
| type | text | for example collect or pay |
| risk_score | integer | 0 to 100 |
| risk_level | text | |

**cases**
| Column | Type | Notes |
|---|---|---|
| id | integer, primary key | |
| transaction_id | text, foreign key | |
| status | text | open, reviewed, closed |
| analyst_id | integer, foreign key | |
| notes | text | |

**audit_log**
| Column | Type | Notes |
|---|---|---|
| id | integer, primary key | |
| user_id | integer, foreign key | |
| action | text | |
| detail | text | |
| created_at | timestamp | |

**[match to code]** table and column names. PostgreSQL has not been run yet; confirm what the current build actually uses for storage.

## 6. Graph model (Neo4j, planned)
- Nodes: Account.
- Relationships: PAID, with amount and timestamp.
- Use: find clusters of accounts that pass money among themselves (fraud rings), and links between a flagged account and others.

The loader is written but not yet run.

## 7. Frontend (Next.js)
- **Login page:** gets a token and stores the role.
- **Risk Overview:** the main screen, with the dark palette from the brief (#0A1020 background, #141F32 panels, #47D6B0 teal, #F6C76B amber, #FF7979 red).
- **Alerts and cases:** list of flagged transactions, with reasons and a case report download.
- **Batch upload:** upload a CSV and view the scored table.
- **Evaluation view:** F1 score and confusion matrix.
- Role-aware UI: viewers see read-only screens; actions are hidden for roles without permission, and the backend still enforces them.

## 8. Explainability
Each flagged transaction shows the factors that pushed the risk up, for example "amount far above the sender's usual" or "receiver is new". **[match to code]** the method (for example SHAP or XGBoost feature importance). Gemini summaries are planned on top; the live call has not been run.

## 9. Testing

| Check | Result |
|---|---|
| Backend tests | 6 pass |
| Frontend build | Passes |
| Signed-in browser check | Done |
| Load test (one worker) | 38 req/s, p50 529 ms, p95 700 ms, 0 failures |
| Docker Compose | Not yet run |
| PostgreSQL | Not yet run |
| Neo4j loader | Not yet run |
| Live Gemini call | Not yet run |
| AWS deployment | Not yet done |

## 10. Configuration
Settings such as secret keys, database URLs, model paths and the Gemini API key belong in environment variables, never in the code or the repository. **[match to code]** variable names.

## 11. Known limitations
- Simulated data only.
- Fake collect requests are caught only 31% of the time.
- Latency is not yet bank-grade (p50 529 ms with one worker).
- Infrastructure items listed in section 9 are unverified.
- The graph model did not beat an MLP, so it is not in the live score.
