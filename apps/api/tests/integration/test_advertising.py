import asyncio
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, delete, event, select, text
from sqlalchemy.orm import Session

from app import main
from app.core.config import settings
from app.core.security import hash_password
from app.modules.accounts.models import Account, AccountType
from app.modules.advertising import service
from app.modules.advertising.models import (
    AdvertisementStatus,
    AdvertisingPaymentStatus,
    CooperativeAdvertisingAssignment,
    RouteAdvertisement,
)
from app.modules.advertising.schema import ensure_cooperative_advertising_assignments
from app.modules.buses.models import Bus, TemplateSeat
from app.modules.cooperatives.models import Cooperative
from app.modules.roles_permissions.seed import (
    COOPERATIVE_ADMIN_ROLE,
    ensure_default_roles,
)
from app.modules.routes.models import Route
from app.modules.schedules.models import Frequency
from app.modules.trips.models import Trip
from test_reservations import ORIGIN, PASSWORD, scenario


ADVERTISING_URL = "/api/v1/cooperatives/me/advertising"


def create_cooperative_admin(
    engine,
    cooperative_id: int,
    email: str,
    assigned_slots: int = 5,
) -> None:
    with Session(engine) as db:
        role = ensure_default_roles(db)[COOPERATIVE_ADMIN_ROLE]
        assignment = db.scalar(
            select(CooperativeAdvertisingAssignment).where(
                CooperativeAdvertisingAssignment.cooperative_id == cooperative_id
            )
        )
        if assignment is None:
            db.add(
                CooperativeAdvertisingAssignment(
                    cooperative_id=cooperative_id,
                    assigned_slots=assigned_slots,
                )
            )
        db.add(
            Account(
                email=email,
                password_hash=hash_password(PASSWORD),
                account_type=AccountType.COOPERATIVE,
                cooperative_id=cooperative_id,
                role_id=role.id,
            )
        )
        db.commit()


def create_super_admin(engine) -> None:
    with Session(engine) as db:
        db.add(
            Account(
                email="publicidad-admin@example.com",
                password_hash=hash_password(PASSWORD),
                account_type=AccountType.SUPER_ADMIN,
            )
        )
        db.commit()


def login(client, email: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
        headers=ORIGIN,
    )
    assert response.status_code == 200, response.text


def cooperative_id_for_route(engine, route_id: int) -> int:
    with Session(engine) as db:
        return db.scalar(select(Route.cooperative_id).where(Route.id == route_id))


def create_advertisement(client, route_id: int, duration_days: int = 3):
    return client.post(
        ADVERTISING_URL,
        json={
            "routeId": route_id,
            "durationDays": duration_days,
            "paymentMethod": "transfer",
        },
        headers=ORIGIN,
    )


def pay_advertisement(
    client,
    advertisement_id: int,
    card_number: str = "5555555555554444",
    expiry_date: str = "2027-01",
    security_code: str = "123",
):
    return client.post(
        f"{ADVERTISING_URL}/{advertisement_id}/simulate-payment",
        json={
            "cardNumber": card_number,
            "expiryDate": expiry_date,
            "securityCode": security_code,
        },
        headers=ORIGIN,
    )


def create_second_eligible_route(engine, route_id: int) -> int:
    with Session(engine) as db:
        original_route = db.get(Route, route_id)
        original_frequency = db.scalar(
            select(Frequency).where(Frequency.route_id == route_id)
        )
        original_trip = db.scalar(
            select(Trip)
            .join(Frequency, Trip.frequency_id == Frequency.id)
            .where(Frequency.route_id == route_id)
        )
        route = Route(
            cooperative_id=original_route.cooperative_id,
            origin_city_id=original_route.origin_city_id,
            destination_city_id=original_route.destination_city_id,
            route_type=original_route.route_type,
            duration_minutes=original_route.duration_minutes,
            bus_group_id=original_route.bus_group_id,
        )
        db.add(route)
        db.flush()
        frequency = Frequency(
            cooperative_id=original_frequency.cooperative_id,
            route_id=route.id,
            bus_group_id=original_frequency.bus_group_id,
            departure_time=original_frequency.departure_time,
            resolution_number="ANT-AD-002",
        )
        db.add(frequency)
        db.flush()
        db.add(
            Trip(
                cooperative_id=original_trip.cooperative_id,
                frequency_id=frequency.id,
                bus_id=original_trip.bus_id,
                template_id=original_trip.template_id,
                departure_at=original_trip.departure_at + timedelta(days=2),
            )
        )
        db.commit()
        return route.id


