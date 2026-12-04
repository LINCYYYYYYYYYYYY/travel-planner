import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import db
from app.config import settings
from app.db import Base
from app.main import app
from app.services import ai, cache


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Fresh database and memory cache per test, Gemini marked up, and no real API keys. A file
    database, so the cache's worker threads each get their own connection, as with Postgres."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(cache, "_l1", {})
    monkeypatch.setattr(ai, "_down_until", 0.0)
    monkeypatch.setattr(ai, "RETRY_AFTER", 0.0)
    for name in ("foursquare_api_key", "locationiq_api_key", "gemini_api_key", "unsplash_access_key"):
        monkeypatch.setattr(settings, name, "")


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
