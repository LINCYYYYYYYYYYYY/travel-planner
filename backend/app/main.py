from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.db import Base, engine
from app.deps import Db
from app.routers import auth, places, trips


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Enough for v1. Add Alembic before changing an existing table.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Travel Planner API", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(trips.router)
app.include_router(places.router)


@app.get("/api/health")
def health(db: Db) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
