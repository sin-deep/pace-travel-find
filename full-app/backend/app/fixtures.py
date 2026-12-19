"""Hand-made answers shaped like the real APIs. Used only when FIXTURE_MODE=1 (demo and tests).

Names of businesses are generic on purpose. Landmarks are real, coordinates are approximate.
"""
from __future__ import annotations

import json
import re
from urllib.parse import unquote, urlparse

from .http import UpstreamError

NOMINATIM = {
    "goa": [
        {"lat": "15.4909", "lon": "73.8278", "display_name": "Panaji, North Goa, Goa, India", "name": "Panaji", "type": "city", "addresstype": "city",
         "address": {"state": "Goa", "country": "India", "country_code": "in"}, "boundingbox": ["15.45", "15.53", "73.80", "73.86"]},
        {"lat": "15.2993", "lon": "74.1240", "display_name": "Goa, India", "name": "Goa", "type": "administrative", "addresstype": "state",
         "address": {"country": "India", "country_code": "in"}, "boundingbox": ["14.89", "15.80", "73.67", "74.34"]},
    ],
    "kolkata": [
        {"lat": "22.5726", "lon": "88.3639", "display_name": "Kolkata, West Bengal, India", "name": "Kolkata", "type": "city", "addresstype": "city",
         "address": {"state": "West Bengal", "country": "India", "country_code": "in"}, "boundingbox": ["22.45", "22.65", "88.27", "88.45"]},
    ],
    "jaipur": [
        {"lat": "26.9124", "lon": "75.7873", "display_name": "Jaipur, Rajasthan, India", "name": "Jaipur", "type": "city", "addresstype": "city",
         "address": {"state": "Rajasthan", "country": "India", "country_code": "in"}, "boundingbox": ["26.82", "27.00", "75.70", "75.90"]},
    ],
}

# (name, lat, lng, tags)
GOA_POIS = [
    ("Basilica of Bom Jesus", 15.5009, 73.9116, {"historic": "church", "tourism": "attraction", "wikipedia": "en:Basilica of Bom Jesus", "wikidata": "Q1", "opening_hours": "Mo-Su 09:00-18:30", "fee": "no"}),
    ("Se Cathedral", 15.5090, 73.9229, {"amenity": "place_of_worship", "wikidata": "Q2", "opening_hours": "Mo-Su 07:30-18:00"}),
    ("Fort Aguada", 15.4925, 73.7736, {"historic": "fort", "tourism": "attraction", "wikipedia": "en:Fort Aguada", "wikidata": "Q3", "opening_hours": "Mo-Su 09:30-18:00", "fee": "no"}),
    ("Chapora Fort", 15.6054, 73.7366, {"historic": "fort", "wikidata": "Q4"}),
    ("Baga Beach", 15.5553, 73.7517, {"natural": "beach", "wikidata": "Q5"}),
    ("Calangute Beach", 15.5440, 73.7553, {"natural": "beach", "wikidata": "Q6"}),
    ("Anjuna Beach", 15.5736, 73.7414, {"natural": "beach", "wikidata": "Q7"}),
    ("Fontainhas Latin Quarter", 15.4966, 73.8330, {"tourism": "attraction", "historic": "district", "wikipedia": "en:Fontainhas", "wikidata": "Q8"}),
    ("Mapusa Market", 15.5909, 73.8095, {"amenity": "marketplace", "opening_hours": "Mo-Sa 08:00-19:00"}),
    ("Panaji Church", 15.4989, 73.8287, {"amenity": "place_of_worship", "wikidata": "Q9", "opening_hours": "Mo-Su 09:00-12:30,16:00-18:30"}),
    ("Museum of Goa", 15.4817, 73.8143, {"tourism": "museum", "wikidata": "Q10", "opening_hours": "Mo-Su 10:00-18:00", "fee": "yes", "charge": "100 INR"}),
    ("Miramar Beach", 15.4825, 73.8051, {"natural": "beach", "wikidata": "Q11"}),
    ("Reis Magos Fort", 15.5002, 73.8082, {"historic": "fort", "wikidata": "Q12", "opening_hours": "Tu-Su 09:30-17:30", "fee": "yes", "charge": "50 INR"}),
    ("Mangueshi Temple", 15.4531, 73.9724, {"amenity": "place_of_worship", "wikidata": "Q13", "opening_hours": "Mo-Su 06:00-21:00"}),
]

NEARBY_NAMES = {
    "eat": [("Sample Seafood Shack", {"amenity": "restaurant", "cuisine": "seafood", "opening_hours": "Mo-Su 11:00-23:00"}), ("Sample Thali House", {"amenity": "restaurant", "cuisine": "indian"}),
            ("Sample Bakery Cafe", {"amenity": "cafe", "cuisine": "coffee_shop"}), ("Sample Street Food Stall", {"amenity": "fast_food", "cuisine": "snacks"})],
    "rest": [("Sample Garden Park", {"leisure": "park"}), ("Sample Quiet Cafe", {"amenity": "cafe"}), ("Sample Riverside Garden", {"leisure": "garden"})],
    "market": [("Sample Fish Market", {"amenity": "marketplace"}), ("Sample Supermarket", {"shop": "supermarket"}), ("Sample Craft Bazaar", {"amenity": "marketplace"})],
    "toilets": [("Public toilet", {"amenity": "toilets", "female": "yes", "male": "yes", "fee": "no", "wheelchair": "yes"}), ("Sample Mall restroom", {"amenity": "toilets", "unisex": "yes", "access": "customers"}),
                ("Bus stand toilet", {"amenity": "toilets", "fee": "yes", "charge": "5 INR"})],
    "pharmacy": [("Sample Pharmacy", {"amenity": "pharmacy", "opening_hours": "Mo-Su 08:00-22:00", "phone": "+91 00000 00000"}), ("Sample Chemist", {"shop": "chemist"}), ("Sample Clinic", {"amenity": "clinic"})],
    "atm": [("Sample Bank ATM", {"amenity": "atm"}), ("Sample Bank", {"amenity": "bank"})],
    "transport": [("Sample Bus Station", {"amenity": "bus_station", "phone": "+91 00000 00001"}), ("Sample Railway Station", {"railway": "station", "website": "https://example.org"}), ("Sample Taxi Stand", {"amenity": "taxi"})],
    "help": [("Sample Police Station", {"amenity": "police", "phone": "100"}), ("Sample District Hospital", {"amenity": "hospital", "emergency": "yes"})],
    "explore": [("Sample Viewpoint", {"tourism": "viewpoint"}), ("Sample Heritage House", {"tourism": "museum"}), ("Sample Old Fort", {"historic": "fort"})],
    "stay": [("Sample Seaside Hotel", {"tourism": "hotel", "stars": "3", "air_conditioning": "yes", "internet_access": "wlan"}), ("Sample Backpackers Hostel", {"tourism": "hostel", "internet_access": "wlan"}),
             ("Sample Family Guest House", {"tourism": "guest_house", "website": "https://example.org/stay"})],
}

