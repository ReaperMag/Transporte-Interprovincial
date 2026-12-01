"""
Issue #92: una cédula solo queda asignada a una cuenta cuando esa cuenta
verifica su correo o restablece su contraseña. Un registro sin verificar no
debe impedir que el dueño real de la cédula se registre.
"""

import pytest
from sqlalchemy.orm import Session

from app.modules.accounts.repository import get_account_by_email
from test_passenger_linking import passengers_with_id, signup, verify


UNVERIFIED_EMAIL = "sin.verificar@example.com"
OWNER_EMAIL = "duena.real@example.com"


@pytest.mark.xfail(
    strict=True,
    reason="#92: el registro sin verificar todavía ocupa la cédula.",
)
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
