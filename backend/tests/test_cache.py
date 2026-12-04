import asyncio
import datetime as dt

import pytest

from app.services import cache


def test_miss_then_hit_from_memory_and_table() -> None:
    assert asyncio.run(cache.get("k")) is None
    asyncio.run(cache.put("k", {"a": [1, 2]}, dt.timedelta(hours=1)))
    assert asyncio.run(cache.get("k")) == {"a": [1, 2]}
    cache._l1.clear()  # as after a restart: only the table has it
    assert asyncio.run(cache.get("k")) == {"a": [1, 2]}


def test_expired_entries_are_misses(monkeypatch: pytest.MonkeyPatch) -> None:
    asyncio.run(cache.put("k", 1, dt.timedelta(hours=1)))
    later = cache._now() + dt.timedelta(hours=2)
    monkeypatch.setattr(cache, "_now", lambda: later)
    assert asyncio.run(cache.get("k")) is None
    cache._l1.clear()
    assert asyncio.run(cache.get("k")) is None


def test_put_overwrites_and_long_keys_fit() -> None:
    key = "x" * 500
    asyncio.run(cache.put(key, 1, dt.timedelta(hours=1)))
    asyncio.run(cache.put(key, 2, dt.timedelta(hours=1)))
    cache._l1.clear()
    assert asyncio.run(cache.get(key)) == 2
