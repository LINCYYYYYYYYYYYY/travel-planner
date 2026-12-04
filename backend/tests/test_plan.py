import asyncio
import json
import time
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.schemas_plan import FinalizeRequest, Location, PriceRange, RoutePrices, SightPlace, StayPrices
from app.services import ai, india, sources
from app.services.pdf import inr

LOC = {"name": "Chennai", "state": "Tamil Nadu", "latitude": 13.08, "longitude": 80.27}
GOA = {"name": "Goa", "state": "Goa", "latitude": 15.49, "longitude": 73.82}


def test_haversine_chennai_bengaluru() -> None:
    assert 280 < india.haversine_km(13.08, 80.27, 12.97, 77.59) < 300


def test_short_trip_has_no_flight_or_train() -> None:
    modes = {o.mode for o in india.transport_options(40, 2)[0]}
    assert modes == {"bus", "cab", "bike"}


def test_long_trip_has_flight_and_train_not_bike() -> None:
    modes = {o.mode for o in india.transport_options(1800, 2)[0]}
    assert {"flight", "train", "cab"} <= modes and "bike" not in modes


def test_cab_scales_with_vehicles() -> None:
    one = next(o for o in india.transport_options(500, 4)[0] if o.mode == "cab")
    two = next(o for o in india.transport_options(500, 5)[0] if o.mode == "cab")
    assert two.total_min == one.total_min * 2


def test_options_sorted_cheapest_first() -> None:
    totals = [o.total_min for o in india.transport_options(700, 2)[0]]
    assert totals == sorted(totals)


def test_indian_grouping() -> None:
    assert inr(1234567, "Rs ") == "Rs 12,34,567"
    assert inr(950, "") == "950"


def _place(i: int, lat: float) -> SightPlace:
    return SightPlace(id=str(i), name=f"P{i}", category="sight", summary="", image=None,
                      latitude=lat, longitude=77.0, maps_url="x")


def _final(budget: int, places: list[SightPlace] | None = None) -> FinalizeRequest:
    return FinalizeRequest(
        origin=Location(**LOC), destination=Location(**GOA), days=2, travelers=2,
        budget=budget, tier="comfort", transport=india.transport_options(600, 2)[0][0],
        stay=None, places=places or [],
    )


def test_finalize_verdicts() -> None:
    r = india.finalize(_final(10**7))
    assert r.verdict == "within" and r.total_min > 0
    assert india.finalize(_final(1)).verdict == "over"
    mid = (r.total_min + r.total_max) // 2
    assert india.finalize(_final(mid)).verdict == "tight"


def test_finalize_groups_nearby_places_per_day() -> None:
    near = [_place(1, 10.0), _place(2, 10.01), _place(3, 20.0), _place(4, 20.01)]
    days = india.finalize(_final(10**6, [near[0], near[2], near[1], near[3]])).days
    assert [{p.id for p in d.places} for d in days] == [{"1", "2"}, {"3", "4"}]


