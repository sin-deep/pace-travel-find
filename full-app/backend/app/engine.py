"""The pace and transit-buffer engine.

Flow: score places -> cluster by area into days -> find the best visiting order
for each day -> simulate the clock (travel, buffers, lunch, opening hours) ->
if a day is infeasible, try moving the offending stop to another day, and drop
it only as a last resort -> refill spare time from the reserve list.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import permutations
from typing import Optional

from .models import (
    Duration,
    WEEKDAYS,
    Block,
    DayPlan,
    Dropped,
    Itinerary,
    Metrics,
    Place,
    RainSwap,
    StopOut,
    TripRequest,
)
from . import prices
from .travel import TravelModel, haversine_km

H = 60
PACE = {
    "relaxed": dict(max_stops=3, buffer=25, ratio=0.22, start=10 * H, end=18 * H),
    "balanced": dict(max_stops=4, buffer=15, ratio=0.30, start=9 * H + 30, end=19 * H),
    "packed": dict(max_stops=6, buffer=8, ratio=0.40, start=8 * H + 30, end=20 * H + 30),
}
LUNCH_FROM = 12 * H + 15
LUNCH_MIN = 50
MAX_ITER = 200


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


@dataclass
class Violation:
    place_id: str
    kind: str  # closed_day | closes_before | late_end | transit_heavy
    msg: str


@dataclass
class SimResult:
    stops: list[StopOut]
    lunch: Optional[Block]
    metrics: Metrics
    violations: list[Violation]


def _first_fit(p: Place, t: int) -> Optional[int]:
    for open_, close in sorted(p.windows):
        start = max(t, open_)
        if start + p.duration <= close:
            return start
    return None


def simulate(order: list[Place], on: Optional[date], cfg: dict, travel: TravelModel) -> SimResult:
    t = cfg["start"]
    prev: Optional[Place] = None
    stops: list[StopOut] = []
    lunch: Optional[Block] = None
    viol: list[Violation] = []
    transit = wait_total = buf_total = visit = 0
    weekday = on.weekday() if on else None

    for i, p in enumerate(order):
        if lunch is None and t >= LUNCH_FROM:
            lunch = Block(start=t, end=t + LUNCH_MIN)
            t += LUNCH_MIN
        leg = None
        if prev is not None:
            leg = travel.leg(prev, p)
            t += leg.minutes
            transit += leg.minutes
        arrive = t
        start = arrive
        if weekday is not None and weekday in p.closed_days:
            viol.append(Violation(p.id, "closed_day", f"{p.name} is closed on {WEEKDAYS[weekday]}s."))
        else:
            fit = _first_fit(p, arrive)
            if fit is None:
                viol.append(
                    Violation(p.id, "closes_before", f"{p.name} will be closed by {hhmm(arrive)} or before you finish.")
                )
            else:
                start = fit
        wait = start - arrive
        wait_total += wait
        depart = start + p.duration
        visit += p.duration
        buf = 0 if i == len(order) - 1 else cfg["buffer"]
        buf_total += buf
        stops.append(StopOut(place=p, leg_before=leg, arrive=arrive, start=start, depart=depart, wait=wait, buffer_after=buf))
        t = depart + buf
        prev = p

    end = stops[-1].depart if stops else cfg["start"]
    span = max(end - cfg["start"], 1)
    ratio = transit / span if stops else 0.0

    if stops and end > cfg["end"]:
        viol.append(
            Violation(stops[-1].place.id, "late_end", f"Day runs until {hhmm(end)}, past your {hhmm(cfg['end'])} limit.")
        )
    if len(stops) > 1 and ratio > cfg["ratio"]:
        worst = max((s for s in stops if s.leg_before), key=lambda s: s.leg_before.minutes)
        viol.append(
            Violation(worst.place.id, "transit_heavy", f"{round(ratio * 100)}% of this day is spent travelling.")
        )

    score = 100 - 30 * len(viol) - 5 * sum(1 for s in stops if s.wait > 45)
    score -= round(max(0.0, ratio - cfg["ratio"] * 0.7) * 40)
    metrics = Metrics(
        day_start=cfg["start"],
        day_end=end,
        visit_min=visit,
        transit_min=transit,
        buffer_min=buf_total,
        wait_min=wait_total,
        transit_ratio=round(ratio, 2),
        feasibility=max(0, min(100, score)),
    )
    return SimResult(stops, lunch, metrics, viol)


def best_order(places: list[Place], on: Optional[date], cfg: dict, travel: TravelModel) -> list[Place]:
    if len(places) <= 2:
        # still try both orders so opening hours decide
        cands = list(permutations(places))
    elif len(places) <= 6:
        cands = permutations(places)
    else:
        cands = [tuple(_nearest_neighbour(places, travel))]
    best, best_key = list(places), None
    for order in cands:
        r = simulate(list(order), on, cfg, travel)
        key = (len(r.violations), r.metrics.transit_min + r.metrics.wait_min)
        if best_key is None or key < best_key:
            best, best_key = list(order), key
    return best


def _nearest_neighbour(places: list[Place], travel: TravelModel) -> list[Place]:
    left = sorted(places, key=lambda p: min(w[0] for w in p.windows))
    out = [left.pop(0)]
    while left:
        nxt = min(left, key=lambda p: travel.leg(out[-1], p).minutes)
        left.remove(nxt)
        out.append(nxt)
    return out


def _score(p: Place, interests: list[str]) -> float:
    return p.priority * 2 + (4 if p.category in interests else 0)


def _cluster(places: list[Place], k: int, cap: int) -> list[list[Place]]:
    if not places:
        return [[] for _ in range(k)]
    lat0 = math.radians(sum(p.lat for p in places) / len(places))

    def xy(p: Place) -> tuple[float, float]:
        return (p.lng * math.cos(lat0), p.lat)

    def d(a, b) -> float:
        return math.dist(a, b)

    pts = {p.id: xy(p) for p in places}
    centers = [pts[places[0].id]]
    while len(centers) < min(k, len(places)):
        far = max(places, key=lambda p: min(d(pts[p.id], c) for c in centers))
        centers.append(pts[far.id])
    while len(centers) < k:
        centers.append(centers[0])

    groups: list[list[Place]] = [[] for _ in range(k)]
    for _ in range(8):
        groups = [[] for _ in range(k)]
        for p in places:
            groups[min(range(k), key=lambda i: d(pts[p.id], centers[i]))].append(p)
        for i, g in enumerate(groups):
            if g:
                centers[i] = (sum(pts[p.id][0] for p in g) / len(g), sum(pts[p.id][1] for p in g) / len(g))

    while True:
        big = next((i for i, g in enumerate(groups) if len(g) > cap), None)
        if big is None:
            break
        mover = max(groups[big], key=lambda p: d(pts[p.id], centers[big]))
        room = [i for i, g in enumerate(groups) if len(g) < cap and i != big]
        if not room:
            break
        groups[big].remove(mover)
        groups[min(room, key=lambda i: d(pts[mover.id], centers[i]))].append(mover)
    groups.sort(key=lambda g: -sum(p.priority for p in g))
    return groups


def _rain_plan(days: list[DayPlan], reserve: list[Place], travel: TravelModel) -> list[RainSwap]:
    swaps: list[RainSwap] = []
    used: set[str] = set()
    for d in days:
        wd = d.date.weekday() if d.date else None
        for s in d.stops:
            p = s.place
            if p.indoor:
                continue
            options = [
                r
                for r in reserve
                if r.indoor and r.id not in used and (wd is None or wd not in r.closed_days)
                and haversine_km(p, r) <= 8
            ]
            if not options:
                continue
            alt = min(options, key=lambda r: haversine_km(p, r))
            used.add(alt.id)
            swaps.append(
                RainSwap(
                    outdoor_id=p.id,
                    outdoor_name=p.name,
                    day=d.day,
                    alternative=alt,
                    extra_km=round(haversine_km(p, alt) * 1.35, 1),
                )
            )
    return swaps


def build_itinerary(
    req: TripRequest, candidates: list[Place], travel: TravelModel, source: str, notes: list[str] | None = None
) -> Itinerary:
    full_req = req
    total = req.days
    rest_idx = {i for i in range(total) if total >= 8 and (i + 1) % 7 == 0}
    active_idx = [i for i in range(total) if i not in rest_idx]
    req = full_req.model_copy(update={"duration": Duration(value=len(active_idx), unit="days")})
    cfg = PACE[req.pace]
    notes = list(notes or [])
    if req.start_date is None:
        notes.append("Add a start date to check which places are closed on which day.")
    all_dates: list[Optional[date]] = [(full_req.start_date + timedelta(days=i)) if full_req.start_date else None for i in range(total)]
    dates: list[Optional[date]] = [all_dates[i] for i in active_idx]
    if rest_idx:
        notes.append(f"Every 7th day is a rest day, so a long trip stays enjoyable.")

    ranked = sorted(candidates, key=lambda p: -_score(p, req.interests))
    capacity = req.days * cfg["max_stops"]
    chosen, reserve = ranked[:capacity], ranked[capacity:]
    travel.prefetch(ranked)

    groups = _cluster(chosen, req.days, cfg["max_stops"])
    days: list[list[Place]] = [best_order(g, dates[i], cfg, travel) for i, g in enumerate(groups)]
    dropped: list[Dropped] = []

    def sim(i: int) -> SimResult:
        return simulate(days[i], dates[i], cfg, travel)

    for _ in range(MAX_ITER):
        target = next((i for i in range(req.days) if days[i] and sim(i).violations), None)
        if target is None:
            break
        res = sim(target)
        v = res.violations[0]
        victim = next(p for p in days[target] if p.id == v.place_id)
        # 1) try to move it to another day where it fits cleanly
        options = []
        for j in range(req.days):
            if j == target or len(days[j]) >= cfg["max_stops"]:
                continue
            trial = best_order(days[j] + [victim], dates[j], cfg, travel)
            r = simulate(trial, dates[j], cfg, travel)
            if not r.violations:
                options.append((r.metrics.transit_min, j, trial))
        if options:
            _, j, trial = min(options, key=lambda o: o[0])
            days[target] = best_order([p for p in days[target] if p.id != victim.id], dates[target], cfg, travel)
            days[j] = trial
            continue
        # 1b) swap with a clearly less important stop on a full day
        swaps = []
        for j in range(req.days):
            if j == target or len(days[j]) < cfg["max_stops"]:
                continue
            weakest = min(days[j], key=lambda p: p.priority)
            if weakest.priority >= victim.priority:
                continue
            rest = [p for p in days[j] if p.id != weakest.id]
            trial = best_order(rest + [victim], dates[j], cfg, travel)
            r = simulate(trial, dates[j], cfg, travel)
            if not r.violations:
                swaps.append((weakest.priority, r.metrics.transit_min, j, trial, weakest))
        if swaps:
            _, _, j, trial, weakest = min(swaps, key=lambda s: (s[0], s[1]))
            days[target] = best_order([p for p in days[target] if p.id != victim.id], dates[target], cfg, travel)
            days[j] = trial
            dropped.append(
                Dropped(
                    place=weakest,
                    reason=f"Day {j + 1}: swapped out to make room for {victim.name}, a higher-priority stop that could not stay on Day {target + 1}.",
                )
            )
            continue
        # 2) drop: the offender if its own opening is the problem, else the least important stop
        if v.kind in ("closed_day", "closes_before"):
            out = victim
        else:
            out = min(days[target], key=lambda p: (p.priority, -max((travel.leg(q, p).minutes for q in days[target] if q is not p), default=0)))
        days[target] = best_order([p for p in days[target] if p.id != out.id], dates[target], cfg, travel)
        reason = v.msg if out.id == victim.id else f"Dropped to keep Day {target + 1} realistic. {v.msg}"
        dropped.append(Dropped(place=out, reason=f"Day {target + 1}: {reason} No other day had room for it."))

    # refill spare capacity from the reserve
    for p in list(reserve):
        fits = []
        for j in range(req.days):
            if len(days[j]) >= cfg["max_stops"]:
                continue
            trial = best_order(days[j] + [p], dates[j], cfg, travel)
            r = simulate(trial, dates[j], cfg, travel)
            if not r.violations:
                fits.append((r.metrics.transit_min, j, trial))
        if fits:
            _, j, trial = min(fits, key=lambda f: f[0])
            days[j] = trial
            reserve.remove(p)

    plans: list[DayPlan] = []
    for i in range(req.days):
        r = simulate(days[i], dates[i], cfg, travel) if days[i] else None
        if r is None:
            m = Metrics(day_start=cfg["start"], day_end=cfg["start"], visit_min=0, transit_min=0, buffer_min=0, wait_min=0, transit_ratio=0, feasibility=100)
            plans.append(DayPlan(day=i + 1, date=dates[i], stops=[], metrics=m, warnings=["Nothing fits on this day. Try a slower pace off, or fewer interests."]))
            continue
        warns = [v.msg for v in r.violations]
        warns += [f"Wait of {s.wait} min at {s.place.name} until it opens." for s in r.stops if s.wait > 45]
        plans.append(DayPlan(day=i + 1, date=dates[i], stops=r.stops, lunch=r.lunch, metrics=r.metrics, warnings=warns))

    merged: list[DayPlan] = []
    k = 0
    free_hint = "Nothing new to see within reach. Slow day: a long breakfast, a market walk, a cafe, laundry or a day trip."
    for i in range(total):
        if i in rest_idx:
            m = Metrics(day_start=cfg["start"], day_end=cfg["start"], visit_min=0, transit_min=0, buffer_min=0, wait_min=0, transit_ratio=0, feasibility=100)
            merged.append(DayPlan(day=i + 1, date=all_dates[i], kind="rest", hint="Rest day: sleep in, slow breakfast, laundry, a short walk nearby.", stops=[], metrics=m))
            continue
        d = plans[k]
        k += 1
        merged.append(d.model_copy(update={"day": i + 1, "date": all_dates[i], "kind": "active" if d.stops else "free", "hint": "" if d.stops else free_hint, "warnings": [] if not d.stops else d.warnings}))
    budget = prices.estimate(full_req, merged)
    if budget.over_by:
        notes.append(f"Estimated cost is Rs {budget.over_by} over your budget. Pick a cheaper stay, fewer paid places or a shorter trip.")
    return Itinerary(
        request=full_req,
        source=source,
        days=merged,
        dropped=dropped,
        budget=budget,
        rain_plan=_rain_plan(merged, reserve, travel),
        notes=notes + (["Travel times come from Google Distance Matrix."] if travel.used_google else ["Travel times are estimated from distance."]),
    )