def test_advertisement_calculates_total_and_registers_pending_payment(
    scenario,
    monkeypatch,
):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "publicidad-a@example.com")
    login(client, "publicidad-a@example.com")

    rate = client.get("/api/v1/advertising/daily-rate")
    assert rate.status_code == 200
    assert Decimal(rate.json()["dailyRate"]) == Decimal("2.00")

    eligible = client.get(f"{ADVERTISING_URL}/eligible-routes")
    assert eligible.status_code == 200
    assert [route["id"] for route in eligible.json()] == [data["route_id"]]

    response = create_advertisement(client, data["route_id"], duration_days=5)

    assert response.status_code == 201, response.text
    advertisement = response.json()
    assert advertisement["status"] == "pending"
    assert advertisement["dailyRate"] == "2.00"
    assert advertisement["totalAmount"] == "10.00"
    assert advertisement["startsAt"] is None
    assert advertisement["expiresAt"] is None
    assert advertisement["payment"]["amount"] == "10.00"
    assert advertisement["payment"]["status"] == "pending"
    assert advertisement["payment"]["attemptedAt"] is not None
    monkeypatch.setattr(settings, "advertising_daily_rate", Decimal("9.00"))
    assert client.get(f"{ADVERTISING_URL}/{advertisement['id']}").json()[
        "dailyRate"
    ] == "2.00"
    assert [item["id"] for item in client.get(ADVERTISING_URL).json()] == [
        advertisement["id"]
    ]
    assert client.get(
        f"{ADVERTISING_URL}/eligible-routes"
    ).json() == []


def test_advertisement_requires_a_positive_integer_duration(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "duracion@example.com")
    login(client, "duracion@example.com")

    response = create_advertisement(client, data["route_id"], duration_days=0)

    assert response.status_code == 422


def test_advertisement_rejects_client_supplied_price_dates_and_status(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "datos-cliente@example.com")
    login(client, "datos-cliente@example.com")

    response = client.post(
        ADVERTISING_URL,
        json={
            "routeId": data["route_id"],
            "durationDays": 3,
            "paymentMethod": "transfer",
            "dailyRate": "0.01",
            "totalAmount": "0.01",
            "startsAt": "2026-01-01T00:00:00Z",
            "status": "active",
        },
        headers=ORIGIN,
    )

    assert response.status_code == 422
    assert client.get(ADVERTISING_URL).json() == []


def test_inactive_route_cannot_be_advertised(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "inactiva@example.com")
    with Session(engine) as db:
        route = db.get(Route, data["route_id"])
        route.is_active = False
        db.commit()
    login(client, "inactiva@example.com")

    response = create_advertisement(client, data["route_id"])

    assert response.status_code == 409


def test_route_without_upcoming_trips_cannot_be_advertised(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "sin-viajes@example.com")
    with Session(engine) as db:
        trip = db.get(Trip, data["trip_id"])
        trip.departure_at = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()
    login(client, "sin-viajes@example.com")

    response = create_advertisement(client, data["route_id"])

    assert response.status_code == 409


def test_route_with_no_available_seats_cannot_be_advertised(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "sin-asientos@example.com")
    with Session(engine) as db:
        trip = db.get(Trip, data["trip_id"])
        bus = db.get(Bus, trip.bus_id)
        db.execute(
            delete(TemplateSeat).where(TemplateSeat.template_id == bus.template_id)
        )
        db.commit()
    login(client, "sin-asientos@example.com")

    response = create_advertisement(client, data["route_id"])

    assert response.status_code == 409


def test_duplicate_route_is_rejected(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "duplicada@example.com")
    login(client, "duplicada@example.com")

    first = create_advertisement(client, data["route_id"])
    duplicate = create_advertisement(client, data["route_id"])

    assert first.status_code == 201, first.text
    assert duplicate.status_code == 409


