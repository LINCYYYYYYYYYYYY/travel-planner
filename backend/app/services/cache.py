"""Upstream lookup cache: process memory first, then the api_cache table so it survives restarts."""

import asyncio
import datetime as dt
import hashlib
from typing import Any

from app import db
from app.models import ApiCache

GEOCODE_TTL = dt.timedelta(days=7)
PLACES_TTL = dt.timedelta(hours=24)
PHOTO_TTL = dt.timedelta(days=7)
WIKI_TTL = dt.timedelta(days=7)
WEATHER_TTL = dt.timedelta(hours=3)
BRIEF_TTL = dt.timedelta(hours=6)
PRICE_TTL = dt.timedelta(hours=24)

L1_LIMIT = 300
_l1: dict[str, tuple[dt.datetime, Any]] = {}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


def _key(key: str) -> str:
    return key if len(key) <= 200 else key[:150] + hashlib.sha1(key.encode()).hexdigest()


def _read(key: str) -> tuple[dt.datetime, Any] | None:
    with db.SessionLocal() as session:
        row = session.get(ApiCache, key)
        return (row.expires_at, row.value) if row else None


def _write(key: str, value: Any, expires_at: dt.datetime) -> None:
    with db.SessionLocal() as session:
        session.merge(ApiCache(key=key, value=value, expires_at=expires_at))
        session.commit()


def _remember(key: str, expires_at: dt.datetime, value: Any) -> None:
    if len(_l1) >= L1_LIMIT:
        _l1.clear()
    _l1[key] = (expires_at, value)


async def get(key: str) -> Any | None:
    """The cached JSON value, or None when missing or expired."""
    key = _key(key)
    hit = _l1.get(key) or await asyncio.to_thread(_read, key)
    if hit is None or hit[0] <= _now():
        return None
    _remember(key, *hit)
    return hit[1]


async def put(key: str, value: Any, ttl: dt.timedelta) -> Any:
    key, expires_at = _key(key), _now() + ttl
    _remember(key, expires_at, value)
    await asyncio.to_thread(_write, key, value, expires_at)
    return value
