"""'What is close to me right now': Overpass lookups by kind, sorted by distance."""
from __future__ import annotations

import math

from .http import overpass

KINDS = {
    "explore": ("Things to see", 3000, [
        '["tourism"~"^(attraction|museum|gallery|viewpoint|zoo)$"]', '["historic"~"^(castle|fort|monument|ruins|archaeological_site|palace)$"]',
        '["natural"~"^(beach|peak|waterfall)$"]', '["amenity"="place_of_worship"]["wikidata"]']),
    "eat": ("Places to eat", 1200, ['["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream)$"]']),
    "rest": ("Places to rest", 1500, ['["leisure"~"^(park|garden)$"]', '["amenity"~"^(cafe|library)$"]', '["leisure"="spa"]']),
    "market": ("Markets and shops", 2000, ['["amenity"="marketplace"]', '["shop"~"^(mall|supermarket|department_store|convenience)$"]']),
    "toilets": ("Washrooms", 1500, ['["amenity"="toilets"]']),
    "pharmacy": ("Pharmacies and clinics", 2000, ['["amenity"~"^(pharmacy|clinic|doctors)$"]', '["shop"="chemist"]', '["healthcare"="pharmacy"]']),
    "help": ("Police and hospitals", 4000, ['["amenity"~"^(police|hospital)$"]']),
    "atm": ("ATMs and banks", 1500, ['["amenity"~"^(atm|bank)$"]']),
    "transport": ("Transport", 3000, ['["amenity"~"^(bus_station|taxi)$"]', '["railway"~"^(station|halt)$"]', '["aeroway"~"^(aerodrome|terminal)$"]']),
    "stay": ("Places to stay", 4000, ['["tourism"~"^(hotel|hostel|guest_house|apartment|motel|chalet)$"]']),
}
KEEP_TAGS = ["cuisine", "opening_hours", "phone", "contact:phone", "website", "contact:website", "email", "contact:email", "fee", "charge", "female", "male", "unisex",
             "wheelchair", "access", "stars", "air_conditioning", "internet_access", "emergency", "addr:street", "tourism", "amenity", "shop", "leisure", "historic", "natural", "railway"]


def _dist_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)))


def build_query(kind: str, lat: float, lng: float, radius: int) -> str:
    around = f"(around:{radius},{lat},{lng})"
    parts = "".join(f"nwr{sel}{around};" for sel in KINDS[kind][2])
    return f"/*kind:{kind}*/[out:json][timeout:30];({parts});out center tags 200;"


def label_for(tags: dict) -> str:
    for k in ("amenity", "tourism", "shop", "leisure", "historic", "natural", "railway"):
        if tags.get(k):
            return tags[k].replace("_", " ")
    return "place"


def find(kind: str, lat: float, lng: float, radius: int | None = None, limit: int = 40) -> list[dict]:
    if kind not in KINDS:
        raise KeyError(kind)
    radius = max(300, min(radius or KINDS[kind][1], 8000))
    items = []
    for el in overpass(build_query(kind, lat, lng, radius), ttl=1800):
        tags = el.get("tags", {})
        la, ln = (el["lat"], el["lon"]) if "lat" in el else ((el.get("center") or {}).get("lat"), (el.get("center") or {}).get("lon"))
        # an unnamed toilet or ATM is still useful, an unnamed shop is not
        if la is None or (not tags.get("name") and kind not in ("toilets", "atm", "help")):
            continue
        keep = {k: tags[k] for k in KEEP_TAGS if k in tags}
        items.append({
            "id": f"{el['type'][0]}{el['id']}",
            "name": tags.get("name:en") or tags.get("name") or label_for(tags).capitalize(),
            "type": label_for(tags),
            "lat": la,
            "lng": ln,
            "distance_m": _dist_m(lat, lng, la, ln),
            "phone": tags.get("phone") or tags.get("contact:phone") or "",
            "website": tags.get("website") or tags.get("contact:website") or "",
            "email": tags.get("email") or tags.get("contact:email") or "",
            "tags": keep,
        })
    items.sort(key=lambda x: x["distance_m"])
    return items[:limit]