def test_endpoints(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_dist(a: Location, b: Location) -> tuple[int, bool]:
        return 350, True

    monkeypatch.setattr(sources, "road_distance_km", fake_dist)
    res = client.post("/api/plan/transport", json={"origin": LOC, "destination": GOA, "travelers": 2})
    assert res.status_code == 200 and res.json()["distance_km"] == 350
    assert client.post("/api/plan/transport", json={"origin": LOC, "destination": GOA, "travelers": 0}).status_code == 422

    body = {"origin": LOC, "destination": GOA, "days": 3, "travelers": 2, "budget": 20000,
            "tier": "budget", "transport": res.json()["options"][0], "stay": None, "places": []}
    pdf = client.post("/api/plan/pdf", json=body)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert "trip-goa.pdf" in pdf.headers["content-disposition"]


def test_suggest_reports_upstream_failure(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(q: str) -> list[Location]:
        raise sources.SourceError("x")

    monkeypatch.setattr(sources, "suggest", boom)
    assert client.get("/api/plan/suggest?q=goa").status_code == 502


def test_regions_resolve_states_the_geocoder_cannot() -> None:
    from app.services.regions import match_regions

    assert match_regions("goa")[0].name == "Goa" and match_regions("goa")[0].state == "Goa"
    assert match_regions("kerala")[0].name == "Kerala"
    assert match_regions("pondicherry")[0].name == "Puducherry"
    assert match_regions("go") == []  # too short to guess


def test_suggest_without_locationiq_uses_regions_only(monkeypatch: pytest.MonkeyPatch) -> None:
    async def down(url: str, params: dict | None = None, timeout: float = 10) -> dict:
        raise sources.SourceError(url)

    monkeypatch.setattr(sources, "_get", down)
    assert asyncio.run(sources.suggest("kerala"))[0].name == "Kerala"
    with pytest.raises(sources.SourceError):
        asyncio.run(sources.suggest("zzzzz"))


def test_calibrate_blends_in_band_and_rejects_outliers() -> None:
    assert india.calibrate(1000, 2000, PriceRange(min=1200, max=2400)) == (1100, 2200)
    assert india.calibrate(1000, 2000, PriceRange(min=400, max=2400)) is None  # min below 0.5x
    assert india.calibrate(1000, 2000, PriceRange(min=1000, max=4100)) is None  # max above 2x
    assert india.calibrate(1000, 2000, None) is None


def test_transport_uses_ai_fares_only_in_band() -> None:
    table, used = india.transport_options(1000, 1)
    sl = next(o for o in table if o.id == "train-sl")
    assert not used and (sl.per_person_min, sl.per_person_max) == (500, 700)
    good = RoutePrices(train_sleeper=PriceRange(min=700, max=900),
                       flight_economy=PriceRange(min=50, max=60))  # flight is far off: ignored
    blended, used = india.transport_options(1000, 1, good)
    by_id = {o.id: o for o in blended}
    assert used and (by_id["train-sl"].per_person_min, by_id["train-sl"].per_person_max) == (600, 800)
    assert by_id["flight"] == next(o for o in table if o.id == "flight")
    assert india.transport_options(1000, 1, RoutePrices(flight_economy=PriceRange(min=50, max=60)))[1] is False


def test_stay_tier_prices_blend() -> None:
    prices, used = india.stay_tier_prices(StayPrices(budget=PriceRange(min=700, max=1700),
                                                     premium=PriceRange(min=100, max=200)))
    assert used and prices["budget"] == (600, 1600) and prices["premium"] == india.STAY_PRICES["premium"]
    assert india.stay_tier_prices(None) == (india.STAY_PRICES, False)


def test_named_stay_tiers() -> None:
    assert india.classify_named_stay("hotel", "Taj Holiday Village Resort and Spa") == "premium"
    assert india.classify_named_stay("hotel", "OYO 2686 Hotel Shaurya") == "budget"
    assert india.classify_named_stay("resort", "Monte Cristo Resorts") == "premium"
    assert india.classify_named_stay("lodge", "Green Valley") == "budget"
    assert india.classify_named_stay("hotel", "Hotel Mandovi") == "comfort"
    assert india.classify_named_stay("bed and breakfast", "Afonso Guest House") == "budget"


Handler = Callable[[httpx.Request], httpx.Response]
REAL_CLIENT = httpx.AsyncClient


def _mock_http(monkeypatch: pytest.MonkeyPatch, handle: Handler) -> list[httpx.Request]:
    """Every outgoing httpx.AsyncClient request goes to `handle`; returns the requests made."""
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handle(request)

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(record), **kw))
    return seen


MUNNAR_LIQ = {"display_place": "Munnar", "display_name": "Munnar, Devikulam, Kerala, 685612, India",
              "type": "town", "lat": "10.0869959", "lon": "77.0600915", "address": {"state": "Kerala"}}
GOA_STATE_LIQ = {"display_place": "Goa", "display_name": "Goa, India", "type": "state",
                 "lat": "15.3004543", "lon": "74.0855134", "address": {"name": "Goa"}}


