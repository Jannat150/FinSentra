"""Turns model outputs into a 0-100 score plus plain-language reasons."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from .features import FEATURES

ART = Path(__file__).resolve().parents[1] / "artifacts"
SUSPICIOUS, HIGH = 40, 75

REASONS = {
    "log_amount": lambda f: f"Amount of ₹{np.expm1(f['log_amount']):,.0f} is large",
    "amount_vs_usual": lambda f: f"Amount is {f['amount_vs_usual']:.1f}× this customer's usual payment",
    "txns_last_1h": lambda f: f"{int(f['txns_last_1h'])} other payments in the last hour",
    "txns_last_24h": lambda f: f"{int(f['txns_last_24h'])} payments in the last 24 hours",
    "spend_24h_vs_usual": lambda f: f"24-hour spend is {f['spend_24h_vs_usual']:.0f}× a usual payment",
    "is_new_payee": lambda f: "First ever payment to this account" if f["is_new_payee"] else "Payee has been paid before",
    "is_new_device": lambda f: "Sent from a device never used by this customer" if f["is_new_device"] else "Sent from a known device",
    "km_from_last": lambda f: f"{f['km_from_last']:,.0f} km from the previous payment",
    "travel_speed_kmh": lambda f: f"Location change implies {f['travel_speed_kmh']:,.0f} km/h travel",
    "is_night": lambda f: "Made between midnight and 6 am" if f["is_night"] else "Made during the day",
    "payee_age_days": lambda f: f"Receiving account is {f['payee_age_days']:.0f} days old",
    "payee_senders_24h": lambda f: f"Receiver was paid by {int(f['payee_senders_24h'])} people in 24 hours",
    "payee_passthrough": lambda f: f"Receiver moved on {f['payee_passthrough']:.0%} of money received in 24 hours",
    "accounts_on_device": lambda f: f"Device is shared by {int(f['accounts_on_device'])} accounts",
    "is_collect_request": lambda f: "Paid in response to a collect request" if f["is_collect_request"] else "Customer-initiated payment",
}


def graph_risk(f: dict) -> float:
    """Transparent network rules: fan-in, pass-through and shared devices around a young account."""
    young = f["payee_age_days"] < 45
    fan_in = min(max(f["payee_senders_24h"] - 1, 0) / 5, 1) * (1.0 if young else 0.2)
    passthrough = min(f["payee_passthrough"], 1) * (1.0 if young else 0.2)
    shared = min(max(f["accounts_on_device"] - 1, 0) / 4, 1)
    return float(min(0.45 * fan_in + 0.35 * passthrough + 0.4 * shared, 1))


class Scorer:
    def __init__(self, art: Path = ART):
        self.booster = xgb.Booster()
        self.booster.load_model(art / "xgb.json")
        self.iso = joblib.load(art / "iforest.joblib")
        self.meta = json.loads((art / "meta.json").read_text())

    def parts(self, X: pd.DataFrame):
        p = self.booster.predict(xgb.DMatrix(X[FEATURES]))
        raw = -self.iso["model"].score_samples(X[FEATURES])
        anomaly = np.searchsorted(self.iso["ref"], raw) / len(self.iso["ref"])
        graph = np.array([graph_risk(r) for r in X[FEATURES].to_dict("records")])
        blend = 0.92 * p + 0.04 * anomaly ** 6 + 0.04 * graph
        return p, anomaly, graph, blend

    def to_score(self, blend):
        """Piecewise-linear map so the validation-chosen cut-offs always sit at 40 and 75."""
        lo, hi = self.meta["cut_suspicious"], self.meta["cut_high"]
        return np.round(np.interp(blend, [0, lo, hi, 1], [0, SUSPICIOUS, HIGH, 100])).astype(int)

    @staticmethod
    def band(score: int) -> str:
        return "high" if score >= HIGH else "suspicious" if score >= SUSPICIOUS else "safe"

    def score_one(self, f: dict) -> dict:
        X = pd.DataFrame([f])
        p, anomaly, graph, blend = self.parts(X)
        # exact TreeSHAP contributions, built into XGBoost (last column is the bias term)
        contrib = self.booster.predict(xgb.DMatrix(X[FEATURES]), pred_contribs=True)[0][:-1]
        order = np.argsort(-contrib)
        reasons = [{"feature": FEATURES[i], "text": REASONS[FEATURES[i]](f), "impact": round(float(contrib[i]), 2)}
                   for i in order[:5] if contrib[i] > 0.15]
        score = int(self.to_score(blend)[0])
        return {"score": score, "band": self.band(score), "reasons": reasons,
                "components": {"classifier": round(float(p[0]), 3), "anomaly": round(float(anomaly[0]), 3),
                               "network": round(float(graph[0]), 3)}}
