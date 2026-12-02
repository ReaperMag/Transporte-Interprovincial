from datetime import datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.modules.routes import road_geometry
from app.modules.trips.models import Trip
from app.modules.trips.service import ECUADOR_TIMEZONE, MAX_SEARCH_DAYS_AHEAD
from test_reservations import ORIGIN, login, passenger, reservation_payload, scenario  # noqa: F401


SEARCH_URL = "/api/v1/trips/search"


@pytest.fixture(autouse=True)
def road_service_calls(monkeypatch):
    """Evita llamadas reales al servicio de rutas; devuelve un trazo con un punto intermedio."""
    calls = []

    def fake_fetch(start, end):
        calls.append((start, end))
        middle = ((start[0] + end[0]) / 2 + 0.1, (start[1] + end[1]) / 2)
        return [start, middle, end]

    monkeypatch.setattr(road_geometry, "fetch_road_path", fake_fetch)
    return calls


def test_guest_can_browse_and_filter_upcoming_trips(scenario):
    client, _, data = scenario
    response = client.get("/api/v1/trips/public/search")

    assert response.status_code == 200
    assert [trip["tripId"] for trip in response.json()] == [data["trip_id"]]
    assert [
        trip["tripId"]
        for trip in client.get(
            "/api/v1/trips/public/search",
            params={"route_id": data["route_id"]},
        ).json()
    ] == [data["trip_id"]]
    assert client.get("/api/v1/trips/public/cities").status_code == 200
    assert client.get(
        "/api/v1/trips/public/search",
        params={"origin_city_id": data["loja"]},
    ).json() == []
    assert client.get(
        "/api/v1/trips/public/search",
        params={"origin_city_id": data["quito"], "destination_city_id": data["quito"]},
    ).status_code == 422
    assert client.get(
        "/api/v1/trips/public/search",
        params={"route_id": 0},
    ).status_code == 422
    assert client.get(SEARCH_URL).status_code == 401
    assert client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(3, passenger())]),
        headers=ORIGIN,
    ).status_code == 401


