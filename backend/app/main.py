import copy
import json
import os
import threading
import time
from collections import Counter
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

from ml.features import CITIES, FEATURES, FeatureEngine
from ml.generate import DATA
from ml.scoring import ART, Scorer

from . import auth
from .assistant import summarise
from .db import Alert, AuditLog, Base, Session, audit, engine

S: dict = {}
LOCK = threading.Lock()
REPLAY_SECONDS = float(os.getenv("REPLAY_SECONDS", "1.5"))


def to_alert(row: dict, result: dict) -> Alert:
    return Alert(**{k: row[k] for k in ("txn_id", "ts", "payer", "payee", "amount", "city", "channel")},
                 score=result["score"], band=result["band"], reasons=result["reasons"],
                 components=result["components"], status="open", notes=[])


def ingest(row: dict):
    """Score one transaction with what is known right now, then learn from it."""
    f = S["engine"].compute(row)
    res = S["scorer"].score_one(f)
    S["engine"].update(row)
    S["feed"].append({**{k: row[k] for k in ("txn_id", "ts", "payer", "payee", "amount", "city")},
                      "score": res["score"], "band": res["band"]})
    S["edges"].append((row["payer"], row["payee"], row["amount"], res["score"]))
    S["log"].append((row["ts"], row["payer"], row["city"], res["score"]))
    S["bands"][res["band"]] += 1
    if res["band"] != "safe":
        with Session() as db:
            db.merge(to_alert(row, res))
            db.commit()


def step():
    with LOCK:
        if S["cursor"] < len(S["stream"]):
            ingest(S["stream"][S["cursor"]])
            S["cursor"] += 1


def load(history_share=0.75):
    Alert.__table__.drop(engine, checkfirst=True)   # demo cases are rebuilt on start; the audit log is kept
    Base.metadata.create_all(engine)
    tx = pd.read_csv(DATA / "transactions.csv")
    acc = pd.read_csv(DATA / "accounts.csv")
    test = pd.read_csv(DATA / "scored_test.csv")
    split = int(len(test) * history_share)
    S.update(scorer=Scorer(), engine=FeatureEngine(dict(zip(acc.account, acc.created))),
             feed=[], edges=[], log=[], bands=Counter(), cursor=0, accounts=acc,
             stream=test.iloc[split:][list(tx.columns)].to_dict("records"))
    for row in tx[tx.txn_id < test.txn_id.iloc[0]].to_dict("records"):
        S["engine"].update(row)
    for row in test.iloc[:split].to_dict("records"):
        S["engine"].update(row)
    # history was already scored in batch; only flagged rows need explanations
    history = test.iloc[:split]
    bands = history.score.map(S["scorer"].band)
    S["bands"].update(bands)
    S["edges"] = list(zip(history.payer, history.payee, history.amount, history.score))
    S["log"] = list(zip(history.ts, history.payer, history.city, history.score))
    S["feed"] = [{**{k: r[k] for k in ("txn_id", "ts", "payer", "payee", "amount", "city", "score")},
                  "band": S["scorer"].band(r["score"])} for r in history.tail(40).to_dict("records")]
    with Session() as db:
        for r in history[bands != "safe"].to_dict("records"):
            db.add(to_alert(r, S["scorer"].score_one({k: r[k] for k in FEATURES})))
        db.commit()


@asynccontextmanager
async def lifespan(_app):
    load()
    stop = threading.Event()

    def replay():
        while not stop.wait(REPLAY_SECONDS):
            step()

    if REPLAY_SECONDS > 0:
        threading.Thread(target=replay, daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="FinSentra API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
                   allow_methods=["*"], allow_headers=["*"])

PUBLIC = {"/api/login", "/api/health"}


@app.middleware("http")
async def require_session(request: Request, call_next):
    """Every /api route needs a signed session cookie unless listed in PUBLIC."""
    path = request.url.path
    if path.startswith("/api/") and path not in PUBLIC and request.method != "OPTIONS":
        request.state.user = auth.read_token(request.cookies.get("session", ""))
        if not request.state.user:
            return JSONResponse({"detail": "Sign in first"}, status_code=401)
    return await call_next(request)


def allow(request: Request, *roles: str) -> str:
    user = request.state.user
    if user["role"] not in roles:
        audit(user["name"], "denied", request.url.path)
        raise HTTPException(403, "Your role cannot do this")
    return user["name"]


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


