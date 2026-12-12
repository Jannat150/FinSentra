"""Features -> time-based split -> baselines, XGBoost, Isolation Forest -> evaluation artifacts."""
import json

import joblib
import matplotlib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES, FeatureEngine
from .generate import DATA, SEED, START, generate
from .scoring import ART, SUSPICIOUS, Scorer

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TRAIN_END, VAL_END = 36, 48   # days


def build_features(tx, acc):
    engine = FeatureEngine(dict(zip(acc.account, acc.created)))
    rows = []
    for t in tx.to_dict("records"):
        rows.append(engine.compute(t))
        engine.update(t)
    return pd.DataFrame(rows)


def evaluate(y, s, cut):
    pred = s >= cut
    tp = int((pred & (y == 1)).sum())
    return {"pr_auc": round(float(average_precision_score(y, s)), 3),
            "roc_auc": round(float(roc_auc_score(y, s)), 3),
            "precision": round(tp / max(int(pred.sum()), 1), 3),
            "recall": round(tp / max(int(y.sum()), 1), 3),
            "f1": round(2 * tp / max(int(pred.sum()) + int(y.sum()), 1), 3),
            "confusion": {"tp": tp, "fp": int((pred & (y == 0)).sum()), "fn": int((~pred & (y == 1)).sum()),
                          "tn": int((~pred & (y == 0)).sum())},
            "false_alarms_per_1000": round(1000 * int((pred & (y == 0)).sum()) / int((y == 0).sum()), 2)}


def cut_for_precision(y, s, target):
    precision, _, thr = precision_recall_curve(y, s)
    ok = np.where(precision[:-1] >= target)[0]
    return float(thr[ok[0]]) if len(ok) else float(thr[-1])


def best_f1_cut(y, s):
    p, r, thr = precision_recall_curve(y, s)
    return float(thr[np.argmax((2 * p * r / (p + r + 1e-9))[:-1])])


def main():
    DATA.mkdir(exist_ok=True)
    ART.mkdir(exist_ok=True)
    tx, acc = generate()
    tx.to_csv(DATA / "transactions.csv", index=False)
    acc.to_csv(DATA / "accounts.csv", index=False)
    X = build_features(tx, acc)
    y = tx.is_fraud.to_numpy()
    day = ((tx.ts - START) // 86_400).to_numpy()
    tr, va, te = day < TRAIN_END, (day >= TRAIN_END) & (day < VAL_END), day >= VAL_END

    booster = xgb.train(
        {"objective": "binary:logistic", "eval_metric": "aucpr", "max_depth": 4, "eta": 0.05,
         "subsample": 0.85, "colsample_bytree": 0.85, "min_child_weight": 4, "lambda": 2.0, "seed": SEED},
        xgb.DMatrix(X[tr], y[tr]), num_boost_round=600,
        evals=[(xgb.DMatrix(X[va], y[va]), "val")], early_stopping_rounds=40, verbose_eval=False)
    booster = booster[: booster.best_iteration + 1]
    booster.save_model(ART / "xgb.json")

    iso = IsolationForest(n_estimators=200, random_state=SEED).fit(X[tr])
    joblib.dump({"model": iso, "ref": np.sort(-iso.score_samples(X[tr]))}, ART / "iforest.joblib", compress=3)
    logreg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(X[tr], y[tr])
    rules = (((X.amount_vs_usual > 5) & (X.is_new_payee == 1)).astype(float)
             + (X.txns_last_1h >= 5) + (X.is_new_device & (X.amount_vs_usual > 3))).to_numpy() / 3

    meta = {"cut_suspicious": 0.5, "cut_high": 0.9}
    (ART / "meta.json").write_text(json.dumps(meta))
    scorer = Scorer()
    blend = scorer.parts(X)[3]
    meta = {"cut_suspicious": best_f1_cut(y[va], blend[va]), "cut_high": cut_for_precision(y[va], blend[va], 0.95)}
    meta["cut_high"] = max(meta["cut_high"], meta["cut_suspicious"] + 0.1)
    (ART / "meta.json").write_text(json.dumps(meta))
    scorer.meta = meta

    models = {
        "Hand-written rules": (rules, 0.3),
        "Isolation Forest (unsupervised)": (-iso.score_samples(X), None),
        "Logistic regression": (logreg.predict_proba(X)[:, 1], None),
        "XGBoost": (booster.predict(xgb.DMatrix(X)), None),
        "FinSentra ensemble": (blend, meta["cut_suspicious"]),
    }
    comparison = [{"model": name, **evaluate(y[te], s[te], cut if cut is not None else best_f1_cut(y[va], s[va]))}
                  for name, (s, cut) in models.items()]

    score = scorer.to_score(blend)
    flagged = score >= SUSPICIOUS
    scenarios = [{"scenario": s, "cases": int(m.sum()), "recall": round(float(flagged[m].mean()), 3)}
                 for s in sorted(set(tx.scenario) - {"none"}) for m in [(te & (tx.scenario == s)).to_numpy()]]
    p, r, _ = precision_recall_curve(y[te], blend[te])
    grid = np.linspace(0, 1, 51)     # evenly spaced in recall: best precision reachable at each level
    gain = booster.get_score(importance_type="gain")
    total = sum(gain.values())
    ist_hour = ((tx.ts + 19_800) % 86_400) // 3600
    metrics = {
        "data": {"transactions": len(tx), "accounts": len(acc), "fraud_rate": round(float(y.mean()), 4),
                 "train": int(tr.sum()), "validation": int(va.sum()), "test": int(te.sum())},
        "comparison": comparison, "scenarios": scenarios,
        "pr_curve": [{"recall": round(float(g), 2), "precision": round(float(p[r >= g].max()), 3)} for g in grid],
        "importance": sorted([{"feature": k, "share": round(v / total, 3)} for k, v in gain.items()],
                             key=lambda d: -d["share"])[:10],
        "fraud_by_hour": [{"hour": int(h), "rate": round(float(g.mean()) * 100, 2)}
                          for h, g in tx.is_fraud.groupby(ist_hour)],
    }
    (ART / "metrics.json").write_text(json.dumps(metrics, indent=1))

    out = pd.concat([tx, X], axis=1)
    out["score"] = score
    out[te].to_csv(DATA / "scored_test.csv", index=False)

    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    for label, name in [(0, "legitimate"), (1, "fraud")]:
        ax[0].hist(X.log_amount[y == label], bins=50, density=True, alpha=0.6, label=name)
        ax[1].hist(np.minimum(X.payee_age_days[y == label], 1000), bins=40, density=True, alpha=0.6, label=name)
    ax[0].set_title("log(amount)")
    ax[1].set_title("Receiver account age (days)")
    ax[0].legend()
    ax[2].bar([d["hour"] for d in metrics["fraud_by_hour"]], [d["rate"] for d in metrics["fraud_by_hour"]])
    ax[2].set_title("Fraud rate by hour, IST (%)")
    fig.tight_layout()
    docs_dir = ART.parents[1] / "docs"
    fig.savefig((docs_dir if docs_dir.is_dir() else ART) / "eda.png", dpi=130)
    print(pd.DataFrame(comparison).drop(columns="confusion").to_string(index=False))
    print("ensemble confusion matrix:", comparison[-1]["confusion"])
    print(pd.DataFrame(scenarios).to_string(index=False))


if __name__ == "__main__":
    main()
