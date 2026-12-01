"""
Issue #92: una cédula solo queda asignada a una cuenta cuando esa cuenta
verifica su correo o restablece su contraseña. Un registro sin verificar no
debe impedir que el dueño real de la cédula se registre.
"""

from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.modules.accounts.repository import get_account_by_email
from app.modules.passengers.linking import (
    GENERIC_MISMATCH_MESSAGE,
    PassengerLinkError,
    link_account_passenger,
)
from app.modules.passengers.models import Passenger
from test_passenger_linking import (
    CEDULA,
    CLIENT_EMAIL,
    passengers_with_id,
    sell_in_office,
    signup,
    verify,
)
from test_payments import payments  # noqa: F401
from test_reservations import (  # noqa: F401
    ORIGIN,
    PASSWORD,
    login,
    passenger,
    scenario,
)


UNVERIFIED_EMAIL = "sin.verificar@example.com"
OWNER_EMAIL = "duena.real@example.com"


def test_unverified_signup_does_not_block_the_identification(
    test_environment, fake_smtp
):
    client, engine = test_environment
    assert signup(client, email=UNVERIFIED_EMAIL).status_code == 201

    # La primera cuenta nunca verifica su correo; la dueña real se registra.
    owner = signup(client, email=OWNER_EMAIL)
    assert owner.status_code == 201, owner.text
    assert verify(client, fake_smtp, OWNER_EMAIL).status_code == 200

    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, OWNER_EMAIL).id


def test_first_account_to_verify_gets_the_identification(test_environment, fake_smtp):
    client, engine = test_environment
    assert signup(client, email=UNVERIFIED_EMAIL).status_code == 201
    assert signup(client, first_name="Juana", email=OWNER_EMAIL).status_code == 201

    # Verifica primero la segunda cuenta: ella se queda con la cédula.
    assert verify(client, fake_smtp, OWNER_EMAIL).status_code == 200
    late = verify(client, fake_smtp, UNVERIFIED_EMAIL)

    assert late.status_code == 409
    assert late.json()["detail"] == GENERIC_MISMATCH_MESSAGE
    assert OWNER_EMAIL not in late.text
    assert "Juana" not in late.text

    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, OWNER_EMAIL).id
        assert stored.first_name == "Juana"
        late_account = get_account_by_email(db, UNVERIFIED_EMAIL)
        assert late_account.is_email_verified is False
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": UNVERIFIED_EMAIL, "password": PASSWORD},
        headers=ORIGIN,
    )
    assert blocked.status_code == 403


def test_office_sale_while_pending_is_claimed_on_verification(payments, fake_smtp):
    client, engine, data = payments
    assert signup(client).status_code == 201
    sell_in_office(client, data, [(3, passenger(CEDULA, "Juan", "Paz"))])

    assert verify(client, fake_smtp).status_code == 200

    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, CLIENT_EMAIL).id
    login(client, CLIENT_EMAIL)
    assert len(client.get("/api/v1/tickets/me").json()) == 1


def test_office_sale_with_other_names_while_pending_is_not_claimed(payments, fake_smtp):
    client, engine, data = payments
    assert signup(client, first_name="Pedro").status_code == 201
    sell_in_office(client, data, [(3, passenger(CEDULA, "Juan", "Paz"))])

    late = verify(client, fake_smtp)

    assert late.status_code == 409
    assert late.json()["detail"] == GENERIC_MISMATCH_MESSAGE
    [stored] = passengers_with_id(engine)
    assert stored.account_id is None
    assert stored.first_name == "Juan"


