import os
import tempfile
from datetime import date

_tmp = tempfile.mkdtemp()
os.environ.update(FIXTURE_MODE="1", TRIPS_DB=os.path.join(_tmp, "t.db"), CACHE_DB=os.path.join(_tmp, "c.db"), SECRET_KEY="test-secret")

from fastapi.testclient import TestClient  # noqa: E402

from app import guide, osm  # noqa: E402
from app.engine import PACE, build_itinerary, simulate  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Destination, Duration, StayPrefs, TripRequest  # noqa: E402
from app.providers import get_candidates  # noqa: E402
from app.travel import TravelModel  # noqa: E402

client = TestClient(app)
GOA = dict(name="Panaji", lat=15.4909, lng=73.8278, country="India", country_code="in", radius_km=25)
KOL = dict(name="Kolkata", lat=22.5726, lng=88.3639, country="India", country_code="in", radius_km=12)
MONDAY = "2026-12-21"


def body(dest=GOA, **kw):
    b = dict(destination=dest, duration={"value": 3, "unit": "days"}, budget=40000, travelers=2, pace="balanced", mode="cab", start_date=MONDAY)
    b.update(kw)
    return b


def plan(**kw):
    r = client.post("/api/plan", json=body(**kw))
    assert r.status_code == 200, r.text
    return r.json()


# ---- OSM parsing ----
def test_opening_hours_parser():
    assert osm.parse_opening_hours("24/7") == ([(0, 1439)], [])
    w, closed = osm.parse_opening_hours("Tu-Su 10:00-17:00")
    assert w == [(600, 1020)] and closed == [0]
    w, closed = osm.parse_opening_hours("Mo-Fr 09:00-12:00,14:00-18:00; Sa 09:00-12:00; PH off")
    assert w == [(540, 720), (840, 1080)] and closed == [6]
    assert osm.parse_opening_hours("sunrise-sunset") is None


def test_osm_element_becomes_place_with_ticket_and_hours():
    el = {"type": "node", "id": 5, "lat": 1.0, "lon": 2.0, "tags": {"name": "Old Fort", "historic": "fort", "opening_hours": "Mo-Su 09:00-17:00", "fee": "yes", "charge": "100 INR", "wikidata": "Q1"}}
    p = osm.to_place(el, "in")
    assert p.category == "heritage" and p.cost == 100 and p.hours_known and p.priority >= 4
    unnamed = {"type": "node", "id": 6, "lat": 1.0, "lon": 2.0, "tags": {"historic": "fort"}}
    assert osm.to_place(unnamed, "in") is None


def test_unknown_hours_are_flagged_not_hidden():
    el = {"type": "node", "id": 7, "lat": 1.0, "lon": 2.0, "tags": {"name": "Some Beach", "natural": "beach"}}
    p = osm.to_place(el, "in")
    assert not p.hours_known and p.windows


# ---- planning ----
def test_world_plan_from_geocoded_destination():
    it = plan()
    assert it["source"] == "OpenStreetMap" and it["demo"] is True
    stops = [s for d in it["days"] for s in d["stops"]]
    assert len(stops) >= 8
    for d in it["days"]:
        assert d["metrics"]["feasibility"] >= 70, d["warnings"]


def test_duration_units_and_rest_days():
    assert plan(duration={"value": 2, "unit": "weeks"})["request"]["duration"]["unit"] == "weeks"
    it = plan(duration={"value": 2, "unit": "weeks"})
    assert len(it["days"]) == 14
    assert [d["day"] for d in it["days"] if d["kind"] == "rest"] == [7, 14]
    month = plan(duration={"value": 3, "unit": "months"})
    assert len(month["days"]) == 90
    assert sum(1 for d in month["days"] if d["kind"] == "free") > 0  # pool runs out, days become free days


def test_closed_day_respected_with_real_hours():
    it = plan(dest=GOA, start_date="2026-12-22", duration={"value": 1, "unit": "days"})  # Tuesday
    it2 = plan(dest=GOA, start_date="2026-12-21", duration={"value": 1, "unit": "days"})  # Monday: Reis Magos closed
    assert "Reis Magos Fort" not in [s["place"]["name"] for s in it2["days"][0]["stops"]]


def test_price_estimate_uses_range_and_travelers():
    base = plan(travelers=2)["budget"]
    pricey = plan(travelers=2, stay={"tier": "mid", "min_price": 8000, "max_price": 10000})["budget"]
    big = plan(travelers=8)["budget"]
    get = lambda b, k: next(x["total"] for x in b["lines"] if x["key"] == k)
    assert get(pricey, "stay") > get(base, "stay")
    assert get(big, "food") == get(base, "food") * 4
    assert base["total"] == sum(x["total"] for x in base["lines"]) and base["low"] < base["total"] < base["high"]


