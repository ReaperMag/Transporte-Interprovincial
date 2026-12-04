from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.modules.accounts.models import Account, AccountType
from app.modules.buses.models import Bus, BusGroup, BusTemplate, SeatType, TemplateSeat
from app.modules.cooperatives.models import Cooperative
from app.modules.passengers.models import Passenger, PassengerCategory
from app.modules.reservations.models import Reservation, ReservationStatus
from app.modules.roles_permissions.seed import COOPERATIVE_CLERK_ROLE, ensure_default_roles
from app.modules.routes.models import City, Fare, Route, RouteStop, RouteType
from app.modules.schedules.models import Frequency, RouteSheet
from app.modules.staff.models import Staff, StaffPosition
from app.modules.trips.models import Trip
from app.modules.trips.service import ECUADOR_TIMEZONE


PASSWORD = "ClaveSegura123!"
ORIGIN = {"Origin": settings.frontend_origin}


def create_account(db, email, account_type, cooperative_id=None):
    role_id = None
    if account_type == AccountType.COOPERATIVE:
        role_id = ensure_default_roles(db)[COOPERATIVE_CLERK_ROLE].id
    account = Account(
        email=email,
        password_hash=hash_password(PASSWORD),
        account_type=account_type,
        cooperative_id=cooperative_id,
        role_id=role_id,
    )
    db.add(account)
    db.flush()
    return account


def login(client, email):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
        headers=ORIGIN,
    )
    assert response.status_code == 200, response.text


@pytest.fixture
def scenario(test_environment):
    """
    Cooperativa con la ruta Quito - Latacunga - Ambato - Loja,
    un bus de 4 asientos (2 normales y 2 VIP) y un viaje para mañana.
    """
    client, engine = test_environment

    with Session(engine) as db:
        cooperative = Cooperative(name="Cooperativa Andina", ruc="1790000000001")
        other_cooperative = Cooperative(name="Cooperativa Costa", ruc="0990000000001")
        db.add_all([cooperative, other_cooperative])
        db.flush()

        quito = City(name="Quito", province="Pichincha")
        latacunga = City(name="Latacunga", province="Cotopaxi")
        ambato = City(name="Ambato", province="Tungurahua")
        loja = City(name="Loja", province="Loja")
        db.add_all([quito, latacunga, ambato, loja])
        db.flush()

        route = Route(
            cooperative_id=cooperative.id,
            origin_city_id=quito.id,
            destination_city_id=loja.id,
            route_type=RouteType.WITH_STOPS,
            duration_minutes=720,
            stops=[
                RouteStop(city_id=latacunga.id, stop_order=1),
                RouteStop(city_id=ambato.id, stop_order=2),
            ],
        )
        db.add(route)
        db.flush()

        prices = {
            (quito.id, latacunga.id): "4.00",
            (latacunga.id, loja.id): "14.00",
            (quito.id, loja.id): "16.00",
            (quito.id, ambato.id): "6.00",
        }
        for (origin_id, destination_id), price in prices.items():
            for seat_type, extra in ((SeatType.NORMAL, 0), (SeatType.VIP, 2)):
                db.add(
                    Fare(
                        route_id=route.id,
                        origin_city_id=origin_id,
                        destination_city_id=destination_id,
                        seat_type=seat_type,
                        price=Decimal(price) + extra,
                    )
                )

        template = BusTemplate(
            cooperative_id=cooperative.id,
            name="Bus 4 asientos",
            rows=2,
            columns=2,
            seats=[
                TemplateSeat(number=1, row=1, column=1, seat_type=SeatType.VIP),
                TemplateSeat(number=2, row=1, column=2, seat_type=SeatType.VIP),
                TemplateSeat(number=3, row=2, column=1, seat_type=SeatType.NORMAL),
                TemplateSeat(number=4, row=2, column=2, seat_type=SeatType.NORMAL),
            ],
        )
        db.add(template)
        db.flush()

        bus = Bus(
            cooperative_id=cooperative.id,
            number="12",
            plate="PBA-1234",
            chassis_brand="Hino",
            body_brand="Miral",
            template_id=template.id,
        )
        db.add(bus)
        db.flush()

        frequency = Frequency(
            cooperative_id=cooperative.id,
            route_id=route.id,
            departure_time=time(8, 0),
            resolution_number="ANT-001",
        )
        db.add(frequency)
        db.flush()

        trip = Trip(
            cooperative_id=cooperative.id,
            frequency_id=frequency.id,
            bus_id=bus.id,
            departure_at=datetime.now(ECUADOR_TIMEZONE) + timedelta(days=1),
        )
        db.add(trip)

        create_account(db, "ana@example.com", AccountType.PASSENGER)
        create_account(db, "luis@example.com", AccountType.PASSENGER)

        clerk_account = create_account(
            db, "oficina@andina.ec", AccountType.COOPERATIVE, cooperative.id
        )
        db.add(
            Staff(
                cooperative_id=cooperative.id,
                account_id=clerk_account.id,
                first_name="Olga",
                last_name="Oficinista",
                id_number="1800000000",
                position=StaffPosition.CLERK,
            )
        )
        other_clerk = create_account(
            db, "oficina@costa.ec", AccountType.COOPERATIVE, other_cooperative.id
        )
        db.add(
            Staff(
                cooperative_id=other_cooperative.id,
                account_id=other_clerk.id,
                first_name="Carlos",
                last_name="Costa",
                id_number="0900000001",
                position=StaffPosition.CLERK,
            )
        )
        db.commit()

        seat_ids = {
            seat.number: seat.id
            for seat in db.scalars(select(TemplateSeat)).all()
        }

        data = {
            "trip_id": trip.id,
            "seats": seat_ids,
            "quito": quito.id,
            "latacunga": latacunga.id,
            "ambato": ambato.id,
            "loja": loja.id,
            "route_id": route.id,
        }

    return client, engine, data


