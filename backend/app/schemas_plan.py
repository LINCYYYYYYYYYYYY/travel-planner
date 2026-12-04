"""Request and response models for the guided trip planner (no login, India first)."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

Tier = Literal["budget", "comfort", "premium"]
Interest = Literal["heritage", "nature", "spiritual", "adventure", "family"]


class Location(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    state: str = Field(default="", max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class TransportRequest(BaseModel):
    origin: Location
    destination: Location
    travelers: int = Field(ge=1, le=20)


class TransportOption(BaseModel):
    id: str
    mode: Literal["flight", "train", "bus", "cab", "bike"]
    label: str
    hours: float
    per_person_min: int
    per_person_max: int
    total_min: int  # round trip, whole group
    total_max: int
    note: str


class TransportResponse(BaseModel):
    distance_km: int
    road_distance: bool
    options: list[TransportOption]
    ai_priced: bool = False


class StaysRequest(BaseModel):
    destination: Location
    nights: int = Field(ge=1, le=60)
    travelers: int = Field(ge=1, le=20)


class Stay(BaseModel):
    id: str
    name: str
    kind: str
    tier: Tier
    stars: int | None
    per_night_min: int
    per_night_max: int
    total_min: int
    total_max: int
    rooms: int
    latitude: float
    longitude: float
    maps_url: str
    website: str | None


class StaysResponse(BaseModel):
    stays: list[Stay]
    ai_priced: bool = False


class PlacesRequest(BaseModel):
    destination: Location
    interests: list[Interest] = []


class SightPlace(BaseModel):
    id: str
    name: str
    category: Interest | Literal["sight"]
    summary: str
    image: str | None
    image_credit_name: str | None = None  # set when the photo is from Unsplash
    image_credit_url: str | None = None
    latitude: float
    longitude: float
    maps_url: str


class DayWeather(BaseModel):
    date: str
    max_c: float
    min_c: float
    rain_chance: int | None


class PlacesResponse(BaseModel):
    places: list[SightPlace]
    weather: list[DayWeather]


class BriefRequest(BaseModel):
    origin: Location
    destination: Location
    days: int = Field(ge=1, le=60)
    travelers: int = Field(ge=1, le=20)
    budget: int = Field(ge=0, le=100_000_000)
    tier: Tier
    interests: list[Interest] = []
    place_names: list[Annotated[str, Field(max_length=120)]] = Field(default=[], max_length=30)


class Brief(BaseModel):
    """Trip briefing. Empty with source "none" when the AI is unavailable."""

    overview: str = Field(default="", max_length=1500)
    best_time: str = Field(default="", max_length=500)
    getting_around: str = Field(default="", max_length=800)
    food: list[str] = Field(default=[], max_length=10)
    tips: list[str] = Field(default=[], max_length=10)
    source: Literal["gemini", "none"] = "none"


class HeroPhoto(BaseModel):
    url: str | None = None
    credit_name: str = ""
    credit_url: str = ""


class PriceRange(BaseModel):
    min: int = Field(gt=0)
    max: int = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self) -> "PriceRange":
        if self.min > self.max:
            raise ValueError("min above max")
        return self


class RoutePrices(BaseModel):
    """AI estimate of one-way fares per person in INR. Missing modes stay on the table."""

    train_sleeper: PriceRange | None = None
    train_3ac: PriceRange | None = None
    train_2ac: PriceRange | None = None
    bus_ordinary: PriceRange | None = None
    bus_ac: PriceRange | None = None
    flight_economy: PriceRange | None = None


class StayPrices(BaseModel):
    """AI estimate of room rates per night in INR at one destination."""

    budget: PriceRange | None = None
    comfort: PriceRange | None = None
    premium: PriceRange | None = None


class FinalizeRequest(BaseModel):
    origin: Location
    destination: Location
    days: int = Field(ge=1, le=60)
    travelers: int = Field(ge=1, le=20)
    budget: int = Field(ge=0, le=100_000_000)
    tier: Tier
    transport: TransportOption | None
    stay: Stay | None
    places: list[SightPlace] = Field(max_length=60)
    brief: Brief | None = None


class CostLine(BaseModel):
    label: str
    min: int
    max: int


class DayPlan(BaseModel):
    day: int
    places: list[SightPlace]


class FinalizeResponse(BaseModel):
    costs: list[CostLine]
    total_min: int
    total_max: int
    budget: int
    verdict: Literal["within", "tight", "over"]
    days: list[DayPlan]
