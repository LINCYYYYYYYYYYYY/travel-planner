"""Map, place and photo sources: LocationIQ, Foursquare and Unsplash with keys; Open-Meteo weather and
Wikipedia without. Answers are cached in memory and in the api_cache table (see cache.py)."""

import asyncio
import itertools
import math
import re
from contextlib import suppress
from typing import Any, NamedTuple
from urllib.parse import quote

import httpx

from app.config import settings
from app.schemas_plan import (
    DayWeather,
    HeroPhoto,
    Interest,
    Location,
    SightPlace,
    Stay,
    Tier,
)
from app.services import cache
from app.services.india import ROAD_FACTOR, STAY_PRICES, classify_named_stay, haversine_km, stay_price
from app.services.regions import match_regions

FORECAST = "https://api.open-meteo.com/v1/forecast"
LIQ_AUTOCOMPLETE = "https://api.locationiq.com/v1/autocomplete"
LIQ_DIRECTIONS = "https://us1.locationiq.com/v1/directions/driving"
FSQ_SEARCH = "https://places-api.foursquare.com/places/search"
FSQ_VERSION = "2025-06-17"
UNSPLASH = "https://api.unsplash.com/search/photos"
UNSPLASH_REF = "?utm_source=yatra&utm_medium=referral"
WIKI = "https://en.wikipedia.org/api/rest_v1/page/summary/"

STAY_RADIUS_M = 8000
SIGHT_RADIUS_M = 12000
SIGHT_LIMIT = 14
SIGHT_POOL = 20  # candidates, since the Wikipedia check can drop some
DISTANCE_TIMEOUT = 3.5  # keeps /transport near 4 s even when LocationIQ hangs
WIKI_NEAR_KM = 30  # a page found by name must be about a place this close to be shown
WIKI_ELSEWHERE_KM = 80  # an exact-name page this far away means the listing borrowed another place's name
UNSPLASH_PER_CALL = 6  # demo keys allow 50 requests an hour

# Foursquare category ids, one search each (50 results max per search). Parents include children.
FSQ_STAY_GROUPS = (
    "4bf58dd8d48988d1fa931735",  # Hotel
    "4bf58dd8d48988d12f951735",  # Resort
    "4bf58dd8d48988d1ee931735,"  # Hostel
    "4bf58dd8d48988d1f8931735,"  # Bed and Breakfast (guest houses, homestays)
    "63be6904847c3692a84b9c27,"  # Lodge
    "4bf58dd8d48988d1fb931735,"  # Motel
    "56aa371be4b08b9a8d5734e1",  # Vacation Rental
)
FSQ_LODGING = set(",".join(FSQ_STAY_GROUPS).split(","))
FSQ_SIGHT_GROUPS = (
    "4deefb944765f83613cdba6e,"  # Historic and Protected Site
    "4bf58dd8d48988d12d941735,"  # Monument
    "50aaa49e4b90af0d42d5de11,"  # Castle
    "52e81612bcbc57f1066b7a14,"  # Palace
    "4bf58dd8d48988d181941735",  # Museum
    "4bf58dd8d48988d131941735,"  # Spiritual Center (temples, churches, mosques)
    "52e81612bcbc57f1066b7a3f",  # Hindu Temple
    "4bf58dd8d48988d1e2941735,"  # Beach
    "4bf58dd8d48988d165941735,"  # Scenic Lookout
    "56aa371be4b08b9a8d573560,"  # Waterfall
    "4eb1d4d54b900d56c88a45fc,"  # Mountain
    "4bf58dd8d48988d161941735,"  # Lake
    "52e81612bcbc57f1066b7a21,"  # National Park
    "5bae9231bedf3950379f89d0,"  # State or Provincial Park
    "52e81612bcbc57f1066b7a13,"  # Nature Preserve
    "52e81612bcbc57f1066b7a22,"  # Botanical Garden
    "4bf58dd8d48988d17b941735,"  # Zoo
    "4bf58dd8d48988d182941735",  # Amusement Park
)
# Foursquare category name to interest, first match wins. Plain "Park" is left out: it is mostly
# office and technology parks.
FSQ_INTERESTS: tuple[tuple[re.Pattern[str], Interest], ...] = (
    (re.compile(r"temple|spiritual|church|mosque|shrine|gurdwara|monastery"), "spiritual"),
    (re.compile(r"historic|monument|castle|palace|museum|fort|memorial"), "heritage"),
    (re.compile(r"zoo|amusement|water park|aquarium"), "family"),
    (re.compile(r"waterfall|mountain|national park"), "adventure"),
    (re.compile(r"beach|lookout|lake|garden|nature|state or provincial park|river"), "nature"),
)
# Landmarks first, then the outdoors, then family outings.
INTEREST_WEIGHT: dict[str, int] = {"heritage": 3, "spiritual": 3, "adventure": 2, "nature": 2, "family": 1}
# A sight search also returns hotels, restaurants and shops tagged as gardens or beaches.
NOT_A_SIGHT_CATEGORY = re.compile(r"hotel|resort|motel|hostel|lodg|restaurant|caf[eé]|\bbar\b|food|shop|store|mall")
NOT_A_SIGHT_NAME = re.compile(r"\b(hotels?|resorts?|restaurants?|caf[eé]s?|shop|store|mall|dhaba)\b")


