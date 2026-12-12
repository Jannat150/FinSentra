"""Small, dependency-free auth: PBKDF2 password check and an HMAC-signed, expiring session cookie."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

TTL = 8 * 3600
SECRET = os.getenv("SECRET_KEY", "").encode() or secrets.token_bytes(32)
SALT = secrets.token_bytes(16)
FAILURES: dict[str, list[float]] = {}


def _hash(password: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), SALT, 200_000)


def _users() -> dict[str, bytes]:
    users = {}
    for name in ("admin", "analyst", "viewer"):
        variable = f"{name.upper()}_PASSWORD"
        password = os.getenv(variable)
        if not password:
            raise RuntimeError(f"{variable} must be set in the environment or project .env file")
        users[name] = _hash(password)
    return users


USERS = _users()


def locked(name: str) -> bool:
    FAILURES[name] = [t for t in FAILURES.get(name, []) if time.time() - t < 300]
    return len(FAILURES[name]) >= 5


def check(name: str, password: str) -> str | None:
    if name in USERS and hmac.compare_digest(USERS[name], _hash(password)):
        FAILURES.pop(name, None)
        return name                            # one role per demo user
    if len(FAILURES) < 1000 or name in FAILURES:
        FAILURES.setdefault(name, []).append(time.time())
    return None


def _sign(body: bytes) -> str:
    return hmac.new(SECRET, body, hashlib.sha256).hexdigest()


def make_token(name: str, role: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"name": name, "role": role, "exp": time.time() + TTL}).encode())
    return f"{body.decode()}.{_sign(body)}"


def read_token(token: str) -> dict | None:
    body, _, signature = token.partition(".")
    if not signature or not hmac.compare_digest(_sign(body.encode()).encode(), signature.encode()):
        return None
    data = json.loads(base64.urlsafe_b64decode(body))
    return {"name": data["name"], "role": data["role"]} if data["exp"] > time.time() else None