def test_walk_mode_costs_nothing_and_group_of_eight_is_allowed():
    it = plan(mode="walk", travelers=8)
    assert all(s["leg_before"]["cost"] == 0 for d in it["days"] for s in d["stops"] if s["leg_before"])


def test_fallback_dataset_when_osm_is_empty():
    it = plan(dest=KOL)  # fixtures return no OSM places for Kolkata
    assert it["source"] == "Built-in sample data"


# ---- data endpoints ----
def test_geocode_nearby_guide_stays_transport():
    g = client.get("/api/geocode", params={"q": "Goa"}).json()
    assert g[0]["country_code"] == "in" and g[0]["radius_km"] >= 6
    for kind in ["eat", "toilets", "pharmacy", "rest", "market", "help"]:
        r = client.get("/api/nearby", params={"lat": 15.49, "lng": 73.82, "kind": kind}).json()
        assert r["items"] and r["items"] == sorted(r["items"], key=lambda x: x["distance_m"])
    t = client.get("/api/nearby", params={"lat": 15.49, "lng": 73.82, "kind": "toilets"}).json()["items"]
    assert any(i["tags"].get("female") == "yes" for i in t)
    assert client.get("/api/nearby", params={"lat": 1, "lng": 1, "kind": "bogus"}).status_code == 400

    gd = client.get("/api/guide", params={"name": "Goa", "lat": 15.3, "lng": 74.1, "cc": "in"}).json()
    assert "Eat" in gd["sections"] and "Stay safe" in gd["sections"] and gd["emergency"]["women"].startswith("1091")
    assert {n["topic"] for n in gd["safety_notes"]} >= {"theft", "taxi and tout scams"}
    assert gd["weather"]["days"]

    st = client.get("/api/stays", params={"name": "Goa", "lat": 15.49, "lng": 73.82, "cc": "in", "min_price": 1000, "max_price": 3000, "ac": "ac"}).json()
    assert st["prices"]["levels"]["mid"] > 0 and st["places"] and any("booking.com" in x["url"] for x in st["links"])
    tr = client.get("/api/transport", params={"cc": "in", "lat": 15.49, "lng": 73.82}).json()
    assert any(o["name"] == "IRCTC" and o["phone"] == "14646" for o in tr["options"])


def test_packing_responds_to_weather_and_women_flag():
    hot = [{"max": 33, "min": 24, "rain_pct": 5}]
    p = guide.packing(hot, ["beach"], True, 3)
    assert any("Sunscreen" in x for x in p["In your day bag"]) and "For women travellers" in p
    assert "For women travellers" not in guide.packing(hot, [], False, 3)


# ---- accounts ----
def test_auth_flow_and_trip_privacy():
    r = client.post("/api/auth/signup", json={"name": "Deep", "email": "deep@example.com", "password": "short"})
    assert r.status_code == 400
    r = client.post("/api/auth/signup", json={"name": "Deep", "email": "deep@example.com", "password": "longenough1"})
    assert r.status_code == 200
    h = {"Authorization": "Bearer " + r.json()["token"]}
    assert client.post("/api/auth/signup", json={"name": "D", "email": "DEEP@example.com", "password": "longenough1"}).status_code == 400
    assert client.post("/api/auth/login", json={"email": "deep@example.com", "password": "wrongpass1"}).status_code == 401
    tok = client.post("/api/auth/login", json={"email": "deep@example.com", "password": "longenough1"}).json()["token"]
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer " + tok}).json()["name"] == "Deep"
    assert client.put("/api/auth/settings", json={"theme": "dark"}, headers=h).json() == {"theme": "dark"}

    assert client.get("/api/trips").status_code == 401
    tid = client.post("/api/trips", json={"title": "Goa", "itinerary": plan()}, headers=h).json()["id"]
    assert client.get(f"/api/trips/{tid}", headers=h).json()["title"] == "Goa"

    other = client.post("/api/auth/signup", json={"name": "Eve", "email": "eve@example.com", "password": "longenough1"}).json()["token"]
    assert client.get(f"/api/trips/{tid}", headers={"Authorization": "Bearer " + other}).status_code == 404
    assert client.get("/api/trips", headers={"Authorization": "Bearer " + other}).json() == []
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer " + tok[:-3] + "abc"}).status_code == 401


def test_engine_core_still_repairs_days():
    places, *_ = get_candidates(Destination(**GOA))
    req = TripRequest(destination=Destination(**GOA), duration=Duration(value=2), budget=30000, pace="packed", start_date=date(2026, 12, 21))
    it = build_itinerary(req, places, TravelModel("cab", 1), "t", [])
    assert all(d.metrics.day_end <= PACE["packed"]["end"] for d in it.days)
    heavy = [p for p in places if p.duration >= 120][:4]
    r = simulate(heavy, date(2026, 12, 22), PACE["relaxed"], TravelModel("cab", 1))
    assert any(v.kind == "late_end" for v in r.violations)