def test_cooperative_slot_limit_rejects_another_route(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    second_route_id = create_second_eligible_route(engine, data["route_id"])
    create_cooperative_admin(
        engine,
        cooperative_id,
        "limite@example.com",
        assigned_slots=1,
    )
    login(client, "limite@example.com")

    first = create_advertisement(client, data["route_id"])
    assert first.status_code == 201, first.text
    assert pay_advertisement(client, first.json()["id"]).status_code == 200
    second = create_advertisement(client, second_route_id)
    slots = client.get(f"{ADVERTISING_URL}/slots")

    assert second.status_code == 409
    assert slots.json() == {
        "assignedSlots": 1,
        "occupiedSlots": 1,
        "availableSlots": 0,
    }


def test_cooperative_cannot_read_another_cooperatives_advertisement(scenario):
    client, engine, data = scenario
    first_cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    with Session(engine) as db:
        second_cooperative_id = db.scalar(
            select(Cooperative.id).where(Cooperative.name == "Cooperativa Costa")
        )
    create_cooperative_admin(engine, first_cooperative_id, "duena@example.com")
    create_cooperative_admin(
        engine,
        second_cooperative_id,
        "ajena@example.com",
        assigned_slots=3,
    )
    login(client, "duena@example.com")
    created = create_advertisement(client, data["route_id"])
    assert created.status_code == 201, created.text
    advertisement_id = created.json()["id"]

    login(client, "ajena@example.com")

    assert client.get(f"{ADVERTISING_URL}/{advertisement_id}").status_code == 404
    assert client.get(ADVERTISING_URL).json() == []
    assert client.get(
        f"{ADVERTISING_URL}/slots?cooperative_id={first_cooperative_id}"
    ).json()["assignedSlots"] == 3
    assert create_advertisement(client, data["route_id"]).status_code == 409
    assert pay_advertisement(client, advertisement_id).status_code == 404


def test_approval_sets_start_and_expiration_from_approval_time(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "aprobacion@example.com")
    login(client, "aprobacion@example.com")
    created = create_advertisement(client, data["route_id"], duration_days=4)
    assert created.status_code == 201, created.text

    approved_at = datetime.now(timezone.utc)
    with Session(engine) as db:
        advertisement = service.approve_advertisement_payment(
            db,
            cooperative_id,
            created.json()["id"],
            approved_at=approved_at,
        )

    start = advertisement["starts_at"]
    expiration = advertisement["expires_at"]
    payment_approval = advertisement["payment"]["approved_at"]
    assert advertisement["status"] == "active"
    assert start == approved_at
    assert payment_approval == approved_at
    assert expiration - start == timedelta(days=4)
    assert created.json()["id"] in {
        item["id"] for item in client.get("/api/v1/advertising/active").json()
    }
    active_response = client.get("/api/v1/advertising/active")
    assert active_response.headers["X-Advertising-Rotation-Seconds"] == "30"


@pytest.mark.parametrize("card_number", ("5555555555554444", "4111111111111111"))
def test_valid_simulated_payment_activates_advertisement_transactionally(
    scenario, card_number
):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "pago-aprobado@example.com")
    login(client, "pago-aprobado@example.com")
    created = create_advertisement(client, data["route_id"], duration_days=7)
    assert created.status_code == 201, created.text

    paid = pay_advertisement(client, created.json()["id"], card_number=card_number)

    assert paid.status_code == 200, paid.text
    assert card_number not in paid.text
    assert '"123"' not in paid.text
    advertisement = paid.json()
    assert advertisement["status"] == "active"
    assert advertisement["payment"]["status"] == "approved"
    assert advertisement["payment"]["amount"] == "14.00"
    assert advertisement["startsAt"] == advertisement["payment"]["approvedAt"]
    start = datetime.fromisoformat(advertisement["startsAt"])
    expiration = datetime.fromisoformat(advertisement["expiresAt"])
    assert expiration - start == timedelta(days=7)
    assert [attempt["status"] for attempt in advertisement["paymentHistory"]] == [
        "approved"
    ]