@app.post("/api/login")
def login(body: Login, response: Response):
    if auth.locked(body.username):
        raise HTTPException(429, "Too many failed attempts. Wait five minutes.")
    role = auth.check(body.username, body.password)
    if not role:
        audit(body.username, "login_failed")
        raise HTTPException(401, "Wrong username or password")
    response.set_cookie("session", auth.make_token(body.username, role), max_age=auth.TTL, httponly=True,
                        samesite="strict", secure=os.getenv("COOKIE_SECURE") == "1")
    audit(body.username, "login")
    return {"name": body.username, "role": role}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    audit(request.state.user["name"], "logout")
    response.delete_cookie("session")
    return {"ok": True}


@app.get("/api/me")
def me(request: Request):
    return request.state.user


@app.get("/api/health")
def health():
    return {"status": "ok", "model_loaded": "scorer" in S}


@app.get("/api/audit")
def audit_log(request: Request):
    allow(request, "admin")
    with Session() as db:
        rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200)
        return [{c.name: getattr(r, c.name) for c in AuditLog.__table__.columns} for r in rows]


class Payment(BaseModel):
    payer: str = Field(min_length=3, max_length=64, pattern=r"^[\w.@-]+$")
    payee: str = Field(min_length=3, max_length=64, pattern=r"^[\w.@-]+$")
    amount: float = Field(gt=0, le=1_000_000)
    city: str
    device: str = Field(min_length=1, max_length=64)
    channel: Literal["pay", "collect"] = "pay"
    ts: int | None = Field(None, ge=1_500_000_000, le=4_000_000_000)


class Batch(BaseModel):
    rows: list[Payment] = Field(min_length=1, max_length=500)


def prepare(p: Payment, now: int) -> dict:
    if p.city not in CITIES:
        raise HTTPException(422, f"Unknown city: {p.city}")
    return {**p.model_dump(), "ts": p.ts or now}


def now_in_replay() -> int:
    return int(S["log"][-1][0]) + 60


@app.post("/api/score")
def score(p: Payment):
    """Score one payment against current history. Read-only: history is not changed."""
    row = prepare(p, now_in_replay())
    with LOCK:
        f = S["engine"].compute(row)
    return S["scorer"].score_one(f)


@app.post("/api/score/batch")
def score_batch(body: Batch, request: Request):
    """Score up to 500 payments in time order, so earlier rows count as history for later ones."""
    now = now_in_replay()
    rows = sorted((prepare(p, now) for p in body.rows), key=lambda r: r["ts"])
    started = time.perf_counter()
    with LOCK:
        sandbox = copy.deepcopy(S["engine"])
    out = []
    for row in rows:
        f = sandbox.compute(row)
        res = S["scorer"].score_one(f)
        sandbox.update(row)
        out.append({**{k: row[k] for k in ("payer", "payee", "amount")}, "score": res["score"], "band": res["band"],
                    "reason": res["reasons"][0]["text"] if res["reasons"] else ""})
    audit(request.state.user["name"], "batch_score", detail=f"{len(out)} rows")
    return {"rows": out, "milliseconds": round((time.perf_counter() - started) * 1000)}


def network(focus: str, limit=28) -> dict:
    """Two-hop money-flow neighbourhood around an account, riskiest links first."""
    edges = list(S["edges"])
    links: dict = {}

    def add(e):
        a = links.setdefault((e[0], e[1]), {"source": e[0], "target": e[1], "amount": 0.0, "count": 0, "score": 0})
        a["amount"] += float(e[2])
        a["count"] += 1
        a["score"] = max(a["score"], int(e[3]))

    near = {focus}
    for _ in range(2):
        hop = [e for e in edges if (e[0] in near or e[1] in near) and (e[3] >= 40 or focus in e[:2])]
        near |= {x for e in hop for x in e[:2]}
    for e in edges:
        if e[0] in near and e[1] in near and (e[3] >= 40 or focus in e[:2]):
            add(e)
    top = sorted(links.values(), key=lambda x: (-x["score"], -x["amount"]))[:limit]
    ids = {focus} | {x for e in top for x in (e["source"], e["target"])}
    nodes = [{"id": i, "focus": i == focus,
              "risk": max([e["score"] for e in top if i == e["target"]], default=0)} for i in ids]
    return {"nodes": nodes, "edges": top}