def test_suggest_uses_locationiq_and_dedupes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "locationiq_api_key", "k")
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(200, json=[MUNNAR_LIQ, {**MUNNAR_LIQ, "type": "boundary"}]))
    out = asyncio.run(sources.suggest("munnar"))
    assert [(p.name, p.state, p.latitude) for p in out] == [("Munnar", "Kerala", 10.0869959)]
    assert [r.url.host for r in seen] == ["api.locationiq.com"]
    asyncio.run(sources.suggest("munnar"))
    assert len(seen) == 1  # second time from the cache


def test_suggest_keeps_region_before_locationiq_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "locationiq_api_key", "k")
    _mock_http(monkeypatch, lambda r: httpx.Response(200, json=[GOA_STATE_LIQ]))
    out = asyncio.run(sources.suggest("goa"))
    assert len(out) == 1 and out[0].latitude == 15.4989  # the built-in hub (Panjim), not the state centroid


def test_suggest_on_locationiq_429_keeps_regions_or_502s(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "locationiq_api_key", "k")
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(429, json={"error": "Rate Limited Second"}))
    assert [p.name for p in asyncio.run(sources.suggest("kerala"))] == ["Kerala"]
    res = client.get("/api/plan/suggest?q=munnar")
    assert res.status_code == 502 and res.json()["detail"] == "Place data is unavailable right now, try again shortly."
    assert {r.url.host for r in seen} == {"api.locationiq.com"}  # no other geocoder any more


def test_suggest_no_match_is_an_empty_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "locationiq_api_key", "k")
    _mock_http(monkeypatch, lambda r: httpx.Response(404, json={"error": "Unable to geocode"}))
    assert asyncio.run(sources.suggest("qqqq")) == []


def test_road_distance_uses_locationiq_then_straight_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "locationiq_api_key", "k")
    a, b = Location(**LOC), Location(**GOA)
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(200, json={"routes": [{"distance": 904050.2}]}))
    assert asyncio.run(sources.road_distance_km(a, b)) == (904, True)
    assert asyncio.run(sources.road_distance_km(a, b)) == (904, True)
    assert [r.url.host for r in seen] == ["us1.locationiq.com"]  # second from the cache

    c = Location(**{**GOA, "latitude": 16.0})
    _mock_http(monkeypatch, lambda r: httpx.Response(429))
    km, is_road = asyncio.run(sources.road_distance_km(a, c))
    assert not is_road and km == round(india.haversine_km(13.08, 80.27, 16.0, 73.82) * 1.3)


def _fsq(pid: str, name: str, cat_id: str, cat: str, lat: float = 15.5, lon: float = 73.8) -> dict:
    return {"fsq_place_id": pid, "name": name, "latitude": lat, "longitude": lon, "distance": 100,
            "categories": [{"fsq_category_id": cat_id, "name": cat, "icon": {}}],
            "location": {"formatted_address": "x"}, "link": f"/places/{pid}"}


HOTEL, BAR, HOSTEL = "4bf58dd8d48988d1fa931735", "4bf58dd8d48988d1d5941735", "4bf58dd8d48988d1ee931735"


def _fsq_stays(r: httpx.Request) -> httpx.Response:
    ids = r.url.params.get("fsq_category_ids", "")
    if ids == HOTEL:
        return httpx.Response(200, json={"results": [
            {**_fsq("a", "Taj Resort and Spa", HOTEL, "Hotel"), "website": "https://taj.example"},
            _fsq("b", "Azur Bar", BAR, "Hotel Bar"),
            _fsq("c", "Hotel Mandovi", HOTEL, "Hotel"),
        ]})
    if ids.startswith(HOSTEL):
        return httpx.Response(200, json={"results": [_fsq("d", "Zostel Goa", HOSTEL, "Hostel")]})
    return httpx.Response(200, json={"results": []})


