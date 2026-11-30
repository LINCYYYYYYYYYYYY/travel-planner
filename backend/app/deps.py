from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Trip, User
from app.security import read_token

bearer = HTTPBearer(auto_error=False)
Db = Annotated[Session, Depends(get_db)]


def current_user(
    db: Db, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    user_id = read_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(401, "Not signed in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def owned_trip(trip_id: int, db: Db, user: CurrentUser) -> Trip:
    trip = db.get(Trip, trip_id)
    # 404 for other people's trips, so ids cannot be probed.
    if trip is None or trip.owner_id != user.id:
        raise HTTPException(404, "Trip not found")
    return trip


OwnedTrip = Annotated[Trip, Depends(owned_trip)]