class SourceError(Exception):
    """An upstream service failed, is rate-limited, or has no key set."""

    def __init__(self, what: str, status: int | None = None) -> None:
        super().__init__(what)
        self.status = status


def _headers() -> dict[str, str]:
    return {"User-Agent": settings.geocoder_user_agent}


async def _get(
    url: str, params: dict[str, Any] | None = None, timeout: float = 10,
    headers: dict[str, str] | None = None,
) -> Any:
    try:
        async with httpx.AsyncClient(timeout=timeout, headers={**_headers(), **(headers or {})}) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            return r.json()
    except httpx.HTTPStatusError as e:
        raise SourceError(url, e.response.status_code) from None
    except (httpx.HTTPError, ValueError):
        raise SourceError(url) from None


def _liq_place(r: dict[str, Any]) -> Location:
    name = r.get("display_place") or r["display_name"].split(",")[0]
    # A state result has no address.state of its own.
    state = r.get("address", {}).get("state") or (name if r.get("type") == "state" else "")
    return Location(name=name[:120], state=state[:80], latitude=float(r["lat"]), longitude=float(r["lon"]))


async def _suggest_locationiq(q: str) -> list[Location]:
    if not settings.locationiq_api_key:
        raise SourceError("LOCATIONIQ_API_KEY is not set")
    try:
        data = await _get(LIQ_AUTOCOMPLETE, {
            "key": settings.locationiq_api_key, "q": q, "countrycodes": "in",
            "limit": 10, "format": "json", "addressdetails": 1,
        }, timeout=6)
    except SourceError as e:
        if e.status == 404:  # "Unable to geocode": no match
            return []
        raise
    try:
        return [_liq_place(r) for r in data]
    except (KeyError, ValueError, TypeError):
        raise SourceError("locationiq") from None


def _dedupe(found: list[Location]) -> list[Location]:
    seen: set[tuple[str, str]] = set()
    out: list[Location] = []
    for loc in found:
        key = (loc.name.lower(), loc.state.lower())
        if key not in seen:
            seen.add(key)
            out.append(loc)
    return out


async def suggest(q: str) -> list[Location]:
    """Built-in states and regions first, then LocationIQ. Regions alone if LocationIQ fails."""
    key = f"s:{q.lower()}"
    if (hit := await cache.get(key)) is not None:
        return [Location(**loc) for loc in hit]
    regions = match_regions(q)
    try:
        places = await _suggest_locationiq(q)
    except SourceError:
        if regions:
            return regions  # not cached: LocationIQ may be back next time (429 is 2 a second, 5000 a day)
        raise
    found = _dedupe([*regions, *places])[:6]
    await cache.put(key, [loc.model_dump() for loc in found], cache.GEOCODE_TTL)
    return found


