"""Travel time and cost between places.

Default is an offline estimate (haversine distance with a detour factor and an
average city speed). If GOOGLE_MAPS_API_KEY is set, `prefetch` fills a real
Distance Matrix and the estimate is only used for pairs it could not fetch.
"""
from __future__ import annotations

import math
import os
from itertools import product

import httpx

from .models import Leg, Mode, Place

SPEED_KMH = {"cab": 24.0, "transit": 16.0, "walk": 4.5}
FIXED_MIN = {"cab": 6, "transit": 12, "walk": 0}  # pickup / waiting time
DETOUR = 1.35  # road distance is longer than the straight line


def haversine_km(a: Place, b: Place) -> float:
    r = 6371.0
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dphi = p2 - p1
    dl = math.radians(b.lng - a.lng)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


class TravelModel:
    def __init__(self, mode: Mode, travelers: int):
        self.mode = mode
        self.travelers = travelers
        self._cache: dict[tuple[str, str], Leg] = {}
        self._matrix: dict[tuple[str, str], tuple[int, float]] = {}
        self.used_google = False

    def leg(self, a: Place, b: Place) -> Leg:
        key = (a.id, b.id)
        hit = self._cache.get(key)
        if hit:
            return hit
        if key in self._matrix:
            minutes, km = self._matrix[key]
        else:
            km = round(haversine_km(a, b) * DETOUR, 1)
            minutes = round(km / SPEED_KMH[self.mode] * 60) + FIXED_MIN[self.mode]
        leg = Leg(minutes=minutes, km=km, cost=self._cost(km), mode=self.mode)
        self._cache[key] = leg
        return leg

    def _cost(self, km: float) -> int:
        if self.mode == "walk":
            return 0
        if self.mode == "cab":
            cabs = math.ceil(self.travelers / 4)
            return round(cabs * (40 + 14 * km))
        return round(self.travelers * (10 + 2 * km))

    def prefetch(self, places: list[Place]) -> None:
        """Fill the matrix from Google Distance Matrix (10x10 chunks, API limit)."""
        key = os.getenv("GOOGLE_MAPS_API_KEY")
        if not key or len(places) < 2:
            return
        gmode = "driving" if self.mode == "cab" else "transit"
        try:
            with httpx.Client(timeout=10) as client:
                for i in range(0, len(places), 10):
                    for j in range(0, len(places), 10):
                        origins, dests = places[i : i + 10], places[j : j + 10]
                        resp = client.get(
                            "https://maps.googleapis.com/maps/api/distancematrix/json",
                            params={
                                "origins": "|".join(f"{p.lat},{p.lng}" for p in origins),
                                "destinations": "|".join(f"{p.lat},{p.lng}" for p in dests),
                                "mode": gmode,
                                "key": key,
                            },
                        ).json()
                        if resp.get("status") != "OK":
                            return
                        for (o, d), el in zip(
                            product(origins, dests),
                            (e for row in resp["rows"] for e in row["elements"]),
                        ):
                            if el.get("status") == "OK":
                                self._matrix[(o.id, d.id)] = (
                                    round(el["duration"]["value"] / 60),
                                    round(el["distance"]["value"] / 1000, 1),
                                )
            self.used_google = bool(self._matrix)
        except (httpx.HTTPError, KeyError, ValueError):
            self._matrix.clear()
            self.used_google = False
