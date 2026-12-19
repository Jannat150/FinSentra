# FinSentra: Product Requirements Document (PRD)

| | |
|---|---|
| Product | FinSentra, a real-time UPI fraud intelligence platform |
| Earlier name | FraudLens (same project, renamed) |
| Document date | 19 Dec 2026 |
| Data | Simulated (real UPI data is private) |

> Items marked **[match to code]** are design intent that could not be confirmed from the build notes. Check them against the repository before committing this file.

## 1. Overview
FinSentra scores UPI transactions for fraud risk, explains why a transaction looks risky, and gives fraud analysts a secure dashboard to investigate and act.

## 2. Problem
UPI payments are instant and very hard to reverse. Fraudsters trick users instead of hacking banks: fake collect requests, impersonation, QR scams, and mule accounts that pass money along. Fraud is rare compared with normal payments, so it is hard to detect. Fixed rules are learned and dodged quickly, false alarms hurt genuine customers, and analysts and regulators need to know why something was flagged.

## 3. Goals
- Score each transaction for fraud risk in near real time.
- Explain each score in terms an analyst can act on.
- Provide a dashboard with a risk overview, alerts and case handling.
- Support bulk scoring from CSV files.
- Control access by role and record every action.
- Measure model quality honestly, using a time-based split.

## 4. Non-goals (current version)
- Integration with real banks or NPCI.
- Automatically blocking live payments.
- Claiming real-world accuracy (all results are on simulated data).

## 5. Users and roles
| Role | Needs | Can do |
|---|---|---|
| Admin | Manage the system and users | Everything, including the audit log |
| Analyst | Investigate alerts | Score, review, handle cases, download reports |
| Viewer | Monitor | Read-only dashboards |

## 6. User stories
1. As an analyst, I want high-risk transactions shown first, so I can investigate the most dangerous ones.
2. As an analyst, I want to see why a transaction was flagged, so I can justify my decision.
3. As an analyst, I want to upload a CSV and score all rows, so I can review batches quickly.
4. As an analyst, I want to download a case report, so I can share or file it.
5. As an admin, I want an audit log, so I can see who did what and when.
6. As a viewer, I want a read-only overview, so I can monitor without changing anything.

## 7. Functional requirements
| ID | Requirement | Status (build notes, 12 Dec 2026) |
|---|---|---|
| FR-1 | Score a single transaction and return a risk score | Built |
| FR-2 | Classify the risk level (for example safe / suspicious / high) | **[match to code]** |
| FR-3 | Explain each score | **[match to code]** which method |
| FR-4 | Login with admin, analyst and viewer roles | Built |
| FR-5 | Audit log of actions | Built |
| FR-6 | CSV batch scoring | Built |
| FR-7 | Case report download | Built |
| FR-8 | "Risk Overview" dashboard (dark theme, brief's colour palette) | Built |
| FR-9 | Show F1 score and confusion matrix | Built |
| FR-10 | Graph analytics on linked accounts (Neo4j) | Loader written, not yet run |
| FR-11 | AI-written plain-language summaries (Gemini) | Live call not yet run |
| FR-12 | Architecture diagram and API documentation | Built |

## 8. Non-functional requirements
| Area | Requirement | Current state |
|---|---|---|
| Performance | Fast enough for real-time decisions | One-worker load test: 38 req/s, p50 529 ms, p95 700 ms, 0 failures. Needs to be faster for real payments |
| Security | Role-based access (least privilege), audit trail | Roles and audit log built |
| Explainability | Reasons for every flagged transaction | **[match to code]** |
| Testability | Automated and manual checks | 6 backend tests, frontend build, signed-in browser check |
| Portability | One-command local startup | Docker Compose not yet run |
| Documentation | Architecture, API docs, design docs | Architecture diagram and API docs built |

## 9. Success metrics
Measured on simulated data with a time-based split.

| Metric | Value |
|---|---|
| XGBoost PR-AUC | 0.799 |
| Ensemble PR-AUC | 0.795 |
| Ensemble precision | 0.850 |
| Ensemble recall | 0.684 |
| Ensemble F1 | 0.758 |
| Logistic regression PR-AUC (baseline) | 0.605 |
| Fake collect requests caught (weakest case) | 31% |

## 10. Scope and status
**Verified:** 6 backend tests, frontend build, signed-in browser check, load test.

**Not yet run:** Docker Compose, PostgreSQL, Neo4j loader, live Gemini call, AWS deployment. There is no live demo URL yet.

**Demo video:** FinSentra_demo.mp4 (48 s, 1080p). Its dashboard screens are animated recreations, not screen recordings.

## 11. Risks and mitigations
| Risk | Mitigation |
|---|---|
| Simulated data may not reflect real fraud | State it clearly; use a time-based split; design the pipeline so real data can replace it |
| Fake collect requests are only 31% caught | Richer behavioural and device features; graph signals |
| Latency too high for real-time use | More workers or containers, load balancer, model and feature optimisation |
| Unrun infrastructure may hide bugs | Run and verify Docker Compose, PostgreSQL and Neo4j before claiming them |
| Graph model did not help | Kept out of the live score; revisit on real data |

## 12. Future scope
- Real or partner data.
- Drift monitoring and scheduled retraining.
- Analyst feedback loop (confirmed fraud and false alarms flow back into training).
- Graph model on real fraud rings.
- Cloud deployment with a live demo URL.
