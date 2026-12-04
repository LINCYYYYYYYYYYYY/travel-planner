"""India price model. Pure functions: rough INR estimates, not live fares."""

import math
import re

from app.schemas_plan import (
    CostLine,
    DayPlan,
    FinalizeRequest,
    FinalizeResponse,
    PriceRange,
    RoutePrices,
    SightPlace,
    StayPrices,
    Tier,
    TransportOption,
)

EARTH_KM = 6371.0
ROAD_FACTOR = 1.3  # straight line to road distance when LocationIQ directions are unavailable


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(a))


def _round(value: float) -> int:
    step = 10 if value < 1000 else 50 if value < 10_000 else 100
    return int(round(value / step) * step)


def _option(
    key: str, mode: str, label: str, hours: float, lo: float, hi: float,
    travelers: int, note: str, per_vehicle: int | None = None,
) -> TransportOption:
    """lo/hi are one-way rupees per person, or per vehicle if per_vehicle is set."""
    units = math.ceil(travelers / per_vehicle) if per_vehicle else travelers
    return TransportOption(
        id=key, mode=mode, label=label, hours=round(hours, 1),  # type: ignore[arg-type]
        per_person_min=_round(lo if not per_vehicle else lo * units / travelers),
        per_person_max=_round(hi if not per_vehicle else hi * units / travelers),
        total_min=_round(lo * units * 2), total_max=_round(hi * units * 2), note=note,
    )


def calibrate(lo: float, hi: float, ai: PriceRange | None) -> tuple[float, float] | None:
    """Table range averaged with the AI range, or None if the AI is outside 0.5x to 2x of the table."""
    if ai is None or not (lo / 2 <= ai.min <= lo * 2 and hi / 2 <= ai.max <= hi * 2):
        return None
    return (lo + ai.min) / 2, (hi + ai.max) / 2


def transport_options(
    km: float, travelers: int, prices: RoutePrices | None = None,
) -> tuple[list[TransportOption], bool]:
    """Every sensible way to cover `km`, cheapest first, and whether AI fares were blended in.
    Totals are round trip, whole group."""
    ai = prices or RoutePrices()
    blended: list[bool] = []

    def fare(lo: float, hi: float, est: PriceRange | None) -> tuple[float, float]:
        mixed = calibrate(lo, hi, est)
        blended.append(mixed is not None)
        return mixed or (lo, hi)

    out: list[TransportOption] = []
    if km >= 350:
        out.append(_option(
            "flight", "flight", "Flight (economy)", 1 + km / 700 + 3,
            *fare(max(2500, km * 3.5), max(4500, km * 7), ai.flight_economy), travelers,
            "Includes about 3 h for airport and check-in. Book early for lower fares.",
        ))
    if 60 <= km <= 3500:
        h = km / 55 + 0.5
        out += [
            _option("train-sl", "train", "Train, Sleeper", h, *fare(km * 0.5, km * 0.7, ai.train_sleeper),
                    travelers, "Cheapest long-distance option. Book on IRCTC; Tatkal if last minute."),
            _option("train-3a", "train", "Train, 3AC", h, *fare(km * 1.3, km * 1.7, ai.train_3ac),
                    travelers, "Air-conditioned berths, the usual pick for overnight trips."),
            _option("train-2a", "train", "Train, 2AC", h, *fare(km * 1.9, km * 2.4, ai.train_2ac),
                    travelers, "More space and privacy than 3AC."),
        ]
    if 30 <= km <= 1200:
        h = km / 42 + 0.5
        out += [
            _option("bus-ord", "bus", "Bus, State / Ordinary", h, *fare(km * 1.0, km * 1.6, ai.bus_ordinary),
                    travelers, "Frequent departures. Check the state transport site for timings."),
            _option("bus-ac", "bus", "Bus, AC Sleeper / Volvo", h, *fare(km * 1.8, km * 3.0, ai.bus_ac),
                    travelers, "Overnight private buses run on RedBus-style apps."),
        ]
    if km <= 1800:
        out.append(_option(
            "cab", "cab", "Cab, one-way drop each way", km / 50, km * 13, km * 18, travelers,
            "Per car (4 seats), fuel and driver included. Tolls extra.", per_vehicle=4,
        ))
    if km <= 1200:
        out.append(_option(
            "bike", "bike", "Bike ride (rented / own)", km / 45, km * 2.5, km * 4, travelers,
            "Per bike (2 riders), fuel and tolls. Rental fee not included.", per_vehicle=2,
        ))
    return sorted(out, key=lambda o: o.total_min), any(blended)