def test_stays_from_foursquare(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "foursquare_api_key", "k")
    seen = _mock_http(monkeypatch, _fsq_stays)
    res = client.post("/api/plan/stays", json={"destination": GOA, "nights": 2, "travelers": 3})
    assert res.status_code == 200
    body = res.json()
    by_name = {s["name"]: s for s in body["stays"]}
    assert set(by_name) == {"Taj Resort and Spa", "Hotel Mandovi", "Zostel Goa"}  # the bar is dropped
    assert by_name["Taj Resort and Spa"]["tier"] == "premium" and by_name["Hotel Mandovi"]["tier"] == "comfort"
    assert by_name["Zostel Goa"]["rooms"] == 3 and by_name["Zostel Goa"]["kind"] == "hostel"
    assert by_name["Hotel Mandovi"]["total_min"] == india.STAY_PRICES["comfort"][0] * 2 * 2
    assert body["ai_priced"] is False
    assert len(seen) == 3 and all(r.url.host == "places-api.foursquare.com" for r in seen)
    assert seen[0].headers["authorization"] == "Bearer k" and seen[0].headers["x-places-api-version"] == "2025-06-17"
    assert "fields" not in seen[0].url.params  # premium fields cost credits we do not have


@pytest.mark.parametrize("path, body", [
    ("/api/plan/stays", {"destination": GOA, "nights": 1, "travelers": 2}),
    ("/api/plan/places", {"destination": GOA, "interests": []}),
])
@pytest.mark.parametrize("key, reply", [
    ("k", httpx.Response(429, json={"message": "no API credits remaining"})),
    ("k", httpx.Response(401, json={"message": "invalid token"})),
    ("", httpx.Response(200, json={"results": []})),  # no key: never called
])
def test_foursquare_failure_is_a_clear_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, path: str, body: dict, key: str, reply: httpx.Response,
) -> None:
    monkeypatch.setattr(settings, "foursquare_api_key", key)
    seen = _mock_http(monkeypatch, lambda r: reply if r.url.host == "places-api.foursquare.com" else httpx.Response(503))
    res = client.post(path, json=body)
    assert res.status_code == 502
    assert res.json() == {"detail": "Place data is unavailable right now, try again shortly."}
    assert all(r.url.host in {"places-api.foursquare.com", "api.open-meteo.com"} for r in seen)


JAIPUR = {"name": "Jaipur", "state": "Rajasthan", "latitude": 26.9124, "longitude": 75.7873}
HISTORIC, LOOKOUT, LAKE, GARDEN = ("4deefb944765f83613cdba6e", "4bf58dd8d48988d165941735",
                                   "4bf58dd8d48988d161941735", "52e81612bcbc57f1066b7a22")


def _jaipur_sights(r: httpx.Request) -> httpx.Response:
    ids = r.url.params["fsq_category_ids"]
    if ids.startswith(HISTORIC):
        return httpx.Response(200, json={"results": [
            _fsq("h", "Hawa Mahal", HISTORIC, "Historic and Protected Site", 26.9239, 75.8271),
            _fsq("r", "Souza Lobo", "4bf58dd8d48988d1ce941735", "Seafood Restaurant", 26.92, 75.83),
            {**_fsq("c", "Old Fort View", HISTORIC, "Historic and Protected Site", 26.92, 75.83),
             "categories": [{"fsq_category_id": HISTORIC, "name": "Historic and Protected Site"},
                            {"fsq_category_id": "x", "name": "Café"}]},
            _fsq("f", "Far Fort", HISTORIC, "Historic and Protected Site", 27.3, 75.79),  # about 43 km out
        ]})
    if ids.startswith("4bf58dd8d48988d1e2941735"):
        return httpx.Response(200, json={"results": [
            _fsq("e", "Echo Point", LOOKOUT, "Scenic Lookout", 26.95, 75.85),
            _fsq("p", "Pushkar", LAKE, "Lake", 26.9160, 75.8263),
            _fsq("i", "ITC HOTEL CALICUT INDIA", GARDEN, "Botanical Garden", 26.9656, 75.7813),
        ]})
    return httpx.Response(200, json={"results": []})


