"""Rough price model. Countries are grouped into five price tiers, each with typical daily costs in USD,
converted to INR with a live rate when available. These are planning estimates, not quotes."""
from __future__ import annotations

import math

from . import fx
from .models import BudgetLine, BudgetSplit, DayPlan, TripRequest

TIER_OF = {}
for tier, codes in {
    1: "in np vn id lk eg kh la mm bd pk ph bt mn uz kg tj et ng gh ug tz",
    2: "th tr mx my cn co pe ge ma jo tn bg ro rs al ar br za ba mk me ua md bo ec gt sv ke",
    3: "pt gr pl cz hu hr cl kr cr ee lv lt sk tw cy mt om sa ru by uy pa",
    4: "gb fr de it es nl be at ie jp us ca au nz ae qa fi se il kw bh hk",
    5: "ch no is dk sg mv lu mc li bm",
}.items():
    for c in codes.split():
        TIER_OF[c] = tier
DEFAULT_TIER = 3

# per room per night in USD (dorm is per bed): dorm, budget, mid, comfort, luxury
STAY_USD = {1: (7, 16, 38, 85, 180), 2: (11, 26, 60, 125, 260), 3: (17, 42, 95, 190, 380), 4: (28, 70, 150, 300, 600), 5: (45, 110, 230, 450, 900)}
STAY_ORDER = ["dorm", "budget", "mid", "comfort", "luxury"]
# per person per day in USD: food, drinks and water, local commute, misc (SIM, tips, laundry, souvenirs)
DAILY_USD = {1: (7, 2, 3, 4), 2: (12, 3, 5, 6), 3: (20, 5, 8, 10), 4: (35, 9, 14, 16), 5: (55, 14, 20, 25)}
ENTRY_FACTOR = {1: 0.4, 2: 0.7, 3: 1.0, 4: 1.6, 5: 2.2}
AMENITY_UPLIFT = {"breakfast": 0.08, "kitchen": 0.12, "private_bathroom": 0.08, "pool": 0.15}


def tier_for(cc: str) -> int:
    return TIER_OF.get((cc or "").lower(), DEFAULT_TIER)


def entry_factor(cc: str) -> float:
    return ENTRY_FACTOR[tier_for(cc)]


def stay_levels_inr(cc: str) -> dict[str, int]:
    rate = fx.usd_inr()
    return {name: round(usd * rate / 50) * 50 for name, usd in zip(STAY_ORDER, STAY_USD[tier_for(cc)])}


def nightly_rate_inr(req: TripRequest) -> tuple[int, str]:
    """Price per room per night (per bed for dorms) and where it came from."""
    s = req.stay
    if s.max_price or s.min_price:
        if s.min_price and s.max_price:
            return round((s.min_price + s.max_price) / 2), "the middle of your price range"
        return (round(s.max_price * 0.8), "80% of your maximum") if s.max_price else (round(s.min_price * 1.2), "120% of your minimum")
    base = stay_levels_inr(req.destination.country_code)[s.tier]
    uplift = sum(AMENITY_UPLIFT.get(a, 0) for a in s.amenities)
    if s.ac == "ac" and s.tier in ("dorm", "budget", "mid"):
        uplift += 0.18
    elif s.ac == "non_ac" and s.tier in ("budget", "mid"):
        uplift -= 0.12
    return round(base * (1 + uplift)), f"typical {s.tier} price for this country"


def estimate(req: TripRequest, plans: list[DayPlan]) -> BudgetSplit:
    rates, live = fx.inr_per_unit()
    usd = rates["USD"]
    tier = tier_for(req.destination.country_code)
    food_u, drink_u, commute_u, misc_u = DAILY_USD[tier]
    n, days = req.travelers, req.days
    nights = max(days - 1, 0)
    rooms = math.ceil(n / 2)

    rate, source = nightly_rate_inr(req)
    dorm = req.stay.tier == "dorm" and not (req.stay.min_price or req.stay.max_price) or req.stay.kind == "dorm"
    stay = rate * (n if dorm else rooms) * nights
    discount_note = ""
    if days >= 30 and stay:
        stay = round(stay * 0.75)
        discount_note = " Monthly stays are usually discounted, so 25% was taken off."
    food = round(food_u * usd * n * days)
    drinks = round(drink_u * usd * n * days)
    legs = sum(s.leg_before.cost for d in plans for s in d.stops if s.leg_before)
    active = sum(1 for d in plans if d.stops)
    transport = legs + round(commute_u * 0.5 * usd * n * active)
    activities = sum(s.place.cost for d in plans for s in d.stops) * n
    misc = round(misc_u * usd * n * days)

    lines = [
        BudgetLine(key="stay", label="Stay", total=stay, per_person=round(stay / n), note=(f"{nights} night(s), Rs {rate} per {'bed' if dorm else 'room'} per night from {source}." if nights else "Day trip, no stay.") + discount_note),
        BudgetLine(key="food", label="Food", total=food, per_person=round(food / n), note=f"Rs {round(food_u * usd)} per person per day for local meals."),
        BudgetLine(key="drinks", label="Water, tea and drinks", total=drinks, per_person=round(drinks / n), note=f"Rs {round(drink_u * usd)} per person per day."),
        BudgetLine(key="transport", label="Local transport", total=transport, per_person=round(transport / n), note="Rides between stops plus getting to and from where you stay. Intercity travel is not included."),
        BudgetLine(key="activities", label="Entry fees", total=activities, per_person=round(activities / n), note="Tickets for the places in your plan."),
        BudgetLine(key="misc", label="Extras", total=misc, per_person=round(misc / n), note="SIM or data, tips, laundry, small shopping."),
    ]
    total = sum(x.total for x in lines)
    return BudgetSplit(
        tier=["Very low", "Low", "Medium", "High", "Very high"][tier - 1] + " cost country",
        lines=lines,
        total=total,
        low=round(total * 0.8),
        high=round(total * 1.25),
        per_day=round(total / days),
        per_person=round(total / n),
        budget=req.budget,
        over_by=max(0, total - req.budget),
        assumptions=[
            f"Prices come from a typical-cost table for this country, converted at 1 USD = Rs {usd:.0f}" + (" (live rate)." if live else " (fallback rate, live rate was not available)."),
            "Real prices vary by season and by how you travel. The low and high figures show a likely range.",
        ],
        fx_live=live,
    )
