import os

os.environ["REPLAY_SECONDS"] = "0"
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ.pop("GEMINI_API_KEY", None)
for _role in ("ADMIN", "ANALYST", "VIEWER"):
    os.environ[f"{_role}_PASSWORD"] = f"test-{_role.lower()}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import S, app, step  # noqa: E402
from ml.features import FeatureEngine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        sign_in(c, "analyst")
        yield c


def sign_in(c, who):
    assert c.post("/api/login", json={"username": who, "password": f"test-{who}"}).status_code == 200


def test_features_use_only_the_past():
    e = FeatureEngine({"b": 0})
    t = dict(ts=100_000, payer="a", payee="b", amount=900, city="Delhi", device="d", channel="pay")
    first = e.compute(t)
    assert first["is_new_payee"] == 1 and first["txns_last_24h"] == 0
    e.update(t)
    assert e.compute({**t, "ts": 100_060})["is_new_payee"] == 0


def test_risky_scores_higher_than_routine(client):
    routine = client.post("/api/simulate", json={"amount": 200}).json()
    attack = client.post("/api/simulate", json={"amount": 45000, "payee": "flagged", "new_device": True,
                                                "city": "Guwahati", "hour": 2, "rapid": 4}).json()
    assert routine["band"] == "safe"
    assert attack["score"] >= 75 and attack["reasons"]


def test_case_workflow_and_replay(client):
    a = client.get("/api/alerts").json()[0]
    r = client.patch(f"/api/alerts/{a['txn_id']}", json={"status": "investigating", "note": "called customer"})
    assert r.json()["status"] == "investigating" and r.json()["notes"]
    assert "Suggested next steps" in client.post(f"/api/alerts/{a['txn_id']}/summary").json()["text"]
    before = S["cursor"]
    step()
    assert S["cursor"] == before + 1
    assert client.get("/api/overview").json()["spotlight"]["network"]["edges"]


def test_bad_input_rejected(client):
    assert client.post("/api/simulate", json={"amount": -1}).status_code == 422
    assert client.patch("/api/alerts/nope", json={"status": "open"}).status_code == 404


def test_model_label_uses_current_brand(client):
    models = client.get("/api/model").json()["comparison"]
    assert models[-1]["model"] == "FinSentra ensemble"


PAY = dict(payer="user0007@upi", payee="stranger@upi", amount=900, city="Delhi", device="x1")


def test_scoring_is_read_only_and_batch_works(client):
    seen = len(S["engine"].payees["user0007@upi"])
    first = client.post("/api/score", json=PAY).json()
    assert client.post("/api/score", json=PAY).json()["score"] == first["score"]
    batch = client.post("/api/score/batch", json={"rows": [PAY] * 3}).json()
    assert len(batch["rows"]) == 3
    assert len(S["engine"].payees["user0007@upi"]) == seen
    assert client.post("/api/score", json={**PAY, "city": "Atlantis"}).status_code == 422
    assert client.post("/api/score/batch", json={"rows": [PAY] * 501}).status_code == 422


def test_roles_and_audit(client):
    txn = client.get("/api/alerts").json()[0]["txn_id"]
    assert client.get("/api/audit").status_code == 403
    assert "Evidence" in client.get(f"/api/alerts/{txn}/report").text
    sign_in(client, "viewer")
    assert client.patch(f"/api/alerts/{txn}", json={"status": "false_alarm"}).status_code == 403
    sign_in(client, "admin")
    assert any(r["action"] == "denied" for r in client.get("/api/audit").json())
    client.cookies.clear()
    assert client.get("/api/overview").status_code == 401
    client.cookies.set("session", "forged.token")
    assert client.get("/api/overview").status_code == 401
    assert client.post("/api/login", json={"username": "admin", "password": "nope"}).status_code == 401
    sign_in(client, "analyst")
