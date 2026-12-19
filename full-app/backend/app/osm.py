"""OpenStreetMap -> Place. Turns raw Overpass elements into plannable places.

OSM tags are messy, so every guess is marked: opening hours that could not be read fall back to a
typical window and `hours_known` is False; entry fees that are not tagged are estimates.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from . import fx
from .http import overpass
from .models import Place
from .prices import entry_factor

DAYS = {"Mo": 0, "Tu": 1, "We": 2, "Th": 3, "Fr": 4, "Sa": 5, "Su": 6}
DAY_RE = r"(?:Mo|Tu|We|Th|Fr|Sa|Su)"
RULE_RE = re.compile(rf"^({DAY_RE}(?:[-,]{DAY_RE})*)?\s*(.*)$")
TIME_RE = re.compile(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})")


def _days(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = (DAYS[x] for x in part.split("-"))
            out += list(range(a, b + 1)) if b >= a else list(range(a, 7)) + list(range(0, b + 1))
        else:
            out.append(DAYS[part])
    return out


def parse_opening_hours(s: str):
    """Reads the common OSM opening_hours shapes. Returns (windows, closed_days) or None."""
    s = s.strip()
    if s == "24/7":
        return [(0, 1439)], []
    per_day: dict[int, list[tuple[int, int]]] = {}
    for rule in s.split(";"):
        rule = rule.strip()
        if not rule or rule.startswith(("PH", "SH")):
            continue
        m = RULE_RE.match(rule)
        if not m:
            return None
        days = _days(m.group(1)) if m.group(1) else list(range(7))
        rest = m.group(2).strip().lower()
        if rest in ("off", "closed"):
            for d in days:
                per_day[d] = []
            continue
        wins = []
        for a, b, c, d in TIME_RE.findall(rest):
            o, cl = int(a) * 60 + int(b), int(c) * 60 + int(d)
            wins.append((o, cl if cl > o else 1439))
        if not wins:
            return None
        for d in days:
            per_day[d] = wins
    common = Counter(tuple(w) for w in per_day.values() if w)
    if not common:
        return None
    windows = list(common.most_common(1)[0][0])
    closed = [d for d in range(7) if not per_day.get(d)]
    return windows, closed


# category, minutes, indoor, default window, base priority
H = 60
KINDS = [
    (("tourism", {"museum", "gallery"}), ("culture", 90, True, [(10 * H, 17 * H)], 3)),
    (("tourism", {"zoo", "aquarium"}), ("culture", 180, False, [(9 * H, 17 * H)], 3)),
    (("tourism", {"theme_park"}), ("culture", 240, False, [(10 * H, 19 * H)], 2)),
    (("historic", {"castle", "fort", "palace", "monument", "ruins", "archaeological_site", "city_gate", "memorial", "church", "temple", "district"}), ("heritage", 75, False, [(9 * H, 17 * H + 30)], 3)),
    (("natural", {"beach"}), ("beach", 120, False, [(6 * H, 19 * H)], 3)),
    (("natural", {"peak"}), ("mountain", 180, False, [(6 * H, 17 * H)], 3)),
    (("natural", {"waterfall", "hot_spring", "cave_entrance"}), ("nature", 75, False, [(7 * H, 18 * H)], 3)),
    (("tourism", {"viewpoint"}), ("mountain", 40, False, [(6 * H, 19 * H)], 2)),
    (("leisure", {"nature_reserve"}), ("nature", 150, False, [(7 * H, 17 * H)], 3)),
    (("leisure", {"park", "garden"}), ("nature", 60, False, [(6 * H, 19 * H)], 2)),
    (("amenity", {"marketplace", "food_court"}), ("shopping", 90, False, [(9 * H, 20 * H)], 3)),
    (("shop", {"mall"}), ("shopping", 90, True, [(10 * H, 21 * H)], 2)),
    (("amenity", {"place_of_worship"}), ("spiritual", 45, False, [(6 * H, 20 * H)], 3)),
    (("tourism", {"attraction"}), ("culture", 60, False, [(9 * H, 18 * H)], 3)),
]
FEE_USD = {"culture": 5, "heritage": 3, "nature": 1, "mountain": 0, "beach": 0, "spiritual": 0, "shopping": 0}
PAID_BY_DEFAULT = {"museum", "gallery", "zoo", "aquarium", "theme_park", "castle", "fort", "palace", "archaeological_site", "ruins"}
CURRENCY = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "€": "EUR", "eur": "EUR", "$": "USD", "usd": "USD", "£": "GBP", "gbp": "GBP", "jpy": "JPY", "¥": "JPY", "thb": "THB", "aed": "AED"}


def classify(tags: dict):
    for (key, values), spec in KINDS:
        if tags.get(key) in values:
            return spec, tags[key]
    return None, None


def _charge_inr(tags: dict) -> int | None:
    raw = tags.get("charge") or ""
    m = re.search(r"([\d.,]+)\s*([A-Za-z₹€$£¥.]+)|([₹€$£¥])\s*([\d.,]+)", raw)
    if not m:
        return None
    amount = m.group(1) or m.group(4)
    code = (m.group(2) or m.group(3) or "").lower().rstrip(".")
    try:
        value = float(amount.replace(",", ""))
    except ValueError:
        return None
    cur = CURRENCY.get(code) or CURRENCY.get(code + ".")
    inr = fx.to_inr(cur, value) if cur else None
    return round(inr) if inr is not None else None


def _priority(tags: dict, base: int) -> int:
    p = base
    p += 1 if tags.get("wikipedia") else 0
    p += 1 if tags.get("wikidata") else 0
    p += 1 if tags.get("heritage") or tags.get("whc:inscription_date") else 0
    return max(1, min(5, p))


def _point(el: dict):
    if "lat" in el:
        return el["lat"], el["lon"]
    c = el.get("center")
    return (c["lat"], c["lon"]) if c else (None, None)


def to_place(el: dict, country_code: str) -> Place | None:
    tags = el.get("tags", {})
    name = tags.get("name:en") or tags.get("name")
    lat, lng = _point(el)
    spec, subtype = classify(tags)
    if not name or lat is None or spec is None:
        return None
    category, minutes, indoor, default_windows, base = spec
    windows, closed, known = default_windows, [], False
    if tags.get("opening_hours"):
        parsed = parse_opening_hours(tags["opening_hours"])
        if parsed:
            windows, closed, known = parsed[0], parsed[1], True
    # a window must be long enough to hold a visit, otherwise the engine can never use the place
    minutes = min(minutes, max(20, max(c - o for o, c in windows)))
    fee_tag = tags.get("fee")
    cost, ticket = 0, "Free"
    charged = _charge_inr(tags)
    if charged is not None:
        cost, ticket = charged, f"Rs {charged} (from OpenStreetMap)"
    elif fee_tag == "no":
        cost, ticket = 0, "Free"
    elif fee_tag == "yes" or subtype in PAID_BY_DEFAULT:
        usd = FEE_USD.get(category, 2) or 2
        cost = round(usd * entry_factor(country_code) * fx.to_inr("USD", 1))
        ticket = f"About Rs {cost} (estimated, check the gate price)"
    note = tags.get("description", "")[:140] or subtype.replace("_", " ").capitalize()
    return Place(
        id=f"osm-{el['type'][0]}{el['id']}",
        name=name,
        lat=lat,
        lng=lng,
        category=category,
        duration=minutes,
        windows=windows,
        closed_days=closed,
        cost=cost,
        priority=_priority(tags, base),
        indoor=indoor,
        note=note,
        hours_known=known,
        ticket=ticket,
        website=tags.get("website", ""),
    )


def build_query(lat: float, lng: float, radius_m: int, limit: int = 400) -> str:
    a = f"(around:{radius_m},{lat},{lng})"
    return (
        "[out:json][timeout:40];("
        f'nwr["tourism"~"^(attraction|museum|gallery|viewpoint|zoo|aquarium|theme_park)$"]["name"]{a};'
        f'nwr["historic"~"^(castle|fort|monument|ruins|archaeological_site|palace|city_gate|memorial)$"]["name"]{a};'
        f'nwr["natural"~"^(beach|peak|waterfall|hot_spring|cave_entrance)$"]["name"]{a};'
        f'nwr["leisure"~"^(park|garden|nature_reserve)$"]["name"]{a};'
        f'nwr["amenity"="place_of_worship"]["name"]["wikidata"]{a};'
        f'nwr["amenity"~"^(marketplace|food_court)$"]["name"]{a};'
        f'nwr["shop"="mall"]["name"]{a};'
        f");out center tags {limit};"
    )


def _km(a: Place, b: Place) -> float:
    r = 6371.0
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b.lng - a.lng) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def dedupe(places: list[Place]) -> list[Place]:
    out: list[Place] = []
    for p in sorted(places, key=lambda x: -x.priority):
        if any(q.name.casefold() == p.name.casefold() and _km(p, q) < 0.5 for q in out):
            continue
        out.append(p)
    return out


def fetch_places(lat: float, lng: float, radius_km: float, country_code: str, keep: int = 70) -> list[Place]:
    elements = overpass(build_query(lat, lng, int(radius_km * 1000)))
    places = [p for p in (to_place(e, country_code) for e in elements) if p]
    return dedupe(places)[:keep]
