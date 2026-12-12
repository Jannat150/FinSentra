"""One stateful feature engine, used by BOTH training and live scoring (no train/serve skew).

`compute` only looks at what happened before the transaction; `update` is called afterwards,
so no feature can leak information from the future.
"""
from collections import defaultdict, deque
from math import asin, cos, log1p, radians, sin, sqrt

CITIES = {
    "Delhi": (28.61, 77.21), "Mumbai": (19.08, 72.88), "Bengaluru": (12.97, 77.59),
    "Chennai": (13.08, 80.27), "Kolkata": (22.57, 88.36), "Jalandhar": (31.33, 75.58),
    "Pune": (18.52, 73.86), "Hyderabad": (17.39, 78.49), "Jaipur": (26.91, 75.79),
    "Guwahati": (26.14, 91.74),
}

FEATURES = [
    "log_amount", "amount_vs_usual", "txns_last_1h", "txns_last_24h", "spend_24h_vs_usual",
    "is_new_payee", "is_new_device", "km_from_last", "travel_speed_kmh", "is_night",
    "payee_age_days", "payee_senders_24h", "payee_passthrough", "accounts_on_device",
    "is_collect_request",
]
DAY, HOUR = 86_400, 3_600


def km(a: str, b: str) -> float:
    (la1, lo1), (la2, lo2) = CITIES[a], CITIES[b]
    h = sin(radians(la2 - la1) / 2) ** 2 + cos(radians(la1)) * cos(radians(la2)) * sin(radians(lo2 - lo1) / 2) ** 2
    return 12742 * asin(sqrt(h))


class FeatureEngine:
    def __init__(self, account_created: dict[str, int]):
        self.created = account_created                 # account -> epoch seconds
        self.recent = defaultdict(deque)               # payer -> (ts, amount), last 24h
        self.amount_sum = defaultdict(float)
        self.amount_n = defaultdict(int)
        self.payees = defaultdict(set)
        self.devices = defaultdict(set)
        self.last_seen = {}                            # payer -> (ts, city)
        self.device_users = defaultdict(set)
        self.inflow = defaultdict(deque)               # account -> (ts, amount, sender)
        self.outflow = defaultdict(deque)              # account -> (ts, amount)

    @staticmethod
    def _trim(q: deque, now: int):
        while q and now - q[0][0] > DAY:
            q.popleft()

    def usual_amount(self, payer: str) -> float:
        n = self.amount_n.get(payer, 0)
        return self.amount_sum[payer] / n if n else 500.0

    def compute(self, t: dict) -> dict:
        now, payer, payee, amt = t["ts"], t["payer"], t["payee"], float(t["amount"])
        recent, inflow, outflow = ([x for x in d.get(k, ()) if now - x[0] <= DAY]
                                   for d, k in ((self.recent, payer), (self.inflow, payee), (self.outflow, payee)))
        usual = self.usual_amount(payer)
        last = self.last_seen.get(payer)
        dist = km(last[1], t["city"]) if last else 0.0
        speed = dist / max((now - last[0]) / HOUR, 0.05) if last else 0.0
        money_in = sum(x[1] for x in inflow)
        hour = ((now + 19_800) % DAY) // HOUR        # IST
        return {
            "log_amount": log1p(amt),
            "amount_vs_usual": amt / max(usual, 50),
            "txns_last_1h": sum(1 for ts, _ in recent if now - ts <= HOUR),
            "txns_last_24h": len(recent),
            "spend_24h_vs_usual": (sum(a for _, a in recent) + amt) / max(usual, 50),
            "is_new_payee": int(payee not in self.payees.get(payer, ())),
            "is_new_device": int(bool(self.devices.get(payer)) and t["device"] not in self.devices[payer]),
            "km_from_last": dist,
            "travel_speed_kmh": min(speed, 5000),
            "is_night": int(hour < 6),
            "payee_age_days": max((now - self.created.get(payee, now)) / DAY, 0),
            "payee_senders_24h": len({x[2] for x in inflow} | {payer}),
            "payee_passthrough": min(sum(a for _, a in outflow) / money_in, 2.0) if money_in else 0.0,
            "accounts_on_device": len(set(self.device_users.get(t["device"], ())) | {payer}),
            "is_collect_request": int(t["channel"] == "collect"),
        }

    def update(self, t: dict):
        now, payer, payee, amt = t["ts"], t["payer"], t["payee"], float(t["amount"])
        for q in (self.recent[payer], self.inflow[payee], self.outflow[payer]):
            self._trim(q, now)
        self.recent[payer].append((now, amt))
        self.amount_sum[payer] += amt
        self.amount_n[payer] += 1
        self.payees[payer].add(payee)
        self.devices[payer].add(t["device"])
        self.device_users[t["device"]].add(payer)
        self.last_seen[payer] = (now, t["city"])
        self.inflow[payee].append((now, amt, payer))
        self.outflow[payer].append((now, amt))