def test_invalid_simulated_payment_is_recorded_without_exposing_card_data(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "pago-rechazado@example.com")
    login(client, "pago-rechazado@example.com")
    created = create_advertisement(client, data["route_id"])
    assert created.status_code == 201, created.text
    card_number = "5555555555554445"
    security_code = "987"

    rejected = pay_advertisement(
        client,
        created.json()["id"],
        card_number=card_number,
        security_code=security_code,
    )

    assert rejected.status_code == 422
    assert card_number not in rejected.text
    assert security_code not in rejected.text
    advertisement = client.get(f"{ADVERTISING_URL}/{created.json()['id']}").json()
    assert advertisement["status"] == "pending"
    assert advertisement["startsAt"] is None
    assert advertisement["expiresAt"] is None
    assert advertisement["payment"]["status"] == "rejected"
    assert advertisement["paymentHistory"][0]["status"] == "rejected"
    assert all(
        item["id"] != created.json()["id"]
        for item in client.get("/api/v1/advertising/active").json()
    )
    assert client.get(f"{ADVERTISING_URL}/slots").json()["occupiedSlots"] == 0


def test_cooperative_can_retry_a_rejected_payment_and_history_is_preserved(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "reintento@example.com")
    login(client, "reintento@example.com")
    created = create_advertisement(client, data["route_id"])
    assert created.status_code == 201, created.text
    advertisement_id = created.json()["id"]

    rejected = pay_advertisement(client, advertisement_id, card_number="5555555555554445")
    approved = pay_advertisement(client, advertisement_id)

    assert rejected.status_code == 422
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "active"
    assert [attempt["status"] for attempt in approved.json()["paymentHistory"]] == [
        "rejected",
        "approved",
    ]


def test_advertising_administration_is_restricted_to_admins(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "admin-solo-coop@example.com")
    login(client, "admin-solo-coop@example.com")

    overview = client.get("/api/v1/admin/advertising")
    update = client.put(
        f"/api/v1/admin/advertising/assignments/{cooperative_id}",
        json={"assignedSlots": 10},
        headers=ORIGIN,
    )

    assert overview.status_code == 403
    assert update.status_code == 403


def test_admin_can_filter_history_and_adjust_a_cooperative_assignment(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    second_route_id = create_second_eligible_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "historial-admin-coop@example.com")
    login(client, "historial-admin-coop@example.com")
    first = create_advertisement(client, data["route_id"])
    second = create_advertisement(client, second_route_id)
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert pay_advertisement(client, first.json()["id"]).status_code == 200
    client.post("/api/v1/auth/logout", headers=ORIGIN)

    create_super_admin(engine)
    login(client, "publicidad-admin@example.com")
    overview = client.get(
        f"/api/v1/admin/advertising?cooperative_id={cooperative_id}&status=active"
    )

    assert overview.status_code == 200, overview.text
    data_out = overview.json()
    assert len(data_out["items"]) == 1
    assert data_out["items"][0]["id"] == first.json()["id"]
    assert data_out["items"][0]["cooperativeName"] == "Cooperativa Andina"
    assert data_out["items"][0]["paymentHistory"][0]["status"] == "approved"
    assert data_out["summary"]["activeAdvertisements"] == 1
    assert data_out["summary"]["approvedPayments"] == 1
    assignment = next(
        item
        for item in data_out["assignments"]
        if item["cooperativeId"] == cooperative_id
    )
    assert assignment["assignedSlots"] == 5
    assert assignment["occupiedSlots"] == 1

    reduced = client.put(
        f"/api/v1/admin/advertising/assignments/{cooperative_id}",
        json={"assignedSlots": 0},
        headers=ORIGIN,
    )

    assert reduced.status_code == 200, reduced.text
    reduced_assignment = next(
        item
        for item in reduced.json()["assignments"]
        if item["cooperativeId"] == cooperative_id
    )
    assert reduced_assignment["assignedSlots"] == 0
    assert reduced_assignment["occupiedSlots"] == 1
    assert reduced_assignment["availableSlots"] == 0
    assert reduced_assignment["updatedByEmail"] == "publicidad-admin@example.com"
    preserved_ad = next(
        item
        for item in reduced.json()["items"]
        if item["id"] == first.json()["id"]
    )
    assert preserved_ad["status"] == "active"
    assert preserved_ad["payment"]["status"] == "approved"

    updated = client.put(
        f"/api/v1/admin/advertising/assignments/{cooperative_id}",
        json={"assignedSlots": 3},
        headers=ORIGIN,
    )
    assert updated.status_code == 200, updated.text
    updated_assignment = next(
        item
        for item in updated.json()["assignments"]
        if item["cooperativeId"] == cooperative_id
    )
    assert updated_assignment["assignedSlots"] == 3