def test_without_filters_lists_every_available_trip(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    response = client.get(SEARCH_URL)

    assert response.status_code == 200, response.text
    trips = response.json()
    assert [trip["tripId"] for trip in trips] == [data["trip_id"]]
    assert trips[0]["originCityName"] == "Quito"
    assert trips[0]["destinationCityName"] == "Loja"
    assert {fare["seatType"] for fare in trips[0]["fares"]} == {"normal", "vip"}


def test_each_filter_narrows_the_results(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")
    tomorrow = (datetime.now(ECUADOR_TIMEZONE) + timedelta(days=1)).date().isoformat()
    later = (datetime.now(ECUADOR_TIMEZONE) + timedelta(days=5)).date().isoformat()

    def found(**params):
        response = client.get(SEARCH_URL, params=params)
        assert response.status_code == 200, response.text
        return [trip["tripId"] for trip in response.json()]

    assert found(origin_city_id=data["quito"]) == [data["trip_id"]]
    assert found(destination_city_id=data["loja"]) == [data["trip_id"]]
    assert found(route_id=data["route_id"]) == [data["trip_id"]]
    assert found(route_id=data["route_id"] + 1) == []
    assert found(travel_date=tomorrow) == [data["trip_id"]]
    assert found(
        origin_city_id=data["quito"], destination_city_id=data["loja"], travel_date=tomorrow
    ) == [data["trip_id"]]

    assert found(origin_city_id=data["loja"]) == []
    assert found(travel_date=later) == []


def test_origin_and_destination_must_be_different(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    response = client.get(
        SEARCH_URL,
        params={"origin_city_id": data["quito"], "destination_city_id": data["quito"]},
    )

    assert response.status_code == 422


PUBLIC_SEARCH_URL = "/api/v1/trips/public/search"


def ecuador_date(days_from_today: int) -> str:
    return (datetime.now(ECUADOR_TIMEZONE) + timedelta(days=days_from_today)).date().isoformat()


def test_public_search_returns_only_trips_of_the_requested_date(scenario):
    client, _, data = scenario

    def found(travel_date: str) -> list[int]:
        response = client.get(PUBLIC_SEARCH_URL, params={"travel_date": travel_date})
        assert response.status_code == 200, response.text
        return [trip["tripId"] for trip in response.json()]

    # El viaje del escenario sale mañana: no debe aparecer al pedir pasado mañana.
    assert found(ecuador_date(1)) == [data["trip_id"]]
    assert found(ecuador_date(2)) == []


def test_search_rejects_past_dates_and_dates_beyond_the_limit(scenario):
    client, _, _ = scenario

    def public_status(travel_date: str) -> int:
        return client.get(PUBLIC_SEARCH_URL, params={"travel_date": travel_date}).status_code

    assert public_status(ecuador_date(-1)) == 422
    assert public_status(ecuador_date(MAX_SEARCH_DAYS_AHEAD + 1)) == 422
    assert public_status("2026-13-40") == 422
    assert public_status(ecuador_date(0)) == 200
    assert public_status(ecuador_date(MAX_SEARCH_DAYS_AHEAD)) == 200

    login(client, "ana@example.com")
    past = client.get(SEARCH_URL, params={"travel_date": ecuador_date(-1)})
    assert past.status_code == 422
    assert past.json()["detail"] == "No se pueden buscar viajes en fechas pasadas."
    assert client.get(
        SEARCH_URL, params={"travel_date": ecuador_date(MAX_SEARCH_DAYS_AHEAD + 1)}
    ).status_code == 422
    assert client.get(
        SEARCH_URL, params={"travel_date": ecuador_date(MAX_SEARCH_DAYS_AHEAD)}
    ).status_code == 200


def test_search_by_date_finds_trips_more_than_seven_days_ahead(scenario):
    client, engine, data = scenario
    with Session(engine) as db:
        trip = db.get(Trip, data["trip_id"])
        trip.departure_at = trip.departure_at + timedelta(days=9)
        db.commit()
    travel_date = ecuador_date(10)

    public = client.get(PUBLIC_SEARCH_URL, params={"travel_date": travel_date})
    assert public.status_code == 200, public.text
    assert [trip["tripId"] for trip in public.json()] == [data["trip_id"]]
    # Sin fecha se mantiene la ventana de los próximos 7 días.
    assert client.get(PUBLIC_SEARCH_URL).json() == []

    login(client, "ana@example.com")
    passenger_search = client.get(SEARCH_URL, params={"travel_date": travel_date})
    assert passenger_search.status_code == 200, passenger_search.text
    assert [trip["tripId"] for trip in passenger_search.json()] == [data["trip_id"]]


def test_public_search_without_date_keeps_the_seven_day_window(scenario):
    client, _, data = scenario

    response = client.get(PUBLIC_SEARCH_URL)

    assert response.status_code == 200, response.text
    assert [trip["tripId"] for trip in response.json()] == [data["trip_id"]]


def test_route_path_lists_origin_stops_and_destination_with_coordinates(scenario):
    client, _, data = scenario
    url = f"/api/v1/trips/public/{data['trip_id']}/route-path"

    response = client.get(url)

    assert response.status_code == 200, response.text
    points = response.json()["points"]
    assert [(p["name"], p["kind"]) for p in points] == [
        ("Quito", "origin"),
        ("Latacunga", "stop"),
        ("Ambato", "stop"),
        ("Loja", "destination"),
    ]
    assert all(p["latitude"] is not None and p["longitude"] is not None for p in points)
    assert all(p["inSegment"] for p in points)
    bus = response.json()["bus"]
    assert bus is not None
    assert bus["number"] == "12"
    assert bus["plate"] == "PBA-1234"
    assert bus["chassisBrand"] == "Hino"
    assert bus["bodyBrand"] == "Miral"


def test_route_path_marks_points_outside_the_searched_segment(scenario):
    client, _, data = scenario

    response = client.get(
        f"/api/v1/trips/public/{data['trip_id']}/route-path",
        params={"origin_city_id": data["latacunga"], "destination_city_id": data["ambato"]},
    )

    assert [p["inSegment"] for p in response.json()["points"]] == [False, True, True, False]


def test_route_path_returns_404_for_unknown_trip_and_requires_login_for_private_url(scenario):
    client, _, data = scenario

    assert client.get("/api/v1/trips/public/999999/route-path").status_code == 404
    assert client.get(f"/api/v1/trips/{data['trip_id']}/route-path").status_code == 401
    login(client, "ana@example.com")
    assert client.get(f"/api/v1/trips/{data['trip_id']}/route-path").status_code == 200


def test_route_path_includes_road_segments_and_reuses_stored_ones(scenario, road_service_calls):
    client, _, data = scenario
    url = f"/api/v1/trips/public/{data['trip_id']}/route-path"

    first = client.get(url).json()["segments"]

    assert len(first) == 3
    assert all(segment["isRoad"] and len(segment["path"]) == 3 for segment in first)
    assert [(s["fromCityId"], s["toCityId"]) for s in first] == [
        (data["quito"], data["latacunga"]),
        (data["latacunga"], data["ambato"]),
        (data["ambato"], data["loja"]),
    ]
    assert len(road_service_calls) == 3

    # Los tramos ya guardados no se vuelven a pedir al servicio.
    assert client.get(url).json()["segments"] == first
    assert len(road_service_calls) == 3


def test_route_path_falls_back_to_straight_lines_when_the_road_service_fails(
    scenario, monkeypatch
):
    client, _, data = scenario
    monkeypatch.setattr(road_geometry, "fetch_road_path", lambda start, end: None)

    segments = client.get(f"/api/v1/trips/public/{data['trip_id']}/route-path").json()["segments"]

    assert len(segments) == 3
    assert all(not s["isRoad"] and len(s["path"]) == 2 for s in segments)


def test_route_path_dims_segments_outside_the_searched_stretch(scenario):
    client, _, data = scenario

    segments = client.get(
        f"/api/v1/trips/public/{data['trip_id']}/route-path",
        params={"origin_city_id": data["latacunga"], "destination_city_id": data["ambato"]},
    ).json()["segments"]

    assert [s["inSegment"] for s in segments] == [False, True, False]