def passenger(id_number="1711111110", first_name="Ana", last_name="Perez"):
    return {
        "idNumber": id_number,
        "firstName": first_name,
        "lastName": last_name,
    }


def reservation_payload(data, origin, destination, seats):
    return {
        "tripId": data["trip_id"],
        "originCityId": data[origin],
        "destinationCityId": data[destination],
        "seats": [
            {"seatId": data["seats"][number], "passenger": person}
            for number, person in seats
        ],
    }


def seat_map(client, data, origin, destination):
    response = client.get(
        f"/api/v1/reservations/trips/{data['trip_id']}/seats",
        params={
            "origin_city_id": data[origin],
            "destination_city_id": data[destination],
        },
    )
    assert response.status_code == 200, response.text
    return {seat["number"]: seat["isAvailable"] for seat in response.json()["seats"]}


def test_all_seats_are_available_before_any_reservation(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    assert seat_map(client, data, "quito", "loja") == {
        1: True,
        2: True,
        3: True,
        4: True,
    }


def test_public_seat_map_shows_segment_availability_and_fares_without_passenger_data(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")
    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "latacunga", [(4, passenger())]),
        headers=ORIGIN,
    )
    assert response.status_code == 201
    client.cookies.clear()

    url = f"/api/v1/reservations/public/trips/{data['trip_id']}/seats"
    overlap = client.get(
        url, params={"origin_city_id": data["quito"], "destination_city_id": data["ambato"]}
    )
    assert overlap.status_code == 200
    assert overlap.headers["cache-control"] == "no-store"
    body = overlap.json()
    assert set(body) == {
        "tripId", "originCityId", "destinationCityId", "busTemplateId",
        "floors", "rows", "columns", "seats", "fares", "routeStops",
        "totalDistanceKm",
    }
    assert all(
        set(seat) == {"seatId", "number", "floor", "row", "column", "seatType", "isAvailable"}
        for seat in body["seats"]
    )
    assert {seat["number"]: seat["isAvailable"] for seat in body["seats"]}[4] is False
    assert {fare["seatType"]: Decimal(fare["price"]) for fare in body["fares"]} == {
        "normal": Decimal("6.00"),
        "vip": Decimal("8.00"),
    }

    non_overlap = client.get(
        url, params={"origin_city_id": data["latacunga"], "destination_city_id": data["loja"]}
    )
    assert non_overlap.status_code == 200
    assert {seat["number"]: seat["isAvailable"] for seat in non_overlap.json()["seats"]}[4] is True
    assert client.post("/api/v1/reservations", json={}).status_code == 401


def test_public_seat_map_does_not_modify_expired_reservations(scenario):
    client, engine, data = scenario
    login(client, "ana@example.com")
    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    assert response.status_code == 201
    reservation_id = response.json()["id"]
    with Session(engine) as db:
        reservation = db.get(Reservation, reservation_id)
        reservation.expires_at = datetime.now(ECUADOR_TIMEZONE) - timedelta(minutes=1)
        db.commit()
    client.cookies.clear()
    response = client.get(
        f"/api/v1/reservations/public/trips/{data['trip_id']}/seats",
        params={"origin_city_id": data["quito"], "destination_city_id": data["loja"]},
    )
    assert response.status_code == 200
    assert {seat["number"]: seat["isAvailable"] for seat in response.json()["seats"]}[1] is True
    with Session(engine) as db:
        assert db.get(Reservation, reservation_id).status == ReservationStatus.PENDING_PAYMENT