def test_admin_assigns_independent_limits_and_cooperative_sees_own_only(scenario):
    client, engine, data = scenario
    first_cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    with Session(engine) as db:
        second_cooperative_id = db.scalar(
            select(Cooperative.id).where(Cooperative.name == "Cooperativa Costa")
        )
    create_cooperative_admin(engine, first_cooperative_id, "asignada-a@example.com")
    create_cooperative_admin(engine, second_cooperative_id, "asignada-b@example.com")
    create_super_admin(engine)
    login(client, "publicidad-admin@example.com")

    first_update = client.put(
        f"/api/v1/admin/advertising/assignments/{first_cooperative_id}",
        json={"assignedSlots": 5},
        headers=ORIGIN,
    )
    second_update = client.put(
        f"/api/v1/admin/advertising/assignments/{second_cooperative_id}",
        json={"assignedSlots": 3},
        headers=ORIGIN,
    )

    assert first_update.status_code == 200, first_update.text
    assert second_update.status_code == 200, second_update.text
    assignments = {
        item["cooperativeId"]: item["assignedSlots"]
        for item in second_update.json()["assignments"]
    }
    assert assignments[first_cooperative_id] == 5
    assert assignments[second_cooperative_id] == 3

    login(client, "asignada-a@example.com")
    own_slots = client.get(f"{ADVERTISING_URL}/slots")
    assert own_slots.json()["assignedSlots"] == 5
    login(client, "asignada-b@example.com")
    other_slots = client.get(
        f"{ADVERTISING_URL}/slots?cooperative_id={first_cooperative_id}"
    )
    assert other_slots.json()["assignedSlots"] == 3


def test_admin_rejects_negative_or_fractional_assignment(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "asignacion-invalida@example.com")
    create_super_admin(engine)
    login(client, "publicidad-admin@example.com")

    negative = client.put(
        f"/api/v1/admin/advertising/assignments/{cooperative_id}",
        json={"assignedSlots": -1},
        headers=ORIGIN,
    )
    fractional = client.put(
        f"/api/v1/admin/advertising/assignments/{cooperative_id}",
        json={"assignedSlots": 1.5},
        headers=ORIGIN,
    )

    assert negative.status_code == 422
    assert fractional.status_code == 422


def test_rejected_payment_does_not_activate_advertisement(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "rechazo@example.com")
    login(client, "rechazo@example.com")
    created = create_advertisement(client, data["route_id"])
    assert created.status_code == 201, created.text

    with Session(engine) as db:
        rejected = service.reject_advertisement_payment(
            db,
            cooperative_id,
            created.json()["id"],
        )

    assert rejected["status"] == AdvertisementStatus.PENDING.value
    assert rejected["payment"]["status"] == AdvertisingPaymentStatus.REJECTED.value
    assert all(
        item["id"] != created.json()["id"]
        for item in client.get("/api/v1/advertising/active").json()
    )


