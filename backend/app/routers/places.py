"""Proxies to free third-party APIs: Nominatim (places) and Open-Meteo (weather)."""

import asyncio
import datetime as dt
import time
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.deps import CurrentUser, OwnedTrip
from app.schemas import DayForecast, Place

router = APIRouter(prefix="/api", tags=["places"])

NOMINATIM = "https://nominatim.openstreetmap.org/search"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
CACHE_LIMIT = 500

_cache: dict[str, list[Place]] = {}
_lock = asyncio.Lock()
_last_call = 0.0


async def fetch_json(url: str, params: dict[str, Any]) -> Any:
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(
                url, params=params, headers={"User-Agent": settings.geocoder_user_agent}
            )
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "The map or weather service is unavailable") from None


@router.get("/places", response_model=list[Place])
async def search_places(
    _: CurrentUser, q: Annotated[str, Query(min_length=2, max_length=120)]
) -> list[Place]:
    global _last_call
    key = q.strip().lower()
    async with _lock:
        if key not in _cache:
            # Nominatim usage policy: at most one request per second.
            await asyncio.sleep(max(0.0, 1.0 - (time.monotonic() - _last_call)))
            _last_call = time.monotonic()
            rows = await fetch_json(NOMINATIM, {"q": key, "format": "jsonv2", "limit": 5})
            if len(_cache) >= CACHE_LIMIT:
                _cache.clear()
            _cache[key] = [
                Place(name=r["display_name"][:200], latitude=r["lat"], longitude=r["lon"])
                for r in rows
            ]
        return _cache[key]


@router.get("/trips/{trip_id}/weather", response_model=list[DayForecast])
async def trip_weather(trip: OwnedTrip) -> list[DayForecast]:
    """Forecast for the trip days that fall inside Open-Meteo's forecast window."""
    today = dt.date.today()
    start = max(trip.start_date, today)
    end = min(trip.end_date, today + dt.timedelta(days=FORECAST_DAYS - 1))
    if start > end:
        return []
    if trip.stops:
        latitude, longitude = trip.stops[0].latitude, trip.stops[0].longitude
    else:
        found = await fetch_json(GEOCODE, {"name": trip.destination, "count": 1})
        results = found.get("results")
        if not results:
            return []
        latitude, longitude = results[0]["latitude"], results[0]["longitude"]
    data = await fetch_json(
        FORECAST,
        {
            "latitude": latitude,
            "longitude": longitude,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    )
    daily = data["daily"]
    return [
        DayForecast(date=date, max_c=high, min_c=low, rain_chance=rain)
        for date, high, low, rain in zip(
            daily["time"],
            daily["temperature_2m_max"],
            daily["temperature_2m_min"],
            daily["precipitation_probability_max"],
            strict=True,
        )
        if high is not None and low is not None
    ]