def dashboard_stats() -> dict:
    """Daily series and breakdowns, all derived from the payments scored so far."""
    log = pd.DataFrame(list(S["log"]), columns=["ts", "payer", "city", "score"])
    log["day"] = (log.ts + 19_800) // 86_400
    log["high"] = log.score >= 75
    log["flag"] = log.score >= 40
    daily = log.groupby("day").agg(scored=("score", "size"), flagged=("flag", "sum"), high=("high", "sum"),
                                   avg=("score", "mean"))
    full = daily[daily.scored >= daily.scored.median() * 0.5]      # ignore a barely started day
    cities = log.groupby("city").agg(payments=("score", "size"), flagged=("flag", "sum"), high=("high", "sum"))
    worst = log.groupby("payer").score.max()
    return {
        "daily": [{"day": time.strftime("%d %b", time.gmtime(d * 86_400)), "scored": int(r.scored),
                   "flagged": int(r.flagged), "high": int(r.high), "avg": round(float(r.avg), 2)}
                  for d, r in full.iterrows()],
        "avg_score": round(float(log.score.mean()), 1),
        "cities": sorted([{"city": c, "lat": CITIES[c][0], "lon": CITIES[c][1], "payments": int(r.payments),
                           "flagged": int(r.flagged), "high": int(r.high),
                           "rate": round(float(r.flagged / r.payments) * 100, 2)} for c, r in cities.iterrows()],
                         key=lambda c: -c["rate"]),
        "customers": {"total": len(worst), "high": int((worst >= 75).sum()),
                      "suspicious": int(((worst >= 40) & (worst < 75)).sum()), "safe": int((worst < 40).sum())},
    }