def test_expired_advertisements_are_not_public_and_can_be_expired_by_admin(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "expiracion@example.com")
    login(client, "expiracion@example.com")
    created = create_advertisement(client, data["route_id"], duration_days=1)
    assert created.status_code == 201, created.text
    with Session(engine) as db:
        advertisement = db.get(RouteAdvertisement, created.json()["id"])
        advertisement.status = AdvertisementStatus.ACTIVE
        advertisement.starts_at = datetime.now(timezone.utc) - timedelta(days=2)
        advertisement.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        advertisement.payment.status = AdvertisingPaymentStatus.APPROVED
        advertisement.payment.approved_at = advertisement.starts_at
        db.commit()

    assert client.post(
        "/api/v1/admin/advertising/expire",
        headers=ORIGIN,
    ).status_code == 403

    create_super_admin(engine)
    login(client, "publicidad-admin@example.com")
    expired = client.post("/api/v1/admin/advertising/expire", headers=ORIGIN)

    assert expired.status_code == 200, expired.text
    assert expired.json()["expiredCount"] == 1
    assert all(
        item["id"] != created.json()["id"]
        for item in client.get("/api/v1/advertising/active").json()
    )
    with Session(engine) as db:
        assert db.get(RouteAdvertisement, created.json()["id"]).status == (
            AdvertisementStatus.EXPIRED
        )
    login(client, "expiracion@example.com")
    assert client.get(ADVERTISING_URL).json()[0]["status"] == "expired"
    assert client.get(f"{ADVERTISING_URL}/slots").json()["occupiedSlots"] == 0
    login(client, "publicidad-admin@example.com")
    admin_items = client.get("/api/v1/admin/advertising").json()["items"]
    assert any(item["id"] == created.json()["id"] for item in admin_items)


def test_public_advertisements_require_paid_active_routes_with_available_trips(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "vitrina@example.com")
    login(client, "vitrina@example.com")
    created = create_advertisement(client, data["route_id"])
    assert created.status_code == 201, created.text
    advertisement_id = created.json()["id"]

    assert client.get("/api/v1/advertising/active").json() == []

    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        advertisement = db.get(RouteAdvertisement, advertisement_id)
        advertisement.status = AdvertisementStatus.ACTIVE
        advertisement.starts_at = now - timedelta(minutes=1)
        advertisement.expires_at = now + timedelta(days=3)
        advertisement.payment.status = AdvertisingPaymentStatus.APPROVED
        advertisement.payment.approved_at = now - timedelta(minutes=1)
        db.commit()

    assert [item["id"] for item in client.get("/api/v1/advertising/active").json()] == [
        advertisement_id
    ]

    with Session(engine) as db:
        db.get(Route, data["route_id"]).is_active = False
        db.commit()
    assert client.get("/api/v1/advertising/active").json() == []

    with Session(engine) as db:
        db.get(Route, data["route_id"]).is_active = True
        trip = db.get(Trip, data["trip_id"])
        bus = db.get(Bus, trip.bus_id)
        db.execute(delete(TemplateSeat).where(TemplateSeat.template_id == bus.template_id))
        db.commit()
    assert client.get("/api/v1/advertising/active").json() == []


def test_advertisement_rotation_is_stable_and_balances_cooperatives():
    first = RouteAdvertisement(id=1, cooperative_id=10)
    second = RouteAdvertisement(id=2, cooperative_id=10)
    third = RouteAdvertisement(id=3, cooperative_id=20)
    fourth = RouteAdvertisement(id=4, cooperative_id=10)
    advertisements = [fourth, third, second, first]
    first_interval = datetime.fromtimestamp(0, timezone.utc)

    rotated = service._rotate_advertisements(advertisements, first_interval)
    same_interval = service._rotate_advertisements(
        advertisements,
        first_interval + timedelta(seconds=10),
    )
    next_interval = service._rotate_advertisements(
        advertisements,
        first_interval + timedelta(seconds=30),
    )

    assert [item.id for item in rotated] == [1, 3, 2, 4]
    assert [item.id for item in same_interval] == [1, 3, 2, 4]
    assert [item.id for item in next_interval] == [3, 2, 4, 1]


def test_expiration_worker_runs_in_the_background(monkeypatch):
    expiration_ran = threading.Event()
    monkeypatch.setattr(main, "_ADVERTISEMENT_EXPIRATION_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(
        main,
        "_expire_due_advertisements",
        lambda _: expiration_ran.set(),
    )

    async def run_worker():
        task = asyncio.create_task(main._advertisement_expiration_loop(lambda: None))
        try:
            assert await asyncio.to_thread(expiration_ran.wait, 1)
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    asyncio.run(run_worker())