def test_public_seat_map_rejects_unpublished_and_invalid_trips(scenario):
    client, engine, data = scenario
    url = f"/api/v1/reservations/public/trips/{data['trip_id']}/seats"
    params = {"origin_city_id": data["loja"], "destination_city_id": data["quito"]}
    assert client.get(url, params=params).status_code == 422
    with Session(engine) as db:
        trip = db.get(Trip, data["trip_id"])
        group = BusGroup(cooperative_id=trip.cooperative_id, name="Prueba")
        db.add(group)
        db.flush()
        sheet = RouteSheet(
            cooperative_id=trip.cooperative_id,
            bus_group_id=group.id,
            service_date=trip.departure_at.date(),
        )
        db.add(sheet)
        db.flush()
        trip.route_sheet_id = sheet.id
        db.commit()
    params = {"origin_city_id": data["quito"], "destination_city_id": data["loja"]}
    assert client.get(url, params=params).status_code == 404


def test_passenger_searches_trip_and_selects_a_fareable_seat(scenario):
    client, engine, data = scenario
    login(client, "ana@example.com")
    with Session(engine) as db:
        travel_date = db.get(Trip, data["trip_id"]).departure_at.date().isoformat()

    search = client.get(
        "/api/v1/trips/search",
        params={
            "origin_city_id": data["quito"],
            "destination_city_id": data["loja"],
            "travel_date": travel_date,
        },
    )
    assert search.status_code == 200, search.text
    results = search.json()
    assert len(results) == 1
    trip = results[0]
    assert trip["tripId"] == data["trip_id"]
    fares = {fare["seatType"]: float(fare["price"]) for fare in trip["fares"]}
    assert fares == {"normal": 16.0, "vip": 18.0}

    seats = client.get(
        f"/api/v1/reservations/trips/{trip['tripId']}/seats",
        params={
            "origin_city_id": trip["originCityId"],
            "destination_city_id": trip["destinationCityId"],
        },
    )
    assert seats.status_code == 200, seats.text
    assert any(seat["number"] == 3 and seat["isAvailable"] for seat in seats.json()["seats"])

    reservation = client.post(
        "/api/v1/reservations",
        json=reservation_payload(
            data,
            "quito",
            "loja",
            [(3, passenger())],
        ),
        headers=ORIGIN,
    )
    assert reservation.status_code == 201, reservation.text
    assert float(reservation.json()["seats"][0]["price"]) == 16.0


def test_office_user_searches_only_cooperative_trips_and_sells_ticket(scenario):
    client, engine, data = scenario
    with Session(engine) as db:
        travel_date = db.get(Trip, data["trip_id"]).departure_at.date().isoformat()

    login(client, "oficina@andina.ec")
    cities = client.get("/api/v1/trips/cities-for-sale")
    assert cities.status_code == 200, cities.text
    assert {city["id"] for city in cities.json()} == {
        data["quito"],
        data["loja"],
    }
    search = client.get(
        "/api/v1/trips/search-for-sale",
        params={
            "origin_city_id": data["quito"],
            "destination_city_id": data["loja"],
            "travel_date": travel_date,
        },
    )
    assert search.status_code == 200, search.text
    assert [trip["tripId"] for trip in search.json()] == [data["trip_id"]]

    reservation = client.post(
        "/api/v1/reservations/office",
        json=reservation_payload(
            data,
            "quito",
            "loja",
            [(3, passenger())],
        ),
        headers=ORIGIN,
    )
    assert reservation.status_code == 201, reservation.text
    reservation_id = reservation.json()["id"]

    payment = client.post(
        f"/api/v1/payments/reservations/{reservation_id}/cash",
        headers=ORIGIN,
    )
    assert payment.status_code == 201, payment.text
    assert payment.json()["status"] == "approved"

    tickets = client.get(f"/api/v1/tickets/reservations/{reservation_id}")
    assert tickets.status_code == 200, tickets.text
    assert len(tickets.json()) == 1
    assert tickets.json()[0]["passengerIdNumber"] == "1711111110"