async def road_distance_km(a: Location, b: Location) -> tuple[int, bool]:
    """(km, is_road). LocationIQ directions, else straight line x 1.3."""
    key = f"d:{a.latitude:.3f},{a.longitude:.3f}>{b.latitude:.3f},{b.longitude:.3f}"
    if (hit := await cache.get(key)) is not None:
        return hit, True
    if settings.locationiq_api_key:
        path = f"{a.longitude},{a.latitude};{b.longitude},{b.latitude}"
        with suppress(SourceError, KeyError, IndexError, TypeError):
            data = await _get(f"{LIQ_DIRECTIONS}/{path}", {"overview": "false", "key": settings.locationiq_api_key},
                              timeout=DISTANCE_TIMEOUT)
            return await cache.put(key, round(data["routes"][0]["distance"] / 1000), cache.GEOCODE_TTL), True
    return round(haversine_km(a.latitude, a.longitude, b.latitude, b.longitude) * ROAD_FACTOR), False


async def _foursquare(dest: Location, radius: int, categories: str) -> list[dict[str, Any]]:
    data = await _get(FSQ_SEARCH, {
        "ll": f"{dest.latitude},{dest.longitude}", "radius": radius, "limit": 50,
        "fsq_category_ids": categories, "sort": "POPULARITY",
    }, timeout=8, headers={
        "Authorization": f"Bearer {settings.foursquare_api_key}",
        "X-Places-Api-Version": FSQ_VERSION, "accept": "application/json",
    })
    # Only what we read, so cached rows stay small. Premium fields (rating, price, photos) cost credits.
    try:
        return [
            {"fsq_place_id": r["fsq_place_id"], "name": r.get("name"), "latitude": r.get("latitude"),
             "longitude": r.get("longitude"), "website": r.get("website"),
             "categories": [{"fsq_category_id": c["fsq_category_id"], "name": c["name"]}
                            for c in r.get("categories", [])]}
            for r in data["results"]
        ]
    except (KeyError, TypeError):
        raise SourceError("foursquare") from None


async def _foursquare_groups(kind: str, dest: Location, radius: int, groups: tuple[str, ...]) -> list[dict[str, Any]]:
    """All groups searched at once, then interleaved so each group gets a share of the top. Any error
    (401, 429, no credits) or a missing key fails the whole lookup."""
    if not settings.foursquare_api_key:
        raise SourceError("FOURSQUARE_API_KEY is not set")
    key = f"fsq:{kind}:{dest.latitude:.3f},{dest.longitude:.3f}"
    if (hit := await cache.get(key)) is not None:
        return hit  # type: ignore[no-any-return]
    found = await asyncio.gather(*(_foursquare(dest, radius, ids) for ids in groups))
    rows = [r for row in itertools.zip_longest(*found) for r in row if r is not None]
    return await cache.put(key, rows, cache.PLACES_TTL)  # type: ignore[no-any-return]


def _maps(name: str, lat: float, lon: float) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={quote(name)}%20{lat},{lon}"


def parse_stays(
    rows: list[dict[str, Any]], nights: int, travelers: int,
    tier_prices: dict[Tier, tuple[int, int]] = STAY_PRICES,
) -> list[Stay]:
    """Stays from Foursquare rows. The free tier has no stars, so the tier comes from name and category."""
    stays: list[Stay] = []
    seen: set[str] = set()
    for r in rows:
        cats, name = r.get("categories") or [], r.get("name")
        if (not cats or cats[0]["fsq_category_id"] not in FSQ_LODGING or not name
                or r.get("latitude") is None or name.lower() in seen):
            continue
        seen.add(name.lower())
        kind = cats[0]["name"].lower()
        tier = classify_named_stay(kind, name)
        lo, hi = stay_price(kind, tier, tier_prices)
        rooms = travelers if kind == "hostel" else math.ceil(travelers / 2)
        lat, lon = r["latitude"], r["longitude"]
        stays.append(Stay(
            id=f"fsq{r['fsq_place_id']}", name=name, kind=kind, tier=tier, stars=None,
            per_night_min=lo, per_night_max=hi, rooms=rooms,
            total_min=lo * rooms * nights, total_max=hi * rooms * nights,
            latitude=lat, longitude=lon, maps_url=_maps(name, lat, lon), website=r.get("website"),
        ))
    # Listings with a website first; otherwise Foursquare's popularity order.
    stays.sort(key=lambda s: s.website is None)
    return stays