@app.get("/api/overview")
def overview():
    with Session() as db:
        alerts = db.query(Alert).all()
    top = max((a for a in alerts if a.status == "open"), key=lambda a: (a.score, a.amount), default=None)
    receivers = Counter(a.payee for a in alerts)
    signals = Counter(a.reasons[0]["feature"] for a in alerts if a.reasons)
    model = json.loads((ART / "metrics.json").read_text())["comparison"][-1]
    stats = dashboard_stats()
    latest = max(S["log"], key=lambda r: r[0])[0]
    today = sum(1 for r in S["log"] if (r[0] + 19_800) // 86_400 == (latest + 19_800) // 86_400)
    return {**stats, "today": today,
            "high_open": sum(a.band == "high" and a.status in ("open", "investigating") for a in alerts),
            "flagged_value": sum(a.amount for a in alerts if a.status != "false_alarm"),
            "scored": sum(S["bands"].values()), "bands": S["bands"],
            "alerts": len(alerts), "open_alerts": sum(a.status == "open" for a in alerts),
            "statuses": Counter(a.status for a in alerts),
            "value_at_risk": sum(a.amount for a in alerts if a.band == "high" and a.status != "false_alarm"),
            "recent": [a.as_dict() for a in sorted(alerts, key=lambda a: -a.ts)[:6]],
            "receivers": [{"name": k, "count": v} for k, v in receivers.most_common(7)],
            "signals": [{"name": k, "count": v} for k, v in signals.most_common(5)],
            "feed": S["feed"][-6:][::-1], "remaining": len(S["stream"]) - S["cursor"], "model": model,
            "spotlight": {"alert": top.as_dict(), "network": network(top.payee, 14)} if top else None}


@app.get("/api/transactions")
def transactions():
    return S["feed"][-40:][::-1]


@app.get("/api/alerts")
def alerts(band: str | None = None, status: str | None = None, search: str | None = None, limit: int = 100):
    with Session() as db:
        q = db.query(Alert)
        if search:
            like = search.strip()
            q = q.filter(Alert.payer.contains(like, autoescape=True) | Alert.payee.contains(like, autoescape=True)
                         | Alert.txn_id.contains(like, autoescape=True))
        if band:
            q = q.filter(Alert.band == band)
        if status:
            q = q.filter(Alert.status == status)
        return [a.as_dict() for a in q.order_by(Alert.score.desc(), Alert.ts.desc()).limit(min(limit, 500))]


def find(db, txn_id) -> Alert:
    a = db.get(Alert, txn_id)
    if not a:
        raise HTTPException(404, "Alert not found")
    return a


@app.get("/api/alerts/{txn_id}")
def alert(txn_id: str):
    with Session() as db:
        a = find(db, txn_id).as_dict()
    recent = [{"target": e[1], "amount": e[2], "score": int(e[3])} for e in S["edges"] if e[0] == a["payer"]][-15:]
    return {**a, "network": network(a["payee"]), "history": recent}


class CaseUpdate(BaseModel):
    status: Literal["open", "investigating", "confirmed_fraud", "false_alarm"] | None = None
    note: str | None = Field(None, max_length=1000)


@app.patch("/api/alerts/{txn_id}")
def update_case(txn_id: str, body: CaseUpdate, request: Request):
    who = allow(request, "analyst", "admin")
    with Session() as db:
        a = find(db, txn_id)
        if body.status:
            a.status = body.status
        if body.note and body.note.strip():
            a.notes = [*a.notes, {"at": int(time.time()), "text": body.note.strip()}]
        db.commit()
        out = a.as_dict()
    audit(who, "case_update", txn_id, f"status={body.status or '-'}{', note added' if body.note else ''}")
    return out


@app.post("/api/alerts/{txn_id}/summary")
def summary(txn_id: str, request: Request):
    audit(allow(request, "analyst", "admin"), "summary", txn_id)
    with Session() as db:
        a = find(db, txn_id).as_dict()
    return summarise(a, network(a["payee"]))


@app.get("/api/alerts/{txn_id}/report", response_class=PlainTextResponse)
def report(txn_id: str, request: Request):
    with Session() as db:
        a = find(db, txn_id).as_dict()
    net = network(a["payee"])
    lines = [f"# FinSentra investigation report: {txn_id}", "",
             "Simulated data. A risk score is a reason to check, not proof of fraud.", "",
             f"- Time: {time.strftime('%d %b %Y %H:%M', time.gmtime(a['ts'] + 19_800))} IST",
             f"- Payment: INR {a['amount']:,.2f} from {a['payer']} to {a['payee']} ({a['city']}, {a['channel']})",
             f"- Risk score: {a['score']}/100 ({a['band']})", f"- Case status: {a['status']}", "", "## Evidence"]
    lines += [f"- {r['text']} (SHAP {r['impact']})" for r in a["reasons"]] or ["- No single strong signal"]
    lines += ["", "## Linked money movement"]
    lines += [f"- {e['source']} -> {e['target']}: INR {e['amount']:,.0f} in {e['count']} payment(s), top score {e['score']}"
              for e in net["edges"][:15]]
    lines += ["", "## Summary", summarise(a, net)["text"], "", "## Analyst notes"]
    lines += [f"- {n['text']}" for n in a["notes"]] or ["- None yet"]
    audit(request.state.user["name"], "report", txn_id)
    return PlainTextResponse("\n".join(lines), headers={"Content-Disposition": f'attachment; filename="report-{a["txn_id"]}.md"'})


class Simulation(BaseModel):
    amount: float = Field(gt=0, le=1_000_000)
    payee: Literal["known", "new_account", "flagged"] = "known"
    city: str = "home"
    new_device: bool = False
    collect: bool = False
    hour: int = Field(14, ge=0, le=23)
    rapid: int = Field(0, ge=0, le=15, description="payments made in the previous few minutes")


@app.post("/api/simulate")
def simulate(s: Simulation):
    with LOCK:
        eng = S["engine"]
        payer = "user0007@upi"
        last_ts, home = eng.last_seen[payer]
        if s.city != "home" and s.city not in CITIES:
            raise HTTPException(422, "Unknown city")
        day = (last_ts + 19_800) // 86_400 + 1
        ts = int(day * 86_400 - 19_800 + s.hour * 3600)
        sandbox = copy.deepcopy(eng)      # never let a what-if change real state
    device = "sim-new-device" if s.new_device else next(iter(sorted(sandbox.devices[payer])))
    city = home if s.city == "home" else s.city
    if s.payee == "known":
        payee = sorted(sandbox.payees[payer])[0]
    elif s.payee == "new_account":
        payee = "sim-new@upi"
        sandbox.created[payee] = ts - 3 * 86_400
    else:
        payee = "sim-mule@upi"
        sandbox.created[payee] = ts - 6 * 86_400
        for i in range(6):
            sandbox.update(dict(ts=ts - 7200 + i * 60, payer=f"victim{i}", payee=payee, amount=4000, city=home, device=f"v{i}"))
        sandbox.update(dict(ts=ts - 900, payer=payee, payee="collector", amount=21000, city=home, device="m"))
    usual = sandbox.usual_amount(payer)
    for i in range(s.rapid):
        sandbox.update(dict(ts=ts - 600 + i * 30, payer=payer, payee=payee, amount=usual, city=city, device=device))
    f = sandbox.compute(dict(ts=ts, payer=payer, payee=payee, amount=s.amount, city=city, device=device,
                             channel="collect" if s.collect else "pay"))
    return {**S["scorer"].score_one(f), "usual_amount": round(usual), "home_city": home}


@app.get("/api/model")
def model():
    m = json.loads((ART / "metrics.json").read_text())
    for row in m.get("comparison", []):
        if row.get("model") == "FraudLens ensemble":
            row["model"] = "FinSentra ensemble"
    gnn = ART / "gnn.json"
    return {**m, "gnn": json.loads(gnn.read_text()) if gnn.exists() else None}