def test_advertisements_expire_individually_and_remain_in_history(scenario):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    second_route_id = create_second_eligible_route(engine, data["route_id"])
    create_cooperative_admin(engine, cooperative_id, "vigencia-individual@example.com")
    login(client, "vigencia-individual@example.com")
    short_ad = create_advertisement(client, data["route_id"], duration_days=3)
    long_ad = create_advertisement(client, second_route_id, duration_days=7)
    assert short_ad.status_code == 201, short_ad.text
    assert long_ad.status_code == 201, long_ad.text

    approved_at = datetime.now(timezone.utc)
    with Session(engine) as db:
        service.approve_advertisement_payment(
            db, cooperative_id, short_ad.json()["id"], approved_at=approved_at
        )
        service.approve_advertisement_payment(
            db, cooperative_id, long_ad.json()["id"], approved_at=approved_at
        )
        assert service.expire_advertisements(
            db, now=approved_at + timedelta(days=4)
        ) == 1

    history = client.get(ADVERTISING_URL).json()
    statuses = {item["id"]: item["status"] for item in history}
    assert statuses[short_ad.json()["id"]] == "expired"
    assert statuses[long_ad.json()["id"]] == "active"


def test_simultaneous_payments_cannot_exceed_assignment(scenario, tmp_path):
    client, engine, data = scenario
    cooperative_id = cooperative_id_for_route(engine, data["route_id"])
    second_route_id = create_second_eligible_route(engine, data["route_id"])
    create_cooperative_admin(
        engine,
        cooperative_id,
        "pago-concurrente@example.com",
        assigned_slots=1,
    )
    login(client, "pago-concurrente@example.com")
    first = create_advertisement(client, data["route_id"])
    second = create_advertisement(client, second_route_id)
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text

    database_path = tmp_path / "advertising-concurrency.sqlite"
    source_connection = engine.raw_connection()
    destination_connection = sqlite3.connect(str(database_path), timeout=30)
    try:
        source_connection.driver_connection.backup(destination_connection)
    finally:
        destination_connection.close()
        source_connection.close()

    concurrent_engine = create_engine(
        f"sqlite+pysqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(concurrent_engine, "connect")
    def enable_foreign_keys(connection, _):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    barrier = threading.Barrier(2)

    def approve(advertisement_id: int) -> str:
        barrier.wait()
        with Session(concurrent_engine) as db:
            try:
                service.process_simulated_payment(
                    db,
                    cooperative_id,
                    advertisement_id,
                    "5555555555554444",
                    "2099-12",
                    "123",
                )
            except service.AdvertisementLimitReachedError:
                return "sin_espacios"
            return "aprobado"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(
                executor.map(
                    approve,
                    (first.json()["id"], second.json()["id"]),
                )
            )

        assert sorted(results) == ["aprobado", "sin_espacios"]
        with Session(concurrent_engine) as db:
            advertisements = db.scalars(
                select(RouteAdvertisement).where(
                    RouteAdvertisement.cooperative_id == cooperative_id
                )
            ).all()
            assert sum(
                item.status == AdvertisementStatus.ACTIVE for item in advertisements
            ) == 1
            assert service.slot_limit(db, cooperative_id) == {
                "assigned_slots": 1,
                "occupied_slots": 1,
                "available_slots": 0,
            }
    finally:
        concurrent_engine.dispose()


def test_legacy_global_limit_is_migrated_to_independent_assignments(scenario):
    _, engine, _ = scenario
    with Session(engine) as db:
        db.execute(
            text(
                "CREATE TABLE advertising_configuration "
                "(id INTEGER PRIMARY KEY, max_slots_per_cooperative INTEGER NOT NULL)"
            )
        )
        db.execute(
            text(
                "INSERT INTO advertising_configuration "
                "(id, max_slots_per_cooperative) VALUES (1, 4)"
            )
        )
        db.execute(delete(CooperativeAdvertisingAssignment))
        db.commit()

    ensure_cooperative_advertising_assignments(engine)

    with Session(engine) as db:
        assignments = db.scalars(
            select(CooperativeAdvertisingAssignment)
        ).all()
        assert len(assignments) == 2
        assert {item.assigned_slots for item in assignments} == {4}
        assignments[0].assigned_slots = 2
        db.commit()

    ensure_cooperative_advertising_assignments(engine)

    with Session(engine) as db:
        assert sorted(
            db.scalars(select(CooperativeAdvertisingAssignment.assigned_slots)).all()
        ) == [2, 4]
