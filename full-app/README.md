# Pace: trip plans that fit inside a real day

Plan a trip to almost any place on Earth. Pace picks places from OpenStreetMap, spreads them over your days,
then checks the clock: travel time, rest buffers, lunch, opening hours and closed days. Days that do not work are
repaired (stop moved, swapped, or dropped with a reason). It also shows what the trip costs, what to pack, where the
nearest washroom is, and where to stay.

Stack: FastAPI + SQLite (backend), React + Vite + Leaflet (frontend). No API keys needed.

## Run it

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                                      # 13 tests, no internet needed
export HTTP_USER_AGENT="Pace (you@example.com)"          # Nominatim asks for a real contact
uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev                                              # http://localhost:5173
```

Single-server mode: `npm run build` in `frontend`, then open http://localhost:8000.

Try without internet: start the backend with `FIXTURE_MODE=1`. It answers from built-in samples for Goa (plus the
Kolkata and Jaipur dataset) and shows a "Demo mode" banner.

## What is in it

| Area | What it does |
| --- | --- |
| Accounts | Sign up and log in (scrypt password hashing, signed tokens). Trips and settings belong to the account. |
| Plan | Search any place (Nominatim). 1 to 90 days, in days, weeks or months. 1 to 30 travellers. Every 7th day is a rest day on long trips. |
| Itinerary | Day ruler drawn to scale, per-day map, hours-unverified flags, tick-off checklist, rain plan, "left out and why". |
| Costs | Stay, food, drinks, local transport, entry fees, extras. Likely range, per person, per day, vs your budget. Currency switch. |
| Local guide | Weather, local food, markets, manners, safety, health, SIM (Wikivoyage), country basics. |
| Pack and tickets | Packing list from the forecast and the places in the plan, women's list, tickets to book. |
| Near me | Live GPS (or a searched place): things to see, eat, rest, markets, ATMs, transport. List and map. |
| Women | Washrooms (women's / unisex tags), pharmacies and supermarkets (for pads), police and hospitals, emergency numbers, safety notes, share-location button, what to carry. |
| Stays | Your price range per night, AC or non-AC, type, amenities. Typical price levels for the country, stays from OpenStreetMap, booking links. |
| Transport | Official sites, phone and email where they are stable, stations and stands nearby, emergency numbers. |
| Customise | Light, dark or auto theme, accent colour, text size, animations on or off, currency, miles or km, Celsius or Fahrenheit. |

## Data sources (all free, no key)

OpenStreetMap (Nominatim, Overpass), Wikivoyage and Wikipedia text (CC BY-SA), Open-Meteo, REST Countries, Frankfurter exchange rates.
Responses are cached in `cache.db`. Please keep the attribution in the footer.

## Honest limits

- **Not run against the live internet during development.** The build environment blocked these sites. The parsers, planner and every endpoint are tested against sample responses shaped like the real APIs. Expect to fix small surprises on first live run. The OpenStreetMap queries are the most likely place.
- **Live room prices and availability do not exist in free data.** Stay costs use typical levels per country and your range. Use the booking links for real rates.
- **There is no crime statistic.** The safety section shows what the local travel guide says plus official advisory links. It does not invent a risk score.
- **Opening hours** come from OpenStreetMap where tagged. Otherwise a typical window is used and the place is marked "hours unverified".
- **Prices** are rough tier-based estimates. Phone numbers and emergency numbers are kept to ones that are widely published, but confirm them before you travel.
- Map coverage and tagging vary a lot between countries. Small towns may return few places.
- Optional Google Distance Matrix is supported with `GOOGLE_MAPS_API_KEY` but was never run live.
- Passwords and tokens are standard-library based and fine for a portfolio. Add HTTPS, rate limiting and email verification before real users.

## Layout

```
backend/app   engine.py (day clock + repair), osm.py (OSM -> places, opening hours), prices.py, guide.py,
              nearby.py, stays.py, transport.py, storage.py (accounts), http.py (cache + fixtures), main.py
frontend/src  App.jsx (menu, views), PlanView.jsx, Views.jsx (near, women, stays, transport, trips),
              Where.jsx (GPS + nearby list/map), MapView.jsx (Leaflet), Dialogs.jsx (login, customise)
```

## Resume bullets

- Built a full-stack trip planner (FastAPI, React, SQLite) with accounts, worldwide destination search and live-location nearby search over OpenStreetMap.
- Wrote a constraint engine that simulates each day's clock and repairs infeasible days, with 13 automated tests against recorded-shape API fixtures.
- Designed a transparent estimate model (country price tiers, live FX, user price range) and a safety section that cites sources instead of inventing scores.
