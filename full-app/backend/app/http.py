"""One place for every call to the outside world.

- Responses are cached in SQLite so we stay polite to free public APIs.
- Nominatim asks for at most one request per second and a real User-Agent.
- FIXTURE_MODE=1 answers from app/fixtures.py instead of the network, so the whole app
  can be developed and demoed offline. Fixture answers are flagged as demo data.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

CACHE_PATH = Path(os.getenv("CACHE_DB", Path(__file__).resolve().parent.parent / "cache.db"))
USER_AGENT = os.getenv("HTTP_USER_AGENT", "PaceTravelPlanner/0.2 (student project; set HTTP_USER_AGENT with your email)")
MIN_INTERVAL = {"nominatim.openstreetmap.org": 1.1}
OVERPASS_MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

_lock = threading.Lock()
_last_call: dict[str, float] = {}


class UpstreamError(Exception):
    """A public data source did not answer. The message is safe to show to the user."""


def fixture_mode() -> bool:
    return os.getenv("FIXTURE_MODE") == "1"


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(CACHE_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL)")
    return con


def _cache_get(key: str):
    try:
        con = _db()
        try:
            row = con.execute("SELECT value, expires FROM cache WHERE key = ?", (key,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return None
    if row and row[1] > time.time():
        return json.loads(row[0])
    return None


def _cache_put(key: str, value, ttl: int) -> None:
    try:
        con = _db()
        try:
            con.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?)", (key, json.dumps(value), time.time() + ttl))
            con.commit()
        finally:
            con.close()
    except sqlite3.Error:
        pass


def _throttle(host: str) -> None:
    gap = MIN_INTERVAL.get(host)
    if not gap:
        return
    with _lock:
        wait = _last_call.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.time()


def fetch_json(url: str, params: dict | None = None, data: dict | None = None, ttl: int = 3600):
    """GET (or POST when `data` is given) and return parsed JSON. Raises UpstreamError."""
    if fixture_mode():
        from . import fixtures

        return fixtures.route(url, params or {}, data or {})
    key = hashlib.sha1(json.dumps([url, params, data], sort_keys=True).encode()).hexdigest()
    hit = _cache_get(key)
    if hit is not None:
        return hit
    host = urlparse(url).netloc
    _throttle(host)
    try:
        with httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as c:
            r = c.post(url, data=data) if data is not None else c.get(url, params=params)
            r.raise_for_status()
            out = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise UpstreamError(f"{host} did not answer ({type(e).__name__}).") from e
    _cache_put(key, out, ttl)
    return out


def overpass(query: str, ttl: int = 6 * 3600) -> list[dict]:
    """Run an Overpass QL query, trying mirrors in turn. Returns the `elements` list."""
    if fixture_mode():
        from . import fixtures

        return fixtures.route(OVERPASS_MIRRORS[0], {}, {"data": query})["elements"]
    last: Exception | None = None
    for url in OVERPASS_MIRRORS:
        try:
            return fetch_json(url, data={"data": query}, ttl=ttl).get("elements", [])
        except UpstreamError as e:
            last = e
    raise UpstreamError("The map data service (OpenStreetMap Overpass) is busy or unreachable. Try again in a minute.") from last