WIKIVOYAGE_GOA = """Goa is India's smallest state by area and one of its best known beach destinations.

== Understand ==
Portuguese rule lasted until 1961 and shows in the churches, food and the Latin quarter of Panaji.

== Get around ==
Rent a scooter, use pre-paid taxis from the airport, or take local buses between towns.

== Buy ==
Mapusa market on Fridays is popular for spices, cashews and handicrafts.

== Eat ==
Goan cuisine blends Portuguese and Konkan influences. Try fish curry rice, prawn balchao, bebinca and sorpotel. Beach shacks serve fresh seafood.

== Drink ==
Feni, a spirit distilled from cashew or coconut, is the local drink.

== Respect ==
Dress modestly in churches and temples. Topless sunbathing and nudity are illegal on beaches.

== Stay safe ==
Petty theft and pickpocketing happen at crowded beaches and markets. Taxi scams are common near tourist spots, so agree the fare first. Women travelling alone should avoid empty beaches after dark. Riptides are dangerous, swim between the flags.
"""


def _center(query: str) -> tuple[float, float]:
    m = re.search(r"around:(\d+),(-?[\d.]+),(-?[\d.]+)", query)
    return (float(m.group(2)), float(m.group(3))) if m else (15.4909, 73.8278)


def _pois_for(lat: float, lng: float) -> list[dict]:
    if not (14.5 < lat < 16.2 and 73.3 < lng < 74.6):
        return []
    out = []
    for i, (name, la, ln, tags) in enumerate(GOA_POIS):
        out.append({"type": "node", "id": 9000 + i, "lat": la, "lon": ln, "tags": {"name": name, **tags}})
    return out


def _nearby(query: str) -> list[dict]:
    lat, lng = _center(query)
    kind = re.search(r"/\*kind:(\w+)\*/", query)
    names = NEARBY_NAMES.get(kind.group(1) if kind else "explore", [])
    out = []
    for i, (name, tags) in enumerate(names):
        out.append({"type": "node", "id": 7000 + i, "lat": lat + 0.0035 * (i + 1) * (1 if i % 2 else -1), "lon": lng + 0.003 * (i + 1) * (-1 if i % 2 else 1), "tags": {"name": name, **tags}})
    return out


def route(url: str, params: dict, data: dict):
    host = urlparse(url).netloc
    if "nominatim" in host and url.endswith("/reverse"):
        return {"name": "Panaji", "address": {"city": "Panaji", "state": "Goa", "country": "India", "country_code": "in"}}
    if "nominatim" in host:
        q = str(params.get("q", "")).lower()
        for key, rows in NOMINATIM.items():
            if key in q:
                return rows
        return []
    if "overpass" in host:
        query = data.get("data", "")
        if "/*kind:" in query:
            return {"elements": _nearby(query)}
        return {"elements": _pois_for(*_center(query))}
    if "wikivoyage" in host:
        title = str(params.get("titles", ""))
        if title.lower() in ("goa", "panaji"):
            return {"query": {"pages": {"1": {"title": "Goa", "extract": WIKIVOYAGE_GOA}}}}
        return {"query": {"pages": {"-1": {"title": title, "missing": ""}}}}
    if "wikipedia" in host:
        title = unquote(url.rsplit("/", 1)[-1])
        if title.lower() == "goa":
            return {"title": "Goa", "extract": "Goa is a state on the southwestern coast of India within the Konkan region."}
        raise UpstreamError("no summary")
    if "open-meteo" in host:
        n = 7
        base = [31, 32, 31, 30, 32, 31, 30]
        return {"current_weather": {"temperature": 30.0, "weathercode": 1, "windspeed": 11.0},
                "daily": {"time": [f"2026-12-{18 + i}" for i in range(n)], "temperature_2m_max": base, "temperature_2m_min": [x - 8 for x in base],
                          "precipitation_probability_max": [5, 5, 10, 20, 10, 5, 0], "weathercode": [1, 1, 2, 3, 2, 1, 0]}}
    if "restcountries" in host:
        return {"name": {"common": "India"}, "currencies": {"INR": {"name": "Indian rupee", "symbol": "₹"}}, "languages": {"hin": "Hindi", "eng": "English"}, "idd": {"root": "+9", "suffixes": ["1"]}, "capital": ["New Delhi"]}
    if "frankfurter" in host:
        return {"rates": {"INR": 85.0, "EUR": 0.92, "GBP": 0.79}}
    raise UpstreamError(f"no fixture for {host}")
