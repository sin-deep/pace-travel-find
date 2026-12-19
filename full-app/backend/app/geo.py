"""Worldwide place search through Nominatim (OpenStreetMap)."""
from __future__ import annotations

import math

from .http import fetch_json

REGION_TYPES = {"state", "region", "county", "province", "island", "archipelago", "national_park", "protected_area", "peninsula", "state_district"}


def _radius_from_bbox(bbox: list[str] | None, addresstype: str) -> float:
    """A town needs a small search circle, a state or an island a big one."""
    if bbox and len(bbox) == 4:
        s, n, w, e = (float(x) for x in bbox)
        half_lat = (n - s) * 111 / 2
        half_lng = (e - w) * 111 * math.cos(math.radians((n + s) / 2)) / 2
        r = math.hypot(half_lat, half_lng)
        return round(max(6.0, min(40.0, r)), 1)
    return 35.0 if addresstype in REGION_TYPES else 10.0


def search(q: str, limit: int = 6) -> list[dict]:
    q = q.strip()
    if len(q) < 2:
        return []
    rows = fetch_json(
        "https://nominatim.openstreetmap.org/search",
        {"q": q, "format": "jsonv2", "addressdetails": 1, "limit": limit, "accept-language": "en"},
        ttl=7 * 24 * 3600,
    )
    out = []
    for r in rows:
        addr = r.get("address", {})
        kind = r.get("addresstype") or r.get("type") or "place"
        out.append(
            {
                "name": r.get("name") or r.get("display_name", "").split(",")[0],
                "label": r.get("display_name", ""),
                "lat": float(r["lat"]),
                "lng": float(r["lon"]),
                "country": addr.get("country", ""),
                "country_code": (addr.get("country_code") or "").lower(),
                "kind": kind,
                "radius_km": _radius_from_bbox(r.get("boundingbox"), kind),
            }
        )
    return out


def reverse(lat: float, lng: float) -> dict:
    r = fetch_json("https://nominatim.openstreetmap.org/reverse", {"lat": round(lat, 3), "lon": round(lng, 3), "format": "jsonv2", "zoom": 10, "accept-language": "en"}, ttl=30 * 24 * 3600)
    a = r.get("address", {}) if isinstance(r, dict) else {}
    return {"name": a.get("city") or a.get("town") or a.get("village") or a.get("state") or r.get("name", ""), "state": a.get("state", ""),
            "country": a.get("country", ""), "country_code": (a.get("country_code") or "").lower()}
