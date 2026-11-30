import jwt
from fastapi.testclient import TestClient


def test_register_then_login(client: TestClient, sign_up) -> None:
    sign_up("a@example.com")
    res = client.post("/api/auth/login", json={"email": "A@example.com", "password": "password123"})
    assert res.status_code == 200


def test_duplicate_email(client: TestClient, sign_up) -> None:
    sign_up()
    res = client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "password123"}
    )
    assert res.status_code == 409


def test_wrong_password_and_unknown_user(client: TestClient, sign_up) -> None:
    sign_up()
    for email in ("a@example.com", "nobody@example.com"):
        res = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
        assert res.status_code == 401


def test_short_and_oversized_passwords(client: TestClient) -> None:
    for password in ("short", "é" * 40):
        res = client.post(
            "/api/auth/register", json={"email": "a@example.com", "password": password}
        )
        assert res.status_code == 422


def test_missing_and_forged_tokens(client: TestClient, sign_up) -> None:
    sign_up()
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, "x" * 32, algorithm="HS256")
    assert client.get("/api/trips").status_code == 401
    res = client.get("/api/trips", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401
