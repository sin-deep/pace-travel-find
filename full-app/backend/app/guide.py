"""Destination guide: weather (Open-Meteo), local food, culture and safety text (Wikivoyage, CC BY-SA),
country basics (REST Countries), emergency numbers and a packing list built from the weather and the plan."""
from __future__ import annotations

import re

from .http import UpstreamError, fetch_json

WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
       71: "Light snow", 73: "Snow", 75: "Heavy snow", 80: "Rain showers", 81: "Rain showers", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail"}

# Verify before relying on these. Kept to countries where the numbers are well known.
EMERGENCY = {
    "in": {"all": "112", "police": "100", "ambulance": "102 or 108", "women": "1091 (women helpline), 181", "tourist": "1363 (tourist helpline)", "railway": "139"},
    "us": {"all": "911"}, "ca": {"all": "911"}, "gb": {"all": "999 or 112"}, "au": {"all": "000"}, "nz": {"all": "111"},
    "fr": {"all": "112"}, "de": {"all": "112", "police": "110"}, "it": {"all": "112"}, "es": {"all": "112"}, "pt": {"all": "112"}, "nl": {"all": "112"}, "gr": {"all": "112"}, "ch": {"all": "112", "police": "117", "ambulance": "144"},
    "jp": {"police": "110", "ambulance": "119", "all": "110 police, 119 fire and ambulance"}, "th": {"police": "191", "ambulance": "1669", "tourist": "1155 (tourist police)", "all": "191"},
    "sg": {"police": "999", "ambulance": "995", "all": "999"}, "my": {"all": "999"}, "id": {"all": "112"}, "kr": {"all": "112", "ambulance": "119"}, "cn": {"police": "110", "ambulance": "120", "all": "110"},
    "ae": {"police": "999", "ambulance": "998", "all": "999"}, "np": {"police": "100", "ambulance": "102", "all": "100"}, "lk": {"all": "119", "ambulance": "1990"}, "bd": {"all": "999"}, "mv": {"police": "119", "ambulance": "102", "all": "119"},
    "tr": {"all": "112"}, "eg": {"police": "122", "ambulance": "123", "all": "122"}, "za": {"all": "112", "police": "10111"}, "mx": {"all": "911"}, "vn": {"police": "113", "ambulance": "115", "all": "113"},
}
ADVISORIES = [
    {"name": "India: Ministry of External Affairs (Indian citizens abroad)", "url": "https://www.mea.gov.in/"},
    {"name": "UK travel advice (any country)", "url": "https://www.gov.uk/foreign-travel-advice"},
    {"name": "US travel advisories (any country)", "url": "https://travel.state.gov/content/travel/en/traveladvisories/traveladvisories.html"},
    {"name": "Australia Smartraveller (any country)", "url": "https://www.smartraveller.gov.au/destinations"},
]
SAFETY_TOPICS = {
    "pickpocketing": r"pickpocket|bag[- ]?snatch|snatch", "theft": r"\btheft|\bthieves|\bstolen|petty crime", "robbery": r"robber|mugging|armed",
    "taxi and tout scams": r"scam|tout|overcharg|fake", "harassment": r"harass|catcall|unwanted attention|stalk", "night safety": r"after dark|at night|late at night|empty (beach|street)",
    "drink spiking": r"spiked|drugged", "natural hazards": r"riptide|current|flood|landslide|earthquake|cyclone|altitude sickness|avalanche",
}
KEEP_SECTIONS = ["Understand", "Get around", "Buy", "Eat", "Drink", "Respect", "Stay safe", "Stay healthy", "Cope", "Connect", "Sleep", "Do"]


def weather(lat: float, lng: float) -> dict:
    d = fetch_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lng, "current_weather": "true", "timezone": "auto", "forecast_days": 7,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weathercode"}, ttl=1800)
    cur, daily = d.get("current_weather", {}), d.get("daily", {})
    days = [{"date": t, "max": mx, "min": mn, "rain_pct": rp, "text": WMO.get(wc, "Mixed")}
            for t, mx, mn, rp, wc in zip(daily.get("time", []), daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", []),
                                         daily.get("precipitation_probability_max", []), daily.get("weathercode", []))]
    return {"now": {"temp": cur.get("temperature"), "text": WMO.get(cur.get("weathercode"), "")}, "days": days}


def _tidy(text: str, limit: int = 900) -> str:
    text = re.sub(r"\n{2,}", "\n", text).strip()
    text = re.sub(r"^=+\s*(.+?)\s*=+$", r"\1:", text, flags=re.M)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("\n"))
    return (cut[: end + 1] if end > limit * 0.5 else cut).strip() + " ..."


def parse_sections(extract: str) -> dict[str, str]:
    heads = list(re.finditer(r"^(={2,4})\s*(.+?)\s*\1\s*$", extract, flags=re.M))
    out: dict[str, str] = {}
    for i, h in enumerate(heads):
        level, title = len(h.group(1)), h.group(2)
        end = len(extract)
        for nxt in heads[i + 1:]:
            if len(nxt.group(1)) <= level:
                end = nxt.start()
                break
        if level == 2 and title in KEEP_SECTIONS:
            out[title] = _tidy(extract[h.end():end])
    intro = extract[: heads[0].start()] if heads else extract
    out["About"] = _tidy(intro, 600)
    return {k: v for k, v in out.items() if v}


