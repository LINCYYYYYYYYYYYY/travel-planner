import datetime as dt
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

MAX_TRIP_DAYS = 60

Text120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @model_validator(mode="after")
    def password_fits_bcrypt(self) -> Self:
        if len(self.password.encode()) > 72:
            raise ValueError("password must be at most 72 bytes")
        return self


class Token(BaseModel):
    access_token: str


class TripIn(BaseModel):
    title: Text120
    destination: Text120
    start_date: dt.date
    end_date: dt.date
    budget: Money = Field(ge=0)

    @model_validator(mode="after")
    def dates_are_ordered(self) -> Self:
        days = (self.end_date - self.start_date).days + 1
        if not 1 <= days <= MAX_TRIP_DAYS:
            raise ValueError(f"trip must last 1 to {MAX_TRIP_DAYS} days")
        return self


class StopIn(BaseModel):
    day: int = Field(ge=1, le=MAX_TRIP_DAYS)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    note: str = Field(default="", max_length=500)


class StopOrder(BaseModel):
    day: int = Field(ge=1, le=MAX_TRIP_DAYS)
    stop_ids: list[int]


class StopOut(ORMModel):
    id: int
    day: int
    position: int
    name: str
    latitude: float
    longitude: float
    note: str


class ExpenseIn(BaseModel):
    amount: Money = Field(gt=0)
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    spent_on: dt.date


class ExpenseOut(ORMModel):
    id: int
    amount: float
    category: str
    spent_on: dt.date


class TripSummary(ORMModel):
    id: int
    title: str
    destination: str
    start_date: dt.date
    end_date: dt.date
    budget: float


class TripOut(TripSummary):
    share_token: str | None
    stops: list[StopOut]
    expenses: list[ExpenseOut]


class SharedTrip(ORMModel):
    """Public view: no expenses, budget or ids of the owner."""

    title: str
    destination: str
    start_date: dt.date
    end_date: dt.date
    stops: list[StopOut]


class ShareOut(BaseModel):
    share_token: str


class Place(BaseModel):
    name: str
    latitude: float
    longitude: float


class DayForecast(BaseModel):
    date: dt.date
    max_c: float
    min_c: float
    rain_chance: int | None
