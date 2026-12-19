from __future__ import annotations

import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

Pace = Literal["relaxed", "balanced", "packed"]
Mode = Literal["cab", "transit", "walk"]
StayTier = Literal["dorm", "budget", "mid", "comfort", "luxury"]

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MAX_DAYS = 90


class Place(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    category: str
    duration: int = Field(gt=0, le=600, description="minutes spent at the place")
    windows: list[tuple[int, int]] = Field(description="open windows, minutes since midnight")
    closed_days: list[int] = Field(default_factory=list, description="0=Mon .. 6=Sun")
    cost: int = Field(0, ge=0, description="entry or spend per person, INR")
    priority: int = Field(3, ge=1, le=5)
    indoor: bool = False
    note: str = ""
    hours_known: bool = True
    ticket: str = ""
    website: str = ""


class Destination(BaseModel):
    name: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    country: str = ""
    country_code: str = ""
    kind: str = "city"
    radius_km: float = Field(10, ge=1, le=60)


class Duration(BaseModel):
    value: int = Field(ge=1, le=90)
    unit: Literal["days", "weeks", "months"] = "days"

    @property
    def total_days(self) -> int:
        return min(MAX_DAYS, self.value * {"days": 1, "weeks": 7, "months": 30}[self.unit])


class StayPrefs(BaseModel):
    tier: StayTier = "mid"
    min_price: int = Field(0, ge=0, description="INR per room per night, 0 = no limit")
    max_price: int = Field(0, ge=0)
    ac: Literal["any", "ac", "non_ac"] = "any"
    kind: Literal["any", "dorm", "room", "hotel", "homestay", "apartment"] = "any"
    amenities: list[str] = Field(default_factory=list)


class TripRequest(BaseModel):
    destination: Destination
    duration: Duration = Duration(value=3, unit="days")
    budget: int = Field(gt=0, description="total trip budget in INR for the whole group")
    travelers: int = Field(1, ge=1, le=30)
    pace: Pace = "balanced"
    mode: Mode = "cab"
    interests: list[str] = Field(default_factory=list)
    start_date: Optional[dt.date] = None
    stay: StayPrefs = StayPrefs()

    @property
    def days(self) -> int:
        return self.duration.total_days

    @model_validator(mode="after")
    def _range(self):
        if self.stay.max_price and self.stay.min_price > self.stay.max_price:
            raise ValueError("Minimum room price is higher than the maximum.")
        return self


class Leg(BaseModel):
    minutes: int
    km: float
    cost: int
    mode: Mode


class Block(BaseModel):
    start: int
    end: int


class StopOut(BaseModel):
    place: Place
    leg_before: Optional[Leg] = None
    arrive: int
    start: int
    depart: int
    wait: int = 0
    buffer_after: int = 0


class Metrics(BaseModel):
    day_start: int
    day_end: int
    visit_min: int
    transit_min: int
    buffer_min: int
    wait_min: int
    transit_ratio: float
    feasibility: int


class DayPlan(BaseModel):
    day: int
    date: Optional[dt.date] = None
    kind: Literal["active", "rest", "free"] = "active"
    hint: str = ""
    stops: list[StopOut]
    lunch: Optional[Block] = None
    metrics: Metrics
    warnings: list[str] = Field(default_factory=list)


class Dropped(BaseModel):
    place: Place
    reason: str


class BudgetLine(BaseModel):
    key: str
    label: str
    total: int
    per_person: int
    note: str = ""


class BudgetSplit(BaseModel):
    tier: str
    lines: list[BudgetLine]
    total: int
    low: int
    high: int
    per_day: int
    per_person: int
    budget: int
    over_by: int
    assumptions: list[str]
    fx_live: bool = False


class RainSwap(BaseModel):
    outdoor_id: str
    outdoor_name: str
    day: int
    alternative: Place
    extra_km: float


class Itinerary(BaseModel):
    request: TripRequest
    source: str
    days: list[DayPlan]
    dropped: list[Dropped]
    budget: BudgetSplit
    rain_plan: list[RainSwap]
    notes: list[str]
    demo: bool = False
