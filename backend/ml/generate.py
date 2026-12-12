"""Synthetic UPI data with four fraud typologies and deliberately confusing legitimate behaviour.

Real UPI fraud data is not public, so everything here is simulated and seeded.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from .features import CITIES

SEED, DAYS = 42, 60
START = 1_790_000_000 - (1_790_000_000 + 19_800) % 86_400      # an IST midnight
DATA = Path(__file__).resolve().parents[1] / "data"


def generate(n_users=900, seed=SEED):
    rng = np.random.default_rng(seed)
    cities = list(CITIES)
    accounts, txns = {}, []

    def account(acc, kind, age_days):
        accounts[acc] = {"account": acc, "kind": kind, "created": int(START - age_days * 86_400)}
        return acc

    users = [account(f"user{i:04d}@upi", "user", rng.uniform(100, 2000) if rng.random() < 0.85 else rng.uniform(-40, 60)) for i in range(n_users)]
    merchants = [account(f"shop{i:03d}@upi", "merchant", rng.uniform(5, 1500)) for i in range(120)]
    home = {u: str(rng.choice(cities)) for u in users}
    typical = {u: float(rng.lognormal(5.8, 0.6)) for u in users}
    friends = {u: list(rng.choice(merchants, 6, replace=False)) + list(rng.choice(users, 4, replace=False)) for u in users}
    device = {u: f"dev-{u[:8]}" for u in users}

    def add(ts, payer, payee, amount, city=None, dev=None, channel="pay", fraud="none"):
        txns.append(dict(ts=int(ts), payer=payer, payee=payee, amount=round(float(max(amount, 1)), 2),
                         city=city or home.get(payer, "Delhi"), device=dev or device.get(payer, f"dev-{payer[:8]}"),
                         channel=channel, scenario=fraud, is_fraud=int(fraud != "none")))

    def clock(day, lo=7, hi=24):
        return START + day * 86_400 + rng.uniform(lo, hi) * 3600

    # ---- legitimate life, including things that look odd ----
    for day in range(DAYS):
        for u in users:
            travelling = rng.random() < 0.01
            city = str(rng.choice(cities)) if travelling else home[u]
            if rng.random() < 0.003:
                device[u] = f"dev-{u[:8]}-{day}"                      # bought a new phone
            for _ in range(rng.poisson(1.8)):
                payee = str(rng.choice(friends[u])) if rng.random() < 0.9 else str(rng.choice(merchants + users))
                if payee != u:
                    add(clock(day, 0 if rng.random() < 0.04 else 7), u, payee, typical[u] * rng.lognormal(0, 0.6),
                        city, channel="collect" if rng.random() < 0.04 else "pay")
            if rng.random() < 0.006:                                   # rent, fees, a big purchase
                add(clock(day), u, str(rng.choice(merchants + users)), typical[u] * rng.uniform(8, 40), city)

    # honest collect-and-forward accounts (trip organisers, society treasurers)
    organisers = [account(f"org{i:03d}@upi", "user", rng.uniform(-30, 400)) for i in range(40)]
    for org in organisers:
        for day in rng.choice(np.arange(3, DAYS - 1), 3, replace=False):
            t, share, pot = clock(int(day)), float(rng.lognormal(6.8, 0.8)), 0
            for u in rng.choice(users, int(rng.integers(3, 10)), replace=False):
                add(t + rng.uniform(0, 4) * 3600, str(u), org, share, channel="collect" if rng.random() < 0.5 else "pay")
                pot += share
            add(t + rng.uniform(4, 9) * 3600, org, str(rng.choice(merchants)), pot * rng.uniform(0.8, 1.0))

    # ---- fraud ----
    mule_no = 0

    def mule(day):
        nonlocal mule_no
        if rng.random() < 0.45:                       # a real customer renting out their account
            acc = users[rng.integers(n_users)]
            accounts[acc]["kind"] = "mule"
            return acc
        mule_no += 1
        age = rng.uniform(90, 900) if rng.random() < 0.55 else rng.uniform(0, 60) - day   # some accounts are rented
        acc = account(f"acct{mule_no:04d}@upi", "mule", age)
        for _ in range(rng.poisson(6)):
            add(clock(int(rng.integers(max(day - 3, 0), min(day + 8, DAYS)))), acc,
                str(rng.choice(merchants + users)), rng.lognormal(5.8, 0.8))
        return acc

    for day in range(3, DAYS - 1):
        if day % 4 == 0 or day == 3:
            ring = [mule(day) for _ in range(5)]
            collector = mule(day)
        looted = []
        for _ in range(rng.poisson(1.4)):                               # account takeover
            v, t = str(rng.choice(users)), clock(day, 0, 23)
            dev = f"fraud-dev-{rng.integers(12)}" if rng.random() < 0.6 else device[v]
            city = str(rng.choice(cities)) if rng.random() < 0.4 else home[v]
            for k in range(int(rng.integers(2, 6))):
                m, amt = str(rng.choice(ring)), typical[v] * rng.lognormal(1.3, 0.9)
                add(t + k * rng.uniform(40, 600), v, m, amt, city, dev, fraud="account_takeover")
                looted.append((t + 3600, m, amt))
        for _ in range(rng.poisson(3.0)):                               # social-engineering collect request
            v, m, amt, t = str(rng.choice(users)), str(rng.choice(ring)) if rng.random() < 0.65 else mule(day), 0, clock(day)
            amt = typical[v] * rng.lognormal(0.7, 0.9)
            add(t, v, m, amt, channel="collect" if rng.random() < 0.7 else "pay", fraud="collect_scam")
            looted.append((t + 1800, m, amt))
        if rng.random() < 0.4:                                          # velocity burst
            v, m, t = str(rng.choice(users)), mule(day), clock(day, 0, 23)
            for k in range(int(rng.integers(6, 12))):
                add(t + k * rng.uniform(15, 90), v, m, typical[v] * rng.lognormal(0, 0.7), fraud="velocity_burst")
        for t, m, amt in looted:                                        # layering: mule -> collector
            add(t + rng.uniform(300, 7200), m, collector, amt * rng.uniform(0.85, 0.97),
                dev=device[m] if m in device else f"fraud-dev-{int(m[4:8]) % 12}", fraud="mule_layering")

    # not every fraud gets reported: a few labels are wrong, as in real life
    for t in txns:
        if t["is_fraud"] and rng.random() < 0.04:
            t["is_fraud"], t["scenario"] = 0, "none"

    tx = pd.DataFrame(txns).sort_values("ts", kind="stable").reset_index(drop=True)
    tx.insert(0, "txn_id", [f"T{i:06d}" for i in range(len(tx))])
    return tx, pd.DataFrame(accounts.values())


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    tx, acc = generate()
    tx.to_csv(DATA / "transactions.csv", index=False)
    acc.to_csv(DATA / "accounts.csv", index=False)
    print(f"{len(tx):,} transactions, {len(acc):,} accounts, fraud rate {tx.is_fraud.mean():.2%}")