def test_places_filter_rank_and_check_wikipedia(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "foursquare_api_key", "k")
    monkeypatch.setattr(settings, "unsplash_access_key", "k")
    pages = {
        "Hawa_Mahal": {"type": "standard", "extract": "A palace.", "thumbnail": {"source": "https://img/h.jpg"},
                       "coordinates": {"lat": 26.9239, "lon": 75.8267}},
        "Echo_Point": {"type": "standard", "extract": "An Australian soap opera."},  # no coordinates
        "Pushkar": {"type": "standard", "extract": "A town in Ajmer.", "coordinates": {"lat": 26.49, "lon": 74.55}},
    }

    def handle(r: httpx.Request) -> httpx.Response:
        if r.url.host == "places-api.foursquare.com":
            return _jaipur_sights(r)
        if r.url.host == "en.wikipedia.org":
            page = pages.get(r.url.path.rsplit("/", 1)[1])
            return httpx.Response(200, json=page) if page else httpx.Response(404)
        if r.url.host == "api.unsplash.com":
            return httpx.Response(200, json={"results": [{"urls": {"regular": "https://images.unsplash.com/e"},
                                                          "user": {"name": "A B", "links": {"html": "https://u/ab"}}}]})
        return httpx.Response(503)  # weather

    seen = _mock_http(monkeypatch, handle)
    res = client.post("/api/plan/places", json={"destination": JAIPUR, "interests": ["nature"]})
    assert res.status_code == 200
    places = res.json()["places"]
    # Restaurant, café-tagged, 43 km away, hotel-named and borrowed-name (Pushkar) listings are dropped.
    assert [p["name"] for p in places] == ["Echo Point", "Hawa Mahal"]
    echo, hawa = places
    assert echo["summary"] == "Listed on Foursquare as a scenic lookout."  # soap opera page ignored
    assert echo["image"] == "https://images.unsplash.com/e" and echo["image_credit_name"] == "A B"
    assert echo["image_credit_url"] == "https://u/ab?utm_source=yatra&utm_medium=referral"
    assert hawa["summary"] == "A palace." and hawa["image"] == "https://img/h.jpg"
    assert hawa["image_credit_name"] is None and hawa["image_credit_url"] is None

    wiki_calls = sum(r.url.host == "en.wikipedia.org" for r in seen)
    client.post("/api/plan/places", json={"destination": JAIPUR, "interests": ["nature"]})
    assert sum(r.url.host == "en.wikipedia.org" for r in seen) == wiki_calls  # summaries cached, 404s too


def test_sight_score_puts_landmarks_before_outdoors() -> None:
    rows = [_fsq("l", "Some Lake", LAKE, "Lake", 26.92, 75.80),
            _fsq("h", "Some Fort", HISTORIC, "Historic and Protected Site", 26.92, 75.80)]
    dest = Location(**JAIPUR)
    assert [p.name for p in sources.pick_fsq_places(rows, dest, [])] == ["Some Fort", "Some Lake"]
    assert [p.name for p in sources.pick_fsq_places(rows, dest, ["nature"])] == ["Some Lake", "Some Fort"]


def test_weather_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(200, json={"daily": {
        "time": ["2026-12-04"], "temperature_2m_max": [30.0], "temperature_2m_min": [20.0],
        "precipitation_probability_max": [10]}}))
    dest = Location(**GOA)
    assert asyncio.run(sources.weather(dest)) == asyncio.run(sources.weather(dest))
    assert len(seen) == 1


def _gemini_reply(payload: object) -> httpx.Response:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [
        {"text": text, "thoughtSignature": "sig"}]}}]})


BRIEF_REQ = {"origin": LOC, "destination": GOA, "days": 3, "travelers": 2, "budget": 30000,
             "tier": "comfort", "interests": ["nature"], "place_names": ["Baga Beach"]}
