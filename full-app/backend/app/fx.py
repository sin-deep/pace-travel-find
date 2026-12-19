"""Exchange rates: INR per one unit of a currency. Live from Frankfurter, static fallback."""
from __future__ import annotations

from .http import UpstreamError, fetch_json, fixture_mode

FALLBACK = {"USD": 85.0, "EUR": 92.0, "GBP": 108.0, "JPY": 0.57, "AUD": 55.0, "CAD": 62.0, "SGD": 64.0, "AED": 23.0, "THB": 2.4, "CHF": 96.0, "INR": 1.0}
CODES = ["EUR", "GBP", "JPY", "AUD", "CAD", "SGD", "AED", "THB", "CHF"]


def inr_per_unit() -> tuple[dict[str, float], bool]:
    """Returns (rates, live). `live` is False when the fallback table is used."""
    if fixture_mode():
        return dict(FALLBACK), False
    try:
        d = fetch_json("https://api.frankfurter.app/latest", {"from": "USD", "to": ",".join(["INR"] + CODES)}, ttl=6 * 3600)
        usd_inr = float(d["rates"]["INR"])
        out = {"USD": usd_inr, "INR": 1.0}
        for c in CODES:
            if c in d["rates"] and d["rates"][c]:
                out[c] = usd_inr / float(d["rates"][c])
        return {**FALLBACK, **out}, True
    except (UpstreamError, KeyError, ValueError, TypeError):
        return dict(FALLBACK), False


def usd_inr() -> float:
    return inr_per_unit()[0]["USD"]


def to_inr(code: str, amount: float) -> float | None:
    rate = inr_per_unit()[0].get(code.upper())
    return None if rate is None else amount * rate
