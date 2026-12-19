"""Transport options with official websites. Phone numbers and emails are included only where they are
widely published and stable. Always confirm on the official site."""
from __future__ import annotations

from urllib.parse import quote

INDIA = [
    {"name": "Indian Railways enquiry", "kind": "train", "website": "https://enquiry.indianrail.gov.in/", "phone": "139", "note": "Train running status and enquiries."},
    {"name": "IRCTC", "kind": "train", "website": "https://www.irctc.co.in/", "phone": "14646", "email": "care@irctc.co.in", "note": "Official train ticket booking."},
    {"name": "redBus", "kind": "bus", "website": "https://www.redbus.in/", "note": "Intercity bus tickets across most states."},
    {"name": "Uber India", "kind": "cab", "website": "https://www.uber.com/in/en/", "note": "App cabs in larger cities."},
    {"name": "Ola", "kind": "cab", "website": "https://www.olacabs.com/", "note": "App cabs and autos in many cities."},
    {"name": "Rapido", "kind": "bike taxi", "website": "https://www.rapido.bike/", "note": "Bike taxis and autos for short rides."},
    {"name": "IndiGo", "kind": "flight", "website": "https://www.goindigo.in/", "note": "Domestic flights."},
    {"name": "Air India", "kind": "flight", "website": "https://www.airindia.com/", "note": "Domestic and international flights."},
    {"name": "ixigo", "kind": "all", "website": "https://www.ixigo.com/", "note": "Compare trains, buses and flights."},
]
GLOBAL = [
    {"name": "Rome2Rio", "kind": "all", "website": "https://www.rome2rio.com/", "note": "Shows every way to get from A to B in almost any country."},
    {"name": "Google Flights", "kind": "flight", "website": "https://www.google.com/travel/flights", "note": "Compare flight prices."},
    {"name": "Skyscanner", "kind": "flight", "website": "https://www.skyscanner.co.in/", "note": "Compare flights and find cheap months."},
    {"name": "Omio", "kind": "train", "website": "https://www.omio.com/", "note": "Trains, buses and flights across Europe and the US."},
    {"name": "Trainline", "kind": "train", "website": "https://www.thetrainline.com/", "note": "Train tickets in the UK and Europe."},
    {"name": "Eurail", "kind": "train", "website": "https://www.eurail.com/", "note": "Rail passes for Europe."},
    {"name": "FlixBus", "kind": "bus", "website": "https://www.flixbus.com/", "note": "Cheap buses across Europe and parts of the US."},
    {"name": "12Go", "kind": "all", "website": "https://12go.asia/", "note": "Trains, buses and ferries in South-East Asia."},
    {"name": "Uber", "kind": "cab", "website": "https://www.uber.com/", "note": "Rides in many countries."},
    {"name": "Bolt", "kind": "cab", "website": "https://bolt.eu/", "note": "Rides in Europe and Africa."},
    {"name": "Grab", "kind": "cab", "website": "https://www.grab.com/", "note": "Rides in South-East Asia."},
]
BY_COUNTRY = {
    "us": [{"name": "Amtrak", "kind": "train", "website": "https://www.amtrak.com/", "note": "Intercity trains."}],
    "gb": [{"name": "National Rail", "kind": "train", "website": "https://www.nationalrail.co.uk/", "note": "Train times and tickets."}, {"name": "Transport for London", "kind": "metro", "website": "https://tfl.gov.uk/", "note": "Tube, bus and rail in London."}],
    "jp": [{"name": "Japan Travel by Navitime", "kind": "all", "website": "https://japantravel.navitime.com/", "note": "Routes and timetables across Japan."}],
    "sg": [{"name": "SG Public Transport", "kind": "metro", "website": "https://www.lta.gov.sg/", "note": "MRT and buses."}],
}
SEA = {"th", "vn", "id", "my", "sg", "kh", "la", "ph", "mm"}


def options(cc: str) -> list[dict]:
    cc = (cc or "").lower()
    out = []
    if cc == "in":
        out += INDIA
    out += BY_COUNTRY.get(cc, [])
    for g in GLOBAL:
        if g["name"] in ("Grab", "12Go") and cc not in SEA:
            continue
        if g["name"] in ("Omio", "Trainline", "Eurail", "FlixBus", "Bolt") and cc in ("in", "th", "vn", "id", "my", "sg", "jp", "cn", "kr"):
            continue
        out.append(g)
    return out


def stay_links(name: str, checkin: str | None, checkout: str | None, adults: int, rooms: int, cc: str) -> list[dict]:
    q = quote(name)
    dates_b = f"&checkin={checkin}&checkout={checkout}" if checkin and checkout else ""
    dates_a = f"?checkin={checkin}&checkout={checkout}&adults={adults}" if checkin and checkout else f"?adults={adults}"
    links = [
        {"name": "Booking.com", "url": f"https://www.booking.com/searchresults.html?ss={q}{dates_b}&group_adults={adults}&no_rooms={rooms}", "note": "Hotels, guest houses, apartments."},
        {"name": "Airbnb", "url": f"https://www.airbnb.com/s/{q}/homes{dates_a}", "note": "Homestays and apartments, good for longer stays."},
        {"name": "Hostelworld", "url": f"https://www.hostelworld.com/s?q={q}", "note": "Dorms and budget stays, some with women-only dorms."},
        {"name": "Google Hotels", "url": f"https://www.google.com/travel/hotels/{q}", "note": "Compares prices across sites."},
    ]
    if (cc or "").lower() == "in":
        links.insert(1, {"name": "OYO", "url": f"https://www.oyorooms.com/search?location={q}", "note": "Budget rooms across India."})
        links.insert(2, {"name": "MakeMyTrip Hotels", "url": "https://www.makemytrip.com/hotels/", "note": "Hotels across India."})
    return links