GOOD_BRIEF = {"overview": "Beaches and Portuguese lanes.", "best_time": "November to February.",
              "getting_around": "Scooters on rent, local buses, GoaMiles cabs.",
              "food": ["Fish curry rice", "Bebinca", "Xacuti", "Ros omelette", "Poi", "Feni"],
              "tips": ["Wear a helmet", "Carry cash", "Agree on fares first", "Avoid monsoon swims",
                       "Respect churches"]}


def test_brief_without_key_is_empty(client: TestClient) -> None:
    res = client.post("/api/plan/brief", json=BRIEF_REQ)
    assert res.status_code == 200 and res.json() == {
        "overview": "", "best_time": "", "getting_around": "", "food": [], "tips": [], "source": "none"}


def test_brief_from_gemini(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    seen = _mock_http(monkeypatch, lambda r: _gemini_reply(GOOD_BRIEF))
    body = client.post("/api/plan/brief", json=BRIEF_REQ).json()
    assert body["source"] == "gemini" and body["overview"] == GOOD_BRIEF["overview"]
    assert len(body["food"]) == 5  # trimmed
    assert seen[0].headers["x-goog-api-key"] == "k" and "k" not in seen[0].url.params.values()
    assert seen[0].url.path.endswith("/gemini-3.5-flash-lite:generateContent")
    assert "INR" in json.loads(seen[0].content)["contents"][0]["parts"][0]["text"]
    client.post("/api/plan/brief", json=BRIEF_REQ)
    assert len(seen) == 1  # cached


@pytest.mark.parametrize("reply", [
    _gemini_reply("not json"),
    _gemini_reply({**GOOD_BRIEF, "tips": []}),
    _gemini_reply({**GOOD_BRIEF, "food": "fish"}),
    httpx.Response(503, json={"error": {"message": "overloaded"}}),
    httpx.Response(200, json={"candidates": []}),
])
def test_brief_falls_back_to_none(client: TestClient, monkeypatch: pytest.MonkeyPatch, reply: httpx.Response) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    _mock_http(monkeypatch, lambda r: reply)
    res = client.post("/api/plan/brief", json=BRIEF_REQ)
    assert res.status_code == 200 and res.json()["source"] == "none" and res.json()["overview"] == ""


def test_ai_route_prices_validated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    a, b = Location(**LOC), Location(**GOA)
    _mock_http(monkeypatch, lambda r: _gemini_reply({"train_sleeper": {"min": 900, "max": 100}}))
    assert asyncio.run(ai.route_prices(a, b)) is None  # min above max
    reply = {"train_sleeper": {"min": 500, "max": 700}, "flight_economy": None}
    _mock_http(monkeypatch, lambda r: _gemini_reply(reply))
    got = asyncio.run(ai.route_prices(a, b))
    assert got is not None and got.train_sleeper == PriceRange(min=500, max=700) and got.flight_economy is None


def test_gemini_retries_once_on_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    replies = [httpx.Response(503, json={"error": {"message": "overloaded"}}), _gemini_reply(GOOD_BRIEF)]
    seen = _mock_http(monkeypatch, lambda r: replies[len(seen) - 1])
    assert client.post("/api/plan/brief", json=BRIEF_REQ).json()["source"] == "gemini"
    assert len(seen) == 2


def test_gemini_outage_is_skipped_for_a_while(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(503))
    assert client.post("/api/plan/brief", json=BRIEF_REQ).json()["source"] == "none"
    assert len(seen) == 2  # first try and one retry
    assert asyncio.run(ai.route_prices(Location(**LOC), Location(**GOA))) is None
    assert client.post("/api/plan/brief", json={**BRIEF_REQ, "days": 4}).json()["source"] == "none"
    assert len(seen) == 2  # skipped while marked down
    monkeypatch.setattr(ai, "_down_until", 0.0)  # the window has passed
    client.post("/api/plan/brief", json=BRIEF_REQ)
    assert len(seen) == 4


def test_slow_price_answer_does_not_hold_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    monkeypatch.setattr(ai, "PRICE_WAIT", 0.05)

    async def slow(r: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.3)
        return _gemini_reply({"train_sleeper": {"min": 500, "max": 700}})

    real = REAL_CLIENT
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(slow), **kw))
    a, b = Location(**LOC), Location(**GOA)

    async def go() -> tuple[RoutePrices | None, float, RoutePrices | None]:
        t = time.monotonic()
        first = await ai.route_prices(a, b)
        waited = time.monotonic() - t
        await asyncio.sleep(0.4)  # the answer arrives in the background
        return first, waited, await ai.route_prices(a, b)

    first, waited, later = asyncio.run(go())
    assert first is None and waited < 0.2
    assert later is not None and later.train_sleeper == PriceRange(min=500, max=700)


