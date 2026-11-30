import secrets

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import CurrentUser, Db, OwnedTrip
from app.models import Expense, Stop, Trip
from app.schemas import (
    ExpenseIn,
    ShareOut,
    SharedTrip,
    StopIn,
    StopOrder,
    TripIn,
    TripOut,
    TripSummary,
)

router = APIRouter(prefix="/api", tags=["trips"])


def day_count(trip: Trip) -> int:
    return (trip.end_date - trip.start_date).days + 1


@router.get("/trips", response_model=list[TripSummary])
def list_trips(db: Db, user: CurrentUser) -> list[Trip]:
    query = select(Trip).where(Trip.owner_id == user.id).order_by(Trip.start_date, Trip.id)
    return list(db.scalars(query))


@router.post("/trips", response_model=TripOut, status_code=201)
def create_trip(body: TripIn, db: Db, user: CurrentUser) -> Trip:
    trip = Trip(owner_id=user.id, stops=[], expenses=[], **body.model_dump())
    db.add(trip)
    db.commit()
    return trip


@router.get("/trips/{trip_id}", response_model=TripOut)
def get_trip(trip: OwnedTrip) -> Trip:
    return trip


@router.put("/trips/{trip_id}", response_model=TripOut)
def update_trip(body: TripIn, trip: OwnedTrip, db: Db) -> Trip:
    days = (body.end_date - body.start_date).days + 1
    if any(stop.day > days for stop in trip.stops):
        raise HTTPException(409, "Remove the stops on the days you are cutting first")
    for field, value in body.model_dump().items():
        setattr(trip, field, value)
    db.commit()
    return trip


@router.delete("/trips/{trip_id}", status_code=204)
def delete_trip(trip: OwnedTrip, db: Db) -> None:
    db.delete(trip)
    db.commit()


@router.post("/trips/{trip_id}/stops", response_model=TripOut, status_code=201)
def add_stop(body: StopIn, trip: OwnedTrip, db: Db) -> Trip:
    if body.day > day_count(trip):
        raise HTTPException(422, "That day is outside the trip")
    last = max((s.position for s in trip.stops if s.day == body.day), default=0)
    trip.stops.append(Stop(position=last + 1, **body.model_dump()))
    db.commit()
    db.refresh(trip)
    return trip


@router.put("/trips/{trip_id}/stops/order", response_model=TripOut)
def reorder_stops(body: StopOrder, trip: OwnedTrip, db: Db) -> Trip:
    stops = {s.id: s for s in trip.stops if s.day == body.day}
    if sorted(body.stop_ids) != sorted(stops):
        raise HTTPException(422, "List every stop of that day exactly once")
    for position, stop_id in enumerate(body.stop_ids, start=1):
        stops[stop_id].position = position
    db.commit()
    db.refresh(trip)
    return trip


@router.delete("/trips/{trip_id}/stops/{stop_id}", response_model=TripOut)
def delete_stop(stop_id: int, trip: OwnedTrip, db: Db) -> Trip:
    stop = next((s for s in trip.stops if s.id == stop_id), None)
    if stop is None:
        raise HTTPException(404, "Stop not found")
    trip.stops.remove(stop)
    db.commit()
    return trip


@router.post("/trips/{trip_id}/expenses", response_model=TripOut, status_code=201)
def add_expense(body: ExpenseIn, trip: OwnedTrip, db: Db) -> Trip:
    trip.expenses.append(Expense(**body.model_dump()))
    db.commit()
    db.refresh(trip)
    return trip


@router.delete("/trips/{trip_id}/expenses/{expense_id}", response_model=TripOut)
def delete_expense(expense_id: int, trip: OwnedTrip, db: Db) -> Trip:
    expense = next((e for e in trip.expenses if e.id == expense_id), None)
    if expense is None:
        raise HTTPException(404, "Expense not found")
    trip.expenses.remove(expense)
    db.commit()
    return trip


@router.post("/trips/{trip_id}/share", response_model=ShareOut)
def share_trip(trip: OwnedTrip, db: Db) -> ShareOut:
    if trip.share_token is None:
        trip.share_token = secrets.token_urlsafe(24)
        db.commit()
    return ShareOut(share_token=trip.share_token)


@router.delete("/trips/{trip_id}/share", status_code=204)
def stop_sharing(trip: OwnedTrip, db: Db) -> None:
    trip.share_token = None
    db.commit()


@router.get("/share/{token}", response_model=SharedTrip)
def shared_trip(token: str, db: Db) -> Trip:
    trip = db.scalar(select(Trip).where(Trip.share_token == token))
    if trip is None:
        raise HTTPException(404, "This share link is not active")
    return trip
