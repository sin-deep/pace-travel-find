"""Where plannable places come from: OpenStreetMap first, the built-in sample dataset as a fallback."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from . import osm
from .http import UpstreamError, fixture_mode
from .models import WEEKDAYS, Destination, Place

DATA = Path(__file__).resolve().parent.parent / "data" / "places.json"
CITY_CENTER = {"Kolkata": (22.5726, 88.3639), "Jaipur": (26.9124, 75.7873)}


class NoPlaces(Exception):
    pass


def _mins(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def _to_place(raw: dict) -> Place:
    return Place(
        id=raw["id"], name=raw["name"], lat=float(raw["lat"]), lng=float(raw["lng"]), category=raw.get("category", "culture"), duration=int(raw["duration"]),
        windows=[(_mins(a), _mins(b)) for a, b in raw["windows"]], closed_days=[WEEKDAYS.index(d) for d in raw.get("closed_days", [])],
        cost=int(raw.get("cost", 0)), priority=int(raw.get("priority", 3)), indoor=bool(raw.get("indoor", False)), note=raw.get("note", ""),
        ticket="Free" if not raw.get("cost") else f"About Rs {raw['cost']}",
    )


@lru_cache(maxsize=1)
def _dataset() -> dict[str, list[Place]]:
    raw = json.loads(DATA.read_text())["cities"]
    return {city: [_to_place(p) for p in places] for city, places in raw.items()}


def _km(la1: float, ln1: float, la2: float, ln2: float) -> float:
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(ln2 - ln1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def get_candidates(dest: Destination) -> tuple[list[Place], str, list[str], bool]:
    """Returns (places, source label, notes, is_demo)."""
    notes: list[str] = []
    try:
        places = osm.fetch_places(dest.lat, dest.lng, dest.radius_km, dest.country_code)
        if len(places) >= 4:
            notes.append("Places come from OpenStreetMap. Places marked 'hours unverified' use a typical opening window.")
            return places, "OpenStreetMap", notes, fixture_mode()
        notes.append("OpenStreetMap has very few places for this exact spot.")
    except UpstreamError as e:
        notes.append(str(e))
    for city, (la, ln) in CITY_CENTER.items():
        if _km(dest.lat, dest.lng, la, ln) <= 60:
            notes.append(f"Showing the built-in sample data for {city} instead. Opening hours and fees are hand-written, check them before you go.")
            return _dataset()[city], "Built-in sample data", notes, False
    raise NoPlaces(" ".join(notes) + " Try a bigger nearby town or a different spelling.")