def test_transport_and_stays_report_ai_pricing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_dist(a: Location, b: Location) -> tuple[int, bool]:
        return 1000, True

    async def fake_route(a: Location, b: Location) -> RoutePrices:
        return RoutePrices(train_sleeper=PriceRange(min=700, max=900))

    async def fake_stay_prices(d: Location) -> StayPrices:
        return StayPrices(comfort=PriceRange(min=100, max=200))  # far below the table: ignored

    async def fake_listings(d: Location) -> list[dict]:
        return [_fsq("c", "Hotel Mandovi", HOTEL, "Hotel")]

    monkeypatch.setattr(sources, "road_distance_km", fake_dist)
    monkeypatch.setattr(ai, "route_prices", fake_route)
    monkeypatch.setattr(ai, "stay_prices", fake_stay_prices)
    monkeypatch.setattr(sources, "stay_listings", fake_listings)
    t = client.post("/api/plan/transport", json={"origin": LOC, "destination": GOA, "travelers": 1}).json()
    assert t["ai_priced"] is True
    assert next(o for o in t["options"] if o["id"] == "train-sl")["per_person_min"] == 600
    s = client.post("/api/plan/stays", json={"destination": GOA, "nights": 1, "travelers": 2}).json()
    assert s["ai_priced"] is False and s["stays"][0]["per_night_min"] == india.STAY_PRICES["comfort"][0]


def test_hero_without_key(client: TestClient) -> None:
    res = client.get("/api/plan/hero?q=Munnar")
    assert res.status_code == 200 and res.json() == {"url": None, "credit_name": "", "credit_url": ""}


def test_hero_from_unsplash_is_cached_and_failures_are_not(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "unsplash_access_key", "k")
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(403, text="Rate Limit Exceeded"))
    assert client.get("/api/plan/hero?q=Munnar").json()["url"] is None
    seen = _mock_http(monkeypatch, lambda r: httpx.Response(200, json={"results": [
        {"urls": {"regular": "https://images.unsplash.com/p"},
         "user": {"name": "A B", "links": {"html": "https://unsplash.com/@ab"}}}]}))
    for _ in range(2):
        assert client.get("/api/plan/hero?q=Munnar").json() == {
            "url": "https://images.unsplash.com/p", "credit_name": "A B",
            "credit_url": "https://unsplash.com/@ab?utm_source=yatra&utm_medium=referral"}
    assert len(seen) == 1 and seen[0].headers["authorization"] == "Client-ID k"


def test_pdf_with_brief_and_maps_link(client: TestClient) -> None:
    stay = sources.parse_stays([_fsq("c", "Hotel Mandovi", HOTEL, "Hotel")], 2, 2)[0]
    body = {"origin": LOC, "destination": GOA, "days": 3, "travelers": 2, "budget": 20000, "tier": "comfort",
            "transport": None, "stay": stay.model_dump(), "places": []}
    plain = client.post("/api/plan/pdf", json=body)
    with_brief = client.post("/api/plan/pdf", json={**body, "brief": {**GOOD_BRIEF, "source": "gemini"}})
    assert plain.status_code == with_brief.status_code == 200
    assert b"/URI (https://www.google.com/maps/search/" in plain.content  # a link, not wrapped text
    assert len(with_brief.content) > len(plain.content)
