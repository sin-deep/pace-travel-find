"""SQLite storage: users (scrypt-hashed passwords, per-user settings) and per-user trips."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.getenv("TRIPS_DB", Path(__file__).resolve().parent.parent / "trips.db"))
SECRET_FILE = DB_PATH.with_suffix(".secret")
TOKEN_TTL = 14 * 24 * 3600
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    pass


@contextmanager
def _conn():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            salt TEXT NOT NULL, pw_hash TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS trips (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, title TEXT NOT NULL,
            created_at TEXT NOT NULL, payload TEXT NOT NULL);
        """
    )
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- passwords and tokens (standard library only) ----------
def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def _secret() -> bytes:
    env = os.getenv("SECRET_KEY")
    if env:
        return env.encode()
    if not SECRET_FILE.exists():
        SECRET_FILE.write_text(secrets.token_hex(32))
    return SECRET_FILE.read_text().strip().encode()


def make_token(user_id: int) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"uid": user_id, "exp": int(time.time()) + TOKEN_TTL}).encode()).decode().rstrip("=")
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_token(token: str) -> int | None:
    try:
        body, sig = token.split(".", 1)
        good = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return int(data["uid"]) if data["exp"] > time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


# ---------- users ----------
def _public(row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"], "settings": json.loads(row["settings"])}


def signup(name: str, email: str, password: str) -> dict:
    name, email = name.strip(), email.strip().lower()
    if not name:
        raise AuthError("Enter your name.")
    if not EMAIL_RE.match(email):
        raise AuthError("Enter a valid email address.")
    if len(password) < 8:
        raise AuthError("Use a password with at least 8 characters.")
    salt = secrets.token_bytes(16)
    with _conn() as c:
        if c.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise AuthError("An account with this email already exists. Log in instead.")
        cur = c.execute("INSERT INTO users (email, name, salt, pw_hash, created_at) VALUES (?, ?, ?, ?, ?)", (email, name, salt.hex(), _hash(password, salt), _now()))
        row = c.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _public(row)


_attempts: dict[str, list[float]] = {}


def login(email: str, password: str) -> dict:
    email = email.strip().lower()
    recent = [t for t in _attempts.get(email, []) if t > time.time() - 60]
    if len(recent) >= 8:
        raise AuthError("Too many attempts. Wait a minute and try again.")
    _attempts[email] = recent + [time.time()]
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not hmac.compare_digest(_hash(password, bytes.fromhex(row["salt"])), row["pw_hash"]):
        raise AuthError("Email or password is incorrect.")
    _attempts.pop(email, None)
    return _public(row)


def get_user(user_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _public(row) if row else None


def save_settings(user_id: int, settings: dict) -> dict:
    with _conn() as c:
        c.execute("UPDATE users SET settings = ? WHERE id = ?", (json.dumps(settings), user_id))
    return settings


# ---------- trips (always scoped to a user) ----------
def save_trip(user_id: int, title: str, payload: dict) -> int:
    with _conn() as c:
        cur = c.execute("INSERT INTO trips (user_id, title, created_at, payload) VALUES (?, ?, ?, ?)", (user_id, title, _now(), json.dumps(payload)))
        return int(cur.lastrowid)


def list_trips(user_id: int) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT id, title, created_at FROM trips WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def get_trip(user_id: int, trip_id: int) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM trips WHERE id = ? AND user_id = ?", (trip_id, user_id)).fetchone()
        if not r:
            return None
        return {"id": r["id"], "title": r["title"], "created_at": r["created_at"], "itinerary": json.loads(r["payload"])}


def delete_trip(user_id: int, trip_id: int) -> bool:
    with _conn() as c:
        return c.execute("DELETE FROM trips WHERE id = ? AND user_id = ?", (trip_id, user_id)).rowcount > 0
