"""Places to stay near a destination (OpenStreetMap) plus a price view for the user's range.

OpenStreetMap has no live room prices, so prices here are typical levels for the country, shown against
the range the user typed. Real rates and availability come from the booking links."""
from __future__ import annotations

import math

from . import nearby
from .models import StayPrefs
from .prices import STAY_ORDER, stay_levels_inr

KIND_OF = {"dorm": {"hostel"}, "room": {"guest_house", "motel", "hotel"}, "hotel": {"hotel", "motel"}, "homestay": {"guest_house", "chalet"}, "apartment": {"apartment", "chalet"}}
FEATURES = {"wifi": "Wi-Fi", "ac": "Air conditioning", "breakfast": "Breakfast included", "kitchen": "Kitchen", "private_bathroom": "Private bathroom", "women_only": "Women-only dorm", "pool": "Pool"}


def price_view(cc: str, prefs: StayPrefs) -> dict:
    levels = stay_levels_inr(cc)
    lo, hi = prefs.min_price, prefs.max_price
    fits = [t for t in STAY_ORDER if t != "dorm" and (not lo or levels[t] >= lo) and (not hi or levels[t] <= hi)]
    return {"levels": levels, "fits": fits, "note": "Typical price per room per night for this country. Dorm is per bed. Real prices change with season and demand."}


def find(lat: float, lng: float, prefs: StayPrefs, radius: int = 4000) -> list[dict]:
    items = nearby.find("stay", lat, lng, radius, limit=60)
    out = []
    for it in items:
        t = it["tags"]
        ac = {"yes": True, "no": False}.get(t.get("air_conditioning"))
        if prefs.ac == "ac" and ac is False or prefs.ac == "non_ac" and ac is True:
            continue
        if prefs.kind != "any" and t.get("tourism") not in KIND_OF[prefs.kind]:
            continue
        it["ac"] = ac
        it["wifi"] = t.get("internet_access") in ("wlan", "yes", "wired")
        it["stars"] = t.get("stars", "")
        out.append(it)
    return out