STAY_PRICES: dict[Tier, tuple[int, int]] = {  # rupees per room per night
    "budget": (500, 1500),
    "comfort": (1800, 4500),
    "premium": (5500, 18000),
}


def stay_tier_prices(prices: StayPrices | None) -> tuple[dict[Tier, tuple[int, int]], bool]:
    """STAY_PRICES with in-band AI room rates blended in, and whether any were."""
    out = dict(STAY_PRICES)
    for tier, (lo, hi) in STAY_PRICES.items():
        mixed = calibrate(lo, hi, getattr(prices, tier) if prices else None)
        if mixed:
            out[tier] = _round(mixed[0]), _round(mixed[1])
    return out, out != STAY_PRICES


# Foursquare has no star ratings on the free tier, so the name and category decide the tier.
BUDGET_WORDS = re.compile(r"\b(oyo|hostel|homestay|home stay|lodge|dharam?shala|guest ?house|dorm|backpackers?)\b")
PREMIUM_WORDS = re.compile(
    r"\b(resorts?|palace|grand|luxury|spa|taj|vivanta|oberoi|leela|itc|marriott|hyatt|hilton|radisson|novotel)\b"
)
BUDGET_CATEGORIES = {"hostel", "bed and breakfast", "lodge", "motel", "vacation rental"}


def classify_named_stay(category: str, name: str) -> Tier:
    low = name.lower()
    if BUDGET_WORDS.search(low):
        return "budget"
    if PREMIUM_WORDS.search(low):
        return "premium"
    return "budget" if category in BUDGET_CATEGORIES else "comfort"


HOSTEL_BED: tuple[int, int] = (400, 1000)


def stay_price(kind: str, tier: Tier, tier_prices: dict[Tier, tuple[int, int]] = STAY_PRICES) -> tuple[int, int]:
    """Rupees per room per night, or per bed for a hostel."""
    return HOSTEL_BED if kind == "hostel" else tier_prices[tier]


FOOD_LOCAL_PER_PERSON_DAY: dict[Tier, tuple[int, int]] = {
    "budget": (500, 900),
    "comfort": (1000, 1800),
    "premium": (2200, 4000),
}


def _spread(places: list[SightPlace], days: int) -> list[DayPlan]:
    """Nearest-neighbour order, then split evenly so each day stays in one area."""
    left = list(places)
    ordered: list[SightPlace] = []
    while left:
        last = ordered[-1] if ordered else left[0]
        nxt = min(left, key=lambda p: haversine_km(last.latitude, last.longitude, p.latitude, p.longitude))
        left.remove(nxt)
        ordered.append(nxt)
    per_day = max(1, math.ceil(len(ordered) / days)) if ordered else 1
    return [DayPlan(day=d + 1, places=ordered[d * per_day:(d + 1) * per_day]) for d in range(days)]


def finalize(req: FinalizeRequest) -> FinalizeResponse:
    nights = max(1, req.days - 1)
    costs: list[CostLine] = []
    if req.transport:
        costs.append(CostLine(label=f"Travel: {req.transport.label} (return)",
                              min=req.transport.total_min, max=req.transport.total_max))
    if req.stay:
        costs.append(CostLine(label=f"Stay: {req.stay.name} ({nights} nights, {req.stay.rooms} room(s))",
                              min=req.stay.per_night_min * req.stay.rooms * nights,
                              max=req.stay.per_night_max * req.stay.rooms * nights))
    lo, hi = FOOD_LOCAL_PER_PERSON_DAY[req.tier]
    costs.append(CostLine(label=f"Food and local travel ({req.days} days)",
                          min=lo * req.travelers * req.days, max=hi * req.travelers * req.days))
    total_min = sum(c.min for c in costs)
    total_max = sum(c.max for c in costs)
    if req.budget and total_max > req.budget:
        verdict = "over" if total_min > req.budget else "tight"
    else:
        verdict = "within"
    return FinalizeResponse(costs=costs, total_min=total_min, total_max=total_max,
                            budget=req.budget, verdict=verdict,  # type: ignore[arg-type]
                            days=_spread(req.places, req.days))