def test_passenger_reservation_must_match_requested_seat_type_quantities(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    payload = reservation_payload(
        data,
        "quito",
        "loja",
        [(1, passenger()), (3, passenger("1722222229", "Pedro", "Perez"))],
    )
    payload["seatSelections"] = [
        {"seatType": "vip", "quantity": 2},
    ]
    mismatch = client.post("/api/v1/reservations", json=payload, headers=ORIGIN)
    assert mismatch.status_code == 409

    payload["seatSelections"] = [
        {"seatType": "vip", "quantity": 1},
        {"seatType": "normal", "quantity": 1},
    ]
    match = client.post("/api/v1/reservations", json=payload, headers=ORIGIN)
    assert match.status_code == 201, match.text


def test_passenger_reserves_seats_with_fare_and_time_limit(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(
            data,
            "quito",
            "loja",
            [(1, passenger()), (3, passenger("1722222229", "Pedro", "Perez"))],
        ),
        headers=ORIGIN,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending_payment"
    # Asiento 1 VIP (18.00) + asiento 3 normal (16.00)
    assert Decimal(body["total"]) == Decimal("34.00")
    # Por defecto hay 5 minutos para subir el comprobante.
    expires_at = datetime.fromisoformat(body["expiresAt"]).replace(tzinfo=ECUADOR_TIMEZONE)
    remaining = expires_at - datetime.now(ECUADOR_TIMEZONE)
    assert timedelta(minutes=4) < remaining <= timedelta(minutes=5)
    assert {seat["seatNumber"] for seat in body["seats"]} == {1, 3}

    occupied = seat_map(client, data, "quito", "loja")
    assert occupied[1] is False
    assert occupied[3] is False
    assert occupied[2] is True


def test_seat_is_free_on_segments_that_do_not_overlap(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "latacunga", [(4, passenger())]),
        headers=ORIGIN,
    )
    assert response.status_code == 201, response.text

    # Quito - Latacunga no se cruza con Latacunga - Loja.
    assert seat_map(client, data, "latacunga", "loja")[4] is True
    # Quito - Ambato sí pasa por el tramo Quito - Latacunga.
    assert seat_map(client, data, "quito", "ambato")[4] is False

    second = client.post(
        "/api/v1/reservations",
        json=reservation_payload(
            data, "latacunga", "loja", [(4, passenger("1733333338", "Rosa", "Lema"))]
        ),
        headers=ORIGIN,
    )
    assert second.status_code == 201, second.text


def test_cannot_reserve_an_occupied_seat(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    payload = reservation_payload(data, "quito", "loja", [(2, passenger())])
    assert client.post("/api/v1/reservations", json=payload, headers=ORIGIN).status_code == 201

    login(client, "luis@example.com")
    repeated = client.post(
        "/api/v1/reservations",
        json=reservation_payload(
            data, "quito", "ambato", [(2, passenger("1744444447", "Luis", "Mora"))]
        ),
        headers=ORIGIN,
    )
    assert repeated.status_code == 409


def test_discount_follows_the_declared_category(scenario):
    client, engine, data = scenario

    # Elena ya existe como pasajera regular y sin verificar.
    with Session(engine) as db:
        db.add(Passenger(id_number="1755555552", first_name="Elena", last_name="Vaca"))
        db.commit()

    senior = passenger("1755555552", "Elena", "Vaca")
    senior["category"] = "senior"
    child = passenger("1756660013", "Mateo", "Vaca")
    child["category"] = "minor"

    login(client, "ana@example.com")
    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(
            data,
            "quito",
            "loja",
            [(1, senior), (3, child), (4, passenger("1756770028", "Rosa", "Vaca"))],
        ),
        headers=ORIGIN,
    )

    assert response.status_code == 201, response.text
    seats = {seat["seatNumber"]: seat for seat in response.json()["seats"]}

    # Asiento 1 VIP: 18.00 con 50 % de descuento.
    assert seats[1]["passengerCategory"] == "senior"
    assert Decimal(seats[1]["discountAmount"]) == Decimal("9.00")
    assert Decimal(seats[1]["price"]) == Decimal("9.00")
    # Asiento 3 normal: 16.00 con 50 % de descuento.
    assert seats[3]["passengerCategory"] == "minor"
    assert Decimal(seats[3]["price"]) == Decimal("8.00")
    # Sin categoría declarada se cobra la tarifa completa.
    assert seats[4]["passengerCategory"] == "regular"
    assert Decimal(seats[4]["discountAmount"]) == Decimal("0.00")
    assert Decimal(response.json()["total"]) == Decimal("33.00")


def test_clerk_applies_the_category_the_buyer_declares(scenario):
    client, _, data = scenario
    login(client, "oficina@andina.ec")

    person = passenger("1756880033", "Luz", "Mora")
    person["category"] = "disability"
    response = client.post(
        "/api/v1/reservations/office",
        json=reservation_payload(data, "quito", "loja", [(4, person)]),
        headers=ORIGIN,
    )

    assert response.status_code == 201, response.text
    seat = response.json()["seats"][0]
    assert seat["passengerCategory"] == "disability"
    assert Decimal(seat["price"]) == Decimal("8.00")


def test_expired_reservation_releases_its_seats(scenario):
    client, engine, data = scenario
    login(client, "ana@example.com")

    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    reservation_id = response.json()["id"]

    with Session(engine) as db:
        reservation = db.get(Reservation, reservation_id)
        reservation.expires_at = datetime.now(ECUADOR_TIMEZONE) - timedelta(minutes=1)
        db.commit()

    assert seat_map(client, data, "quito", "loja")[1] is True

    detail = client.get(f"/api/v1/reservations/{reservation_id}")
    assert detail.json()["status"] == "expired"


def test_passenger_can_cancel_a_pending_reservation(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    created = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(2, passenger())]),
        headers=ORIGIN,
    )
    reservation_id = created.json()["id"]

    cancelled = client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=ORIGIN,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert seat_map(client, data, "quito", "loja")[2] is True

    again = client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=ORIGIN,
    )
    assert again.status_code == 409


