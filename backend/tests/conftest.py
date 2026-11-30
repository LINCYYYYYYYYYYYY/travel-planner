import os
from collections.abc import Callable, Iterator

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def override() -> Iterator[object]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def sign_up(client: TestClient) -> Callable[[str], dict[str, str]]:
    def make(email: str = "a@example.com") -> dict[str, str]:
        res = client.post("/api/auth/register", json={"email": email, "password": "password123"})
        assert res.status_code == 201
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return make
