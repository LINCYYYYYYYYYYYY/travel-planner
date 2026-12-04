"""Gemini helpers. All optional: with no key, a timeout, an error or bad JSON they return the fallback."""

import asyncio
import json
import time
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.schemas_plan import Brief, BriefRequest, Location, RoutePrices, StayPrices
from app.services import cache

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ANSWER_BUDGET = 15  # seconds for one answer, retry included
RETRY_AFTER = 0.8  # one retry on 503 (overloaded), if the budget still has room
PRICE_WAIT = 3.5  # /transport and /stays wait this long; a slower answer still lands in the cache
DOWN_FOR = 75  # after a failure, skip Gemini this long so an outage costs nothing per request

_down_until = 0.0
_inflight: dict[str, asyncio.Task[Any]] = {}

NO_INVENTION = (
    "All money in Indian rupees (INR). Do not invent specifics: no hotel, restaurant or operator names "
    "you are unsure of, no exact prices, phone numbers, timings or dates. Answer with JSON only."
)


async def _post(client: httpx.AsyncClient, body: dict[str, Any], deadline: float) -> httpx.Response:
    for _ in range(2):
        r = await client.post(GEMINI.format(model=settings.gemini_model), json=body,
                              headers={"x-goog-api-key": settings.gemini_api_key})
        if r.status_code != 503 or deadline - time.monotonic() <= RETRY_AFTER + 2:
            break
        await asyncio.sleep(RETRY_AFTER)
    return r.raise_for_status()


async def _ask(prompt: str) -> Any | None:
    global _down_until
    if not settings.gemini_api_key or time.monotonic() < _down_until:
        return None
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    deadline = time.monotonic() + ANSWER_BUDGET
    try:
        async with asyncio.timeout(ANSWER_BUDGET), httpx.AsyncClient(timeout=ANSWER_BUDGET) as client:
            r = await _post(client, body, deadline)
    except (httpx.HTTPError, TimeoutError):
        _down_until = time.monotonic() + DOWN_FOR
        return None
    try:
        parts = r.json()["candidates"][0]["content"]["parts"]
        # The answer part can carry a thoughtSignature too; only thought summaries are skipped.
        return json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
    except (ValueError, KeyError, IndexError, TypeError):
        return None  # Gemini answered, just badly: not an outage


def _place(loc: Location) -> str:
    return f"{loc.name}, {loc.state}" if loc.state and loc.state != loc.name else loc.name


def brief_prompt(req: BriefRequest) -> str:
    picked = ", ".join(req.place_names) or "none yet"
    return (
        f"You brief an Indian traveller. Trip: {_place(req.origin)} to {_place(req.destination)}, "
        f"{req.days} days, {req.travelers} traveller(s), budget INR {req.budget}, {req.tier} style. "
        f"Interests: {', '.join(req.interests) or 'general sightseeing'}. Places picked: {picked}.\n"
        'Return {"overview": string, 3 to 4 sentences on what this trip will feel like, '
        '"best_time": string, the best months and what the weather is like now and then, '
        '"getting_around": string, local transport such as autos, buses, scooters on rent, Ola or Uber, '
        '"food": 5 strings, local dishes or kinds of eatery to try, '
        '"tips": 5 strings, practical tips on permits, season, common scams, dress and safety}.\n'
        f"{NO_INVENTION}"
    )


async def brief(req: BriefRequest) -> Brief:
    key = f"brief:{req.model_dump_json()}"
    if (hit := await cache.get(key)) is not None:
        return Brief(**hit)
    data = await _ask(brief_prompt(req))
    if not isinstance(data, dict):
        return Brief()
    try:
        found = Brief.model_validate({**data, "source": "gemini"})
    except ValidationError:
        return Brief()
    if not (found.overview and found.food and found.tips):
        return Brief()
    found.food, found.tips = found.food[:5], found.tips[:5]
    return Brief(**await cache.put(key, found.model_dump(), cache.BRIEF_TTL))


async def _fetch[M: BaseModel](key: str, prompt: str, model: type[M]) -> M | None:
    try:
        found = model.model_validate(await _ask(prompt))
    except ValidationError:
        return None
    return model(**await cache.put(key, found.model_dump(), cache.PRICE_TTL))


async def _prices[M: BaseModel](key: str, prompt: str, model: type[M]) -> M | None:
    """Cached estimate, or wait up to PRICE_WAIT for a fresh one. The request keeps running after
    that and fills the cache; a second caller for the same key joins it instead of asking again."""
    if (hit := await cache.get(key)) is not None:
        return model(**hit)
    task = _inflight.get(key)
    if task is None:
        task = _inflight[key] = asyncio.create_task(_fetch(key, prompt, model))
        task.add_done_callback(lambda _: _inflight.pop(key, None))
    try:
        return await asyncio.wait_for(asyncio.shield(task), PRICE_WAIT)  # type: ignore[no-any-return]
    except TimeoutError:
        return None


RANGE = '{"min": int, "max": int}'


async def route_prices(origin: Location, dest: Location) -> RoutePrices | None:
    """Typical one-way fares per person for the route, or None."""
    return await _prices(
        f"pr:{_place(origin)}>{_place(dest)}".lower(),
        f"Typical one-way fares per person in INR today from {_place(origin)} to {_place(dest)}, India. "
        f"Return {{\"train_sleeper\": {RANGE}, \"train_3ac\": {RANGE}, \"train_2ac\": {RANGE}, "
        f"\"bus_ordinary\": {RANGE}, \"bus_ac\": {RANGE}, \"flight_economy\": {RANGE}}}, "
        "using null for a mode with no direct or one-change service on this route. "
        "Ordinary means state transport non-AC; bus_ac means AC sleeper or Volvo. " + NO_INVENTION,
        RoutePrices,
    )


async def stay_prices(dest: Location) -> StayPrices | None:
    """Typical room rates per night at the destination, or None."""
    return await _prices(
        f"ps:{_place(dest)}".lower(),
        f"Typical price of one double room per night in INR today in {_place(dest)}, India. "
        f"Return {{\"budget\": {RANGE}, \"comfort\": {RANGE}, \"premium\": {RANGE}}} where budget is "
        "lodges, guest houses and homestays, comfort is 3-star hotels and premium is 4 and 5-star hotels "
        "and resorts. " + NO_INVENTION,
        StayPrices,
    )