def test_simultaneous_verification_of_a_new_identification(test_environment, fake_smtp):
    client, engine = test_environment
    assert signup(client, email=UNVERIFIED_EMAIL).status_code == 201
    assert signup(client, email=OWNER_EMAIL).status_code == 201
    assert verify(client, fake_smtp, OWNER_EMAIL).status_code == 200

    # La otra verificación leyó la cédula antes de que la primera se
    # confirmara: cree que está libre e intenta crear el pasajero.
    with patch(
        "app.modules.passengers.linking.get_passenger_by_id_number",
        return_value=None,
    ):
        late = verify(client, fake_smtp, UNVERIFIED_EMAIL)

    assert late.status_code == 409
    assert late.json()["detail"] == GENERIC_MISMATCH_MESSAGE
    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, OWNER_EMAIL).id
        assert get_account_by_email(db, UNVERIFIED_EMAIL).is_email_verified is False


def test_simultaneous_verification_of_an_office_identification(payments, fake_smtp):
    client, engine, data = payments
    sell_in_office(client, data, [(3, passenger(CEDULA, "Juan", "Paz"))])
    second_email = "juan.otro@example.com"
    assert signup(client).status_code == 201
    assert signup(client, email=second_email).status_code == 201

    with Session(engine) as db:
        second = get_account_by_email(db, second_email)
        # La segunda verificación lee el pasajero todavía sin cuenta...
        stale = db.get(Passenger, second.pending_passenger_id)
        assert stale.account_id is None

        # ...mientras la primera cuenta verifica y se vincula.
        assert verify(client, fake_smtp).status_code == 200

        with pytest.raises(PassengerLinkError):
            link_account_passenger(db, second)
        db.rollback()

    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, CLIENT_EMAIL).id


NEW_PASSWORD = "NuevaClave456!"


def reset_password(client, fake_smtp, email):
    client.post("/api/v1/auth/password/forgot", json={"email": email}, headers=ORIGIN)
    return client.post(
        "/api/v1/auth/password/reset",
        json={
            "email": email,
            "code": fake_smtp.last_code(email),
            "password": NEW_PASSWORD,
            "confirmPassword": NEW_PASSWORD,
        },
        headers=ORIGIN,
    )


def test_password_reset_assigns_the_pending_identification(test_environment, fake_smtp):
    client, engine = test_environment
    assert signup(client, email=OWNER_EMAIL).status_code == 201

    assert reset_password(client, fake_smtp, OWNER_EMAIL).status_code == 200

    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        account = get_account_by_email(db, OWNER_EMAIL)
        assert account.is_email_verified is True
        assert stored.account_id == account.id


def test_password_reset_does_not_take_an_identification_with_owner(
    test_environment, fake_smtp
):
    client, engine = test_environment
    assert signup(client, email=OWNER_EMAIL).status_code == 201
    assert signup(client, email=UNVERIFIED_EMAIL).status_code == 201
    assert verify(client, fake_smtp, OWNER_EMAIL).status_code == 200

    late = reset_password(client, fake_smtp, UNVERIFIED_EMAIL)

    assert late.status_code == 409
    assert late.json()["detail"] == GENERIC_MISMATCH_MESSAGE
    with Session(engine) as db:
        account = get_account_by_email(db, UNVERIFIED_EMAIL)
        # Se revierte todo: ni queda verificada ni cambia la contraseña.
        assert account.is_email_verified is False
        assert not verify_password(NEW_PASSWORD, account.password_hash)
    [stored] = passengers_with_id(engine)
    with Session(engine) as db:
        assert stored.account_id == get_account_by_email(db, OWNER_EMAIL).id


def test_password_reset_keeps_the_link_of_a_verified_account(test_environment, fake_smtp):
    client, engine = test_environment
    assert signup(client, email=OWNER_EMAIL).status_code == 201
    assert verify(client, fake_smtp, OWNER_EMAIL).status_code == 200
    [before] = passengers_with_id(engine)

    assert reset_password(client, fake_smtp, OWNER_EMAIL).status_code == 200

    [after] = passengers_with_id(engine)
    assert after.id == before.id
    assert after.account_id == before.account_id
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Passenger)) == 1
    logged = client.post(
        "/api/v1/auth/login",
        json={"email": OWNER_EMAIL, "password": NEW_PASSWORD},
        headers=ORIGIN,
    )
    assert logged.status_code == 200
