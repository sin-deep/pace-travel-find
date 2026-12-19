from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import fx, geo, guide, nearby, stays, storage, transport
from .engine import build_itinerary
from .http import UpstreamError, fixture_mode
from .models import Itinerary, StayPrefs, TripRequest
from .providers import NoPlaces, get_candidates
from .travel import TravelModel

app = FastAPI(title="Pace API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])

INTERESTS = ["heritage", "culture", "food", "nature", "beach", "mountain", "spiritual", "shopping"]


def _upstream(e: Exception):
    return HTTPException(502, detail=str(e))


# ---------- auth ----------
def current_user(authorization: Optional[str] = Header(None)) -> dict:
    uid = storage.read_token(authorization.split(" ", 1)[1]) if authorization and authorization.lower().startswith("bearer ") else None
    user = storage.get_user(uid) if uid else None
    if not user:
        raise HTTPException(401, detail="Log in to do this.")
    return user


class SignupBody(BaseModel):
    name: str
    email: str
    password: str


class LoginBody(BaseModel):
    email: str
    password: str


@app.post("/api/auth/signup")
def signup(b: SignupBody):
    try:
        u = storage.signup(b.name, b.email, b.password)
    except storage.AuthError as e:
        raise HTTPException(400, detail=str(e))
    return {"token": storage.make_token(u["id"]), "user": u}


@app.post("/api/auth/login")
def login(b: LoginBody):
    try:
        u = storage.login(b.email, b.password)
    except storage.AuthError as e:
        raise HTTPException(401, detail=str(e))
    return {"token": storage.make_token(u["id"]), "user": u}


@app.get("/api/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@app.put("/api/auth/settings")
def put_settings(settings: dict, user: dict = Depends(current_user)):
    if len(str(settings)) > 4000:
        raise HTTPException(400, detail="Settings are too large.")
    return storage.save_settings(user["id"], settings)


# ---------- meta and search ----------
@app.get("/api/meta")
def meta():
    rates, live = fx.inr_per_unit()
    return {"interests": INTERESTS, "demo": fixture_mode(), "fx": rates, "fx_live": live}


@app.get("/api/geocode")
def geocode(q: str = Query(..., min_length=2)):
    try:
        return geo.search(q)
    except UpstreamError as e:
        raise _upstream(e)


@app.get("/api/reverse")
def reverse(lat: float, lng: float):
    try:
        return geo.reverse(lat, lng)
    except UpstreamError as e:
        raise _upstream(e)


# ---------- planning ----------
@app.post("/api/plan", response_model=Itinerary)
def plan(req: TripRequest):
    try:
        places, source, notes, demo = get_candidates(req.destination)
    except NoPlaces as e:
        raise HTTPException(404, detail=str(e))
    it = build_itinerary(req, places, TravelModel(req.mode, req.travelers), source, notes)
    it.demo = demo
    return it


@app.get("/api/guide")
def get_guide(name: str, lat: float, lng: float, cc: str = "", state: str = ""):
    out = guide.build(name, lat, lng, cc, state)
    out["demo"] = fixture_mode()
    return out


@app.get("/api/packing")
def get_packing(lat: float, lng: float, categories: str = "", women: bool = False, days: int = 3):
    try:
        wd = guide.weather(lat, lng)["days"]
    except UpstreamError:
        wd = []
    return guide.packing(wd, [c for c in categories.split(",") if c], women, days)


@app.get("/api/nearby")
def get_nearby(lat: float, lng: float, kind: str = "explore", radius: Optional[int] = None):
    if kind not in nearby.KINDS:
        raise HTTPException(400, detail=f"Unknown kind. Use one of: {', '.join(nearby.KINDS)}")
    try:
        return {"kind": kind, "label": nearby.KINDS[kind][0], "items": nearby.find(kind, lat, lng, radius), "demo": fixture_mode()}
    except UpstreamError as e:
        raise _upstream(e)


@app.get("/api/stays")
def get_stays(name: str, lat: float, lng: float, cc: str = "", tier: str = "mid", min_price: int = 0, max_price: int = 0, ac: str = "any", kind: str = "any",
              checkin: Optional[str] = None, checkout: Optional[str] = None, adults: int = 2, rooms: int = 1):
    try:
        prefs = StayPrefs(tier=tier, min_price=min_price, max_price=max_price, ac=ac, kind=kind)
    except ValueError:
        raise HTTPException(400, detail="Check the room price range and filters.")
    try:
        found = stays.find(lat, lng, prefs)
        err = ""
    except UpstreamError as e:
        found, err = [], str(e)
    return {"prices": stays.price_view(cc, prefs), "places": found, "links": transport.stay_links(name, checkin, checkout, adults, rooms, cc), "error": err, "features": stays.FEATURES, "demo": fixture_mode()}


@app.get("/api/transport")
def get_transport(cc: str = "", lat: Optional[float] = None, lng: Optional[float] = None):
    near = []
    if lat is not None and lng is not None:
        try:
            near = nearby.find("transport", lat, lng, 6000, limit=25)
        except UpstreamError:
            near = []
    return {"options": transport.options(cc), "nearby": near, "emergency": guide.emergency(cc), "note": "Check numbers and fares on the official site before you travel."}


# ---------- saved trips (per account) ----------
class SaveTrip(BaseModel):
    title: str
    itinerary: Itinerary


@app.post("/api/trips")
def save(body: SaveTrip, user: dict = Depends(current_user)):
    return {"id": storage.save_trip(user["id"], body.title.strip() or "Untitled trip", body.itinerary.model_dump(mode="json"))}


@app.get("/api/trips")
def trips(user: dict = Depends(current_user)):
    return storage.list_trips(user["id"])


@app.get("/api/trips/{trip_id}")
def trip(trip_id: int, user: dict = Depends(current_user)):
    t = storage.get_trip(user["id"], trip_id)
    if not t:
        raise HTTPException(404, detail="Trip not found.")
    return t


@app.delete("/api/trips/{trip_id}")
def delete(trip_id: int, user: dict = Depends(current_user)):
    if not storage.delete_trip(user["id"], trip_id):
        raise HTTPException(404, detail="Trip not found.")
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True}


_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
