"""
Issue #92: una cédula solo queda asignada a una cuenta cuando esa cuenta
verifica su correo o restablece su contraseña. Un registro sin verificar no
debe impedir que el dueño real de la cédula se registre.
"""

from sqlalchemy.orm import Session

from app.modules.accounts.repository import get_account_by_email
from app.modules.passengers.linking import GENERIC_MISMATCH_MESSAGE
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
