"""Guided trip planner endpoints. Open to everyone: no login, nothing stored."""

import asyncio
import re
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.schemas_plan import (
    Brief,
    BriefRequest,
    FinalizeRequest,
    FinalizeResponse,
    HeroPhoto,
    Location,
    PlacesRequest,
    PlacesResponse,
    StaysRequest,
    StaysResponse,
    TransportRequest,
    TransportResponse,
)
from app.services import ai, india, sources
from app.services.pdf import build_pdf

router = APIRouter(prefix="/api/plan", tags=["plan"])


def _unavailable() -> HTTPException:
    return HTTPException(502, "Place data is unavailable right now, try again shortly.")


@router.get("/suggest", response_model=list[Location])
async def suggest(q: Annotated[str, Query(min_length=2, max_length=80)]) -> list[Location]:
    try:
        return await sources.suggest(q.strip())
    except sources.SourceError:
        raise _unavailable() from None


@router.post("/transport", response_model=TransportResponse)
async def transport(req: TransportRequest) -> TransportResponse:
    (km, is_road), prices = await asyncio.gather(
        sources.road_distance_km(req.origin, req.destination),
        ai.route_prices(req.origin, req.destination),
    )
    options, ai_priced = india.transport_options(km, req.travelers, prices)
    return TransportResponse(distance_km=km, road_distance=is_road, options=options, ai_priced=ai_priced)


@router.post("/stays", response_model=StaysResponse)
async def stays(req: StaysRequest) -> StaysResponse:
    try:
        listings, prices = await asyncio.gather(
            sources.stay_listings(req.destination), ai.stay_prices(req.destination)
        )
    except sources.SourceError:
        raise _unavailable() from None
    tier_prices, ai_priced = india.stay_tier_prices(prices)
    found = sources.parse_stays(listings, req.nights, req.travelers, tier_prices)[:60]
    return StaysResponse(stays=found, ai_priced=ai_priced)


@router.post("/places", response_model=PlacesResponse)
async def places(req: PlacesRequest) -> PlacesResponse:
    try:
        found, forecast = await asyncio.gather(
            sources.find_places(req.destination, list(req.interests)),
            sources.weather(req.destination),
        )
    except sources.SourceError:
        raise _unavailable() from None
    return PlacesResponse(places=found, weather=forecast)


@router.post("/brief", response_model=Brief)
async def brief(req: BriefRequest) -> Brief:
    """Always 200: source "none" and empty fields when the AI is unavailable."""
    return await ai.brief(req)


@router.get("/hero", response_model=HeroPhoto)
async def hero(q: Annotated[str, Query(min_length=2, max_length=120)]) -> HeroPhoto:
    """Always 200: url is null when there is no photo key or Unsplash fails."""
    return await sources.photo(q.strip())


@router.post("/finalize", response_model=FinalizeResponse)
def finalize(req: FinalizeRequest) -> FinalizeResponse:
    return india.finalize(req)


@router.post("/pdf")
def pdf(req: FinalizeRequest) -> Response:
    name = f"trip-{re.sub(r'[^a-z0-9]+', '-', req.destination.name.lower()).strip('-') or 'plan'}.pdf"
    return Response(
        build_pdf(req, india.finalize(req)),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
