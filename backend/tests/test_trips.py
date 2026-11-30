import datetime as dt

from fastapi.testclient import TestClient

from app.routers import places

TRIP = {
    "title": "Kerala",
    "destination": "Kochi",
    "start_date": "2027-01-10",
    "end_date": "2027-01-12",
    "budget": "15000.00",
}
STOP = {"day": 1, "name": "Fort Kochi", "latitude": 9.96, "longitude": 76.24}


def make_trip(client: TestClient, headers: dict[str, str]) -> int:
    res = client.post("/api/trips", json=TRIP, headers=headers)
    assert res.status_code == 201
    return res.json()["id"]


def test_create_update_delete(client: TestClient, sign_up) -> None:
    h = sign_up()
    trip_id = make_trip(client, h)
    res = client.put(f"/api/trips/{trip_id}", json=TRIP | {"title": "Backwaters"}, headers=h)
    assert res.json()["title"] == "Backwaters"
    assert client.delete(f"/api/trips/{trip_id}", headers=h).status_code == 204
    assert client.get("/api/trips", headers=h).json() == []


def test_rejects_bad_dates(client: TestClient, sign_up) -> None:
    res = client.post("/api/trips", json=TRIP | {"end_date": "2027-01-09"}, headers=sign_up())
    assert res.status_code == 422


def test_other_users_cannot_touch_a_trip(client: TestClient, sign_up) -> None:
    owner, other = sign_up(), sign_up("b@example.com")
    trip_id = make_trip(client, owner)
    base = f"/api/trips/{trip_id}"
    expense = {"amount": "5", "category": "food", "spent_on": "2027-01-10"}
    calls = [
        client.get(base, headers=other),
        client.put(base, json=TRIP, headers=other),
        client.delete(base, headers=other),
        client.post(f"{base}/stops", json=STOP, headers=other),
        client.post(f"{base}/expenses", json=expense, headers=other),
        client.post(f"{base}/share", headers=other),
        client.get(f"{base}/weather", headers=other),
    ]
    assert [c.status_code for c in calls] == [404] * len(calls)
    assert client.get("/api/trips", headers=other).json() == []


def test_stops_add_reorder_delete(client: TestClient, sign_up) -> None:
    h = sign_up()
    base = f"/api/trips/{make_trip(client, h)}"
    client.post(f"{base}/stops", json=STOP, headers=h)
    stops = client.post(f"{base}/stops", json=STOP | {"name": "Museum"}, headers=h).json()["stops"]
    ids = [s["id"] for s in stops]
    res = client.put(f"{base}/stops/order", json={"day": 1, "stop_ids": ids[::-1]}, headers=h)
    assert [s["id"] for s in res.json()["stops"]] == ids[::-1]
    bad = client.put(f"{base}/stops/order", json={"day": 1, "stop_ids": ids[:1]}, headers=h)
    assert bad.status_code == 422
    assert client.post(f"{base}/stops", json=STOP | {"day": 4}, headers=h).status_code == 422
    left = client.delete(f"{base}/stops/{ids[0]}", headers=h).json()["stops"]
    assert [s["id"] for s in left] == [ids[1]]


def test_cannot_shorten_over_stops(client: TestClient, sign_up) -> None:
    h = sign_up()
    base = f"/api/trips/{make_trip(client, h)}"
    client.post(f"{base}/stops", json=STOP | {"day": 3}, headers=h)
    res = client.put(base, json=TRIP | {"end_date": "2027-01-11"}, headers=h)
    assert res.status_code == 409


def test_expenses(client: TestClient, sign_up) -> None:
    h = sign_up()
    base = f"/api/trips/{make_trip(client, h)}"
    body = {"amount": "250.50", "category": "food", "spent_on": "2027-01-10"}
    expenses = client.post(f"{base}/expenses", json=body, headers=h).json()["expenses"]
    assert expenses[0]["amount"] == 250.5
    bad = client.post(f"{base}/expenses", json=body | {"amount": "-1"}, headers=h)
    assert bad.status_code == 422
    res = client.delete(f"{base}/expenses/{expenses[0]['id']}", headers=h)
    assert res.json()["expenses"] == []


def test_share_link_hides_money_and_can_be_revoked(client: TestClient, sign_up) -> None:
    h = sign_up()
    base = f"/api/trips/{make_trip(client, h)}"
    token = client.post(f"{base}/share", headers=h).json()["share_token"]
    shared = client.get(f"/api/share/{token}")
    assert shared.status_code == 200
    assert {"budget", "expenses", "share_token", "id"}.isdisjoint(shared.json())
    client.delete(f"{base}/share", headers=h)
    assert client.get(f"/api/share/{token}").status_code == 404


def test_weather(client: TestClient, sign_up, monkeypatch) -> None:
    today = dt.date.today().isoformat()

    async def fake(url: str, params: dict) -> dict:
        if url == places.GEOCODE:
            return {"results": [{"latitude": 1, "longitude": 2}]}
        return {
            "daily": {
                "time": [today],
                "temperature_2m_max": [30],
                "temperature_2m_min": [22],
                "precipitation_probability_max": [40],
            }
        }

    monkeypatch.setattr(places, "fetch_json", fake)
    h = sign_up()
    body = TRIP | {"start_date": today, "end_date": today}
    trip_id = client.post("/api/trips", json=body, headers=h).json()["id"]
    res = client.get(f"/api/trips/{trip_id}/weather", headers=h)
    assert res.json() == [{"date": today, "max_c": 30, "min_c": 22, "rain_chance": 40}]


def test_place_search_is_cached(client: TestClient, sign_up, monkeypatch) -> None:
    calls: list[str] = []

    async def fake(url: str, params: dict) -> list:
        calls.append(params["q"])
        return [{"display_name": "Fort Kochi", "lat": "9.96", "lon": "76.24"}]

    monkeypatch.setattr(places, "fetch_json", fake)
    places._cache.clear()
    h = sign_up()
    for _ in range(2):
        assert client.get("/api/places?q=Fort", headers=h).json()[0]["latitude"] == 9.96
    assert calls == ["fort"]
