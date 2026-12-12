# Interview notes

## 30 seconds
"FinSentra scores UPI payments in real time and tells an investigator why. I built the data simulator, a
past-only feature engine shared by training and serving, XGBoost with SHAP explanations, a FastAPI backend
and a Next.js command centre that traces money across mule accounts."

## Two-minute demo
1. Overview: live payments, India map, riskiest case.
2. Investigate case: score, reasons, money trail, summary, mark "Investigating", add a note.
3. Try a payment: Routine, then Fake collect request, then Account takeover.
4. Model lab: baselines, and where the model fails.

## Resume bullets (use only after you can explain each)
- Built a UPI fraud intelligence platform (FastAPI, Next.js, XGBoost) with 0–100 risk scoring, SHAP explanations and case management.
- Reached 0.80 PR-AUC on a time-split test of simulated payments, against 0.60 for logistic regression.
- Designed one past-only feature engine for both training and live scoring to prevent leakage and train/serve skew.

## Questions you should expect
- **Why not accuracy?** Under 1% is fraud, so predicting "safe" every time looks over 99% accurate.
- **Why synthetic data?** Real data is private. I added confusing honest behaviour and wrong labels so it is not trivial.
- **Did the GNN help?** No. I measured it against an MLP and left it out. The simulated mules are visible without the graph.
- **What would you change for production?** Streaming with Kafka, features in Redis, single sign-on and MFA, drift monitoring, feedback from analyst decisions into retraining.
- **How do you handle false positives?** Two thresholds, human review, and nothing is auto-blocked.

Read `ml/features.py`, `ml/train.py` and `app/main.py` until you can walk through them without notes.