async def stay_listings(dest: Location) -> list[dict[str, Any]]:
    """Foursquare rows for parse_stays. Raises SourceError when Foursquare is unavailable."""
    return await _foursquare_groups("stays", dest, STAY_RADIUS_M, FSQ_STAY_GROUPS)


class Pick(NamedTuple):
    """A chosen sight before its Wikipedia summary and photo are looked up."""

    id: str
    name: str
    category: Interest
    latitude: float
    longitude: float
    note: str  # summary when Wikipedia has nothing


def fsq_interest(category: str) -> Interest | None:
    low = category.lower()
    return next((interest for pattern, interest in FSQ_INTERESTS if pattern.search(low)), None)


def pick_fsq_places(
    rows: list[dict[str, Any]], dest: Location, interests: list[str], limit: int = SIGHT_POOL,
) -> list[Pick]:
    """Real sights within the radius, scored: landmarks first, chosen interests lifted, popularity as
    the tie-breaker."""
    seen: set[str] = set()
    scored: list[tuple[float, Pick]] = []
    for i, r in enumerate(rows):
        cats, name, lat, lon = r.get("categories") or [], r.get("name"), r.get("latitude"), r.get("longitude")
        interest = fsq_interest(cats[0]["name"]) if cats else None
        if (not interest or not name or lat is None or lon is None or name.lower() in seen
                or NOT_A_SIGHT_NAME.search(name.lower())
                or any(NOT_A_SIGHT_CATEGORY.search(c["name"].lower()) for c in cats)
                or haversine_km(dest.latitude, dest.longitude, lat, lon) * 1000 > SIGHT_RADIUS_M):
            continue
        seen.add(name.lower())
        popularity = 1 - i / len(rows)  # 0 to 1: below one category step
        score = INTEREST_WEIGHT[interest] + (4 if interest in interests else 0) + popularity
        scored.append((score, Pick(f"fsq{r['fsq_place_id']}", name, interest, lat, lon,
                                   f"Listed on Foursquare as a {cats[0]['name'].lower()}.")))
    scored.sort(key=lambda t: -t[0])
    return [p for _, p in scored[:limit]]


async def _wiki_page(title: str, sem: asyncio.Semaphore) -> dict[str, Any] | None:
    """The page summary, {} when there is no page, None when Wikipedia failed (not cached)."""
    key = f"w:{title.lower()}"
    if (hit := await cache.get(key)) is not None:
        return hit  # type: ignore[no-any-return]
    async with sem:
        try:
            data = await _get(WIKI + quote(title.replace(" ", "_"), safe=""), timeout=6)
        except SourceError as e:
            if e.status != 404:
                return None
            data = None
    page = {
        "type": data.get("type"), "extract": data.get("extract", ""), "coordinates": data.get("coordinates"),
        "image": (data.get("thumbnail") or {}).get("source"),
    } if data else {}
    return await cache.put(key, page, cache.WIKI_TTL)  # type: ignore[no-any-return]