def test_passenger_only_sees_own_reservations(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")
    created = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    reservation_id = created.json()["id"]

    mine = client.get("/api/v1/reservations/me")
    assert [item["id"] for item in mine.json()] == [reservation_id]

    login(client, "luis@example.com")
    assert client.get("/api/v1/reservations/me").json() == []
    assert client.get(f"/api/v1/reservations/{reservation_id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/reservations/{reservation_id}/cancel", headers=ORIGIN
        ).status_code
        == 404
    )


def test_clerk_reserves_in_the_office(scenario):
    client, engine, data = scenario
    login(client, "oficina@andina.ec")

    response = client.post(
        "/api/v1/reservations/office",
        json=reservation_payload(
            data, "quito", "loja", [(3, passenger("1756770044", "Juan", "Paz"))]
        ),
        headers=ORIGIN,
    )

    assert response.status_code == 201, response.text
    reservation_id = response.json()["id"]

    with Session(engine) as db:
        reservation = db.get(Reservation, reservation_id)
        assert reservation.buyer_account_id is None
        assert reservation.sold_by_id is not None
        assert reservation.status == ReservationStatus.PENDING_PAYMENT

    # El oficinista puede ver y cancelar las reservas de su cooperativa.
    assert client.get(f"/api/v1/reservations/{reservation_id}").status_code == 200


def test_office_sale_is_limited_to_staff_of_the_trip_cooperative(scenario):
    client, _, data = scenario
    payload = reservation_payload(data, "quito", "loja", [(3, passenger())])

    login(client, "ana@example.com")
    assert (
        client.post("/api/v1/reservations/office", json=payload, headers=ORIGIN).status_code
        == 403
    )

    login(client, "oficina@costa.ec")
    assert (
        client.post("/api/v1/reservations/office", json=payload, headers=ORIGIN).status_code
        == 404
    )


def test_rejects_invalid_segments(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    reverse = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "loja", "quito", [(1, passenger())]),
        headers=ORIGIN,
    )
    assert reverse.status_code == 422

    # Ambato - Loja no tiene una tarifa registrada: usa el cálculo provisional.
    provisional_fare = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "ambato", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    assert provisional_fare.status_code == 201
    assert provisional_fare.json()["seats"][0]["basePrice"] == "6.00"


def test_direct_route_only_sells_from_its_origin(scenario):
    client, engine, data = scenario

    with Session(engine) as db:
        route = db.get(Route, data["route_id"])
        route.route_type = RouteType.DIRECT
        db.commit()

    login(client, "ana@example.com")
    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "latacunga", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    assert response.status_code == 422


def test_reservation_requires_the_frontend_origin(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    response = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "quito", "loja", [(1, passenger())]),
    )
    assert response.status_code == 403


def test_rejects_repeated_seats_or_passengers(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    repeated_seat = reservation_payload(
        data,
        "quito",
        "loja",
        [(1, passenger()), (1, passenger("1756880058", "Eva", "Rios"))],
    )
    assert (
        client.post("/api/v1/reservations", json=repeated_seat, headers=ORIGIN).status_code
        == 422
    )

    repeated_passenger = reservation_payload(
        data, "quito", "loja", [(1, passenger()), (2, passenger())]
    )
    assert (
        client.post(
            "/api/v1/reservations", json=repeated_passenger, headers=ORIGIN
        ).status_code
        == 422
    )