def wikivoyage(title: str) -> dict:
    d = fetch_json("https://en.wikivoyage.org/w/api.php", {"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title}, ttl=7 * 24 * 3600)
    page = next(iter((d.get("query", {}).get("pages") or {}).values()), {})
    if "missing" in page or not page.get("extract"):
        return {}
    return parse_sections(page["extract"])


def safety_notes(text: str) -> list[dict]:
    """Which risks the local guide actually mentions, with the sentence that says so."""
    sentences = re.split(r"(?<=[.!?])\s+", text.replace("\n", " "))
    found = []
    for topic, pat in SAFETY_TOPICS.items():
        for s in sentences:
            if re.search(pat, s, flags=re.I):
                found.append({"topic": topic, "sentence": s.strip()[:260]})
                break
    return found


def country(cc: str) -> dict:
    if not cc:
        return {}
    try:
        d = fetch_json(f"https://restcountries.com/v3.1/alpha/{cc}", {"fields": "name,currencies,languages,idd,capital"}, ttl=30 * 24 * 3600)
    except UpstreamError:
        return {}
    d = d[0] if isinstance(d, list) and d else d
    cur = [f"{v.get('name')} ({v.get('symbol', k)})" for k, v in (d.get("currencies") or {}).items()]
    idd = d.get("idd") or {}
    code = (idd.get("root", "") + (idd.get("suffixes") or [""])[0]) if idd.get("root") else ""
    return {"name": (d.get("name") or {}).get("common", ""), "currency": ", ".join(cur), "languages": ", ".join((d.get("languages") or {}).values()), "calling_code": code}


def emergency(cc: str) -> dict:
    return EMERGENCY.get((cc or "").lower(), {"all": "112 works in many countries (all EU countries and more). Check the local number before you go."})


def build(name: str, lat: float, lng: float, cc: str, state: str = "") -> dict:
    notes: list[str] = []
    out: dict = {"weather": None, "sections": {}, "country": country(cc), "emergency": emergency(cc), "advisories": ADVISORIES, "safety_notes": [], "source": "Wikivoyage (CC BY-SA)"}
    try:
        out["weather"] = weather(lat, lng)
    except UpstreamError:
        notes.append("Weather is not available right now.")
    sections: dict[str, str] = {}
    for title in dict.fromkeys([name, state] if state else [name]):
        try:
            sections = wikivoyage(title)
        except UpstreamError:
            break
        if sections:
            break
    if not sections:
        try:
            s = fetch_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{name.replace(' ', '_')}", ttl=7 * 24 * 3600)
            if s.get("extract"):
                sections = {"About": _tidy(s["extract"], 700)}
                out["source"] = "Wikipedia (CC BY-SA)"
        except UpstreamError:
            pass
    if not sections:
        notes.append("No local travel guide was found for this exact name. Try the nearest larger town.")
    out["sections"] = sections
    out["safety_notes"] = safety_notes(sections.get("Stay safe", "") + " " + sections.get("Respect", ""))
    out["notes"] = notes
    return out


def packing(weather_days: list[dict], categories: list[str], women: bool, days: int) -> dict[str, list[str]]:
    hot = any((d.get("max") or 0) >= 30 for d in weather_days)
    cold = any((d.get("min") if d.get("min") is not None else 99) <= 10 for d in weather_days)
    wet = any((d.get("rain_pct") or 0) >= 40 for d in weather_days)
    day_bag = ["Water bottle (refill, do not buy every time)", "Phone with offline map downloaded", "Power bank and short cable", "Small cash in local currency, spread across two pockets",
               "Photo of passport or ID on your phone (keep the original at the stay)", "Hand sanitiser and tissues", "Basic first aid: plasters, pain relief, ORS"]
    if hot:
        day_bag += ["Sunscreen, cap or scarf, sunglasses", "ORS or electrolyte sachets"]
    if cold:
        day_bag += ["Warm layer and a light windproof jacket"]
    if wet:
        day_bag += ["Compact umbrella or rain poncho", "Zip bag to keep the phone dry"]
    if "beach" in categories:
        day_bag += ["Swimwear, quick-dry towel, flip-flops", "Dry bag for phone and cards"]
    if "mountain" in categories:
        day_bag += ["Shoes with grip", "Snack and extra water for viewpoints and walks", "Headlamp or phone torch"]
    if "spiritual" in categories or "heritage" in categories:
        day_bag += ["Scarf or shawl and a top that covers shoulders and knees for temples, churches and mosques", "Socks (shoes come off at many sites)"]
    stay_bag = ["Passport and spare ID copies", "Most of your cash and spare cards", "Laptop or tablet", "Extra clothes and chargers"]
    if days >= 8:
        stay_bag += ["Laundry bag and a small travel wash kit"]
    out = {"In your day bag": day_bag, "Leave at the stay (use the room safe or lock)": stay_bag,
           "Tickets and papers": ["Digital copies of tickets, saved offline", "Printed hotel address in the local language", "Travel insurance details and emergency contacts", "Entry tickets for places marked 'book ahead'"]}
    if women:
        out["For women travellers"] = ["Sanitary pads or tampons for the whole day, plus a spare", "Wet wipes and a small pouch for used products", "Small padlock for hostel lockers and doors", "Personal alarm or whistle (check local rules before carrying spray)",
                                       "Share your live location with someone you trust", "Keep the stay's address and a local helpline number saved offline"]
    return out