def judge_page(pick: Pick, page: dict[str, Any] | None) -> tuple[bool, str, str | None]:
    """(keep the sight, summary, image). A page found by name only counts when it is about a place
    nearby. "Echo Point" in Munnar must not get the Australian soap opera; a lake listed as "Pushkar"
    in Jaipur is dropped, because the real Pushkar is 130 km away."""
    at = (page or {}).get("coordinates")
    if not page or page.get("type") != "standard" or not at:
        return True, "", None
    km = haversine_km(pick.latitude, pick.longitude, at["lat"], at["lon"])
    if km > WIKI_ELSEWHERE_KM:
        return False, "", None
    if km > WIKI_NEAR_KM:
        return True, "", None
    text = page.get("extract", "")
    return True, text if len(text) <= 240 else text[:237].rsplit(" ", 1)[0] + "...", page.get("image")


async def photo(query: str) -> HeroPhoto:
    """First Unsplash landscape photo for the query. Empty when there is no key or Unsplash fails."""
    if not settings.unsplash_access_key:
        return HeroPhoto()
    key = f"u:{query.lower()}"
    if (hit := await cache.get(key)) is not None:
        return HeroPhoto(**hit)
    try:
        data = await _get(UNSPLASH, {"query": query, "per_page": 1, "orientation": "landscape"}, timeout=6,
                          headers={"Authorization": f"Client-ID {settings.unsplash_access_key}"})
        first = data["results"][:1]
        found = HeroPhoto(url=first[0]["urls"]["regular"], credit_name=first[0]["user"]["name"],
                          credit_url=first[0]["user"]["links"]["html"] + UNSPLASH_REF) if first else HeroPhoto()
    except (SourceError, KeyError, TypeError):
        return HeroPhoto()  # not cached: 403 means the hourly limit, which resets
    return HeroPhoto(**await cache.put(key, found.model_dump(), cache.PHOTO_TTL))


async def find_places(dest: Location, interests: list[str]) -> list[SightPlace]:
    """Raises SourceError when Foursquare is unavailable."""
    rows = await _foursquare_groups("sights", dest, SIGHT_RADIUS_M, FSQ_SIGHT_GROUPS)
    picks = pick_fsq_places(rows, dest, interests)
    sem = asyncio.Semaphore(6)
    pages = await asyncio.gather(*(_wiki_page(p.name, sem) for p in picks))
    kept: list[tuple[Pick, str, str | None]] = []
    for p, page in zip(picks, pages, strict=True):
        keep, text, image = judge_page(p, page)
        if keep:
            kept.append((p, text, image))
    kept = kept[:SIGHT_LIMIT]
    missing = [i for i, (_, _, image) in enumerate(kept) if not image][:UNSPLASH_PER_CALL]
    found = await asyncio.gather(*(photo(f"{kept[i][0].name} {dest.name}") for i in missing))
    photos = dict(zip(missing, found, strict=True))
    out: list[SightPlace] = []
    for i, (p, text, image) in enumerate(kept):
        unsplash = photos.get(i) or HeroPhoto()
        out.append(SightPlace(
            id=p.id, name=p.name, category=p.category, summary=text or p.note,
            image=unsplash.url or image,
            image_credit_name=unsplash.credit_name if unsplash.url else None,
            image_credit_url=unsplash.credit_url if unsplash.url else None,
            latitude=p.latitude, longitude=p.longitude, maps_url=_maps(p.name, p.latitude, p.longitude),
        ))
    return out


async def weather(dest: Location) -> list[DayWeather]:
    key = f"wx:{dest.latitude:.2f},{dest.longitude:.2f}"
    if (hit := await cache.get(key)) is not None:
        return [DayWeather(**d) for d in hit]
    try:
        d = (await _get(FORECAST, {
            "latitude": dest.latitude, "longitude": dest.longitude, "timezone": "auto",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": 7,
        }))["daily"]
    except (SourceError, KeyError):
        return []
    days = [
        DayWeather(date=t, max_c=hi, min_c=lo, rain_chance=rain)
        for t, hi, lo, rain in zip(
            d["time"], d["temperature_2m_max"], d["temperature_2m_min"],
            d["precipitation_probability_max"], strict=True,
        )
        if hi is not None and lo is not None
    ]
    await cache.put(key, [day.model_dump() for day in days], cache.WEATHER_TTL)
    return days
