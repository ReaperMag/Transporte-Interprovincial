"""
Issue #92: las cuentas creadas antes de la corrección conservan su vínculo
con la cédula y su acceso.
"""

from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session

from app.core import database
from app.core.security import hash_password
from app.modules.accounts.models import Account, AccountType
from app.modules.accounts.repository import get_account_by_email
from app.modules.auth.service import authenticate_account
from app.modules.passengers.models import Passenger, PendingPassengerSignup
from app.modules.passengers.repository import get_passenger_by_account_id
from app.shared.base_model import Base
from test_passenger_linking import CEDULA, passengers_with_id, signup, verify
from test_reservations import ORIGIN, PASSWORD, login


LEGACY_EMAIL = "pasajero.antiguo@example.com"


def add_legacy_passenger(engine, *, verified: bool) -> int:
    """Cuenta con su pasajero ya vinculado, como quedaban antes de la corrección."""
    with Session(engine) as db:
        account = Account(
            email=LEGACY_EMAIL,
            password_hash=hash_password(PASSWORD),
            account_type=AccountType.PASSENGER,
            is_email_verified=verified,
        )
        db.add(account)
        db.flush()
        db.add(
            Passenger(
                id_number=CEDULA,
                first_name="Juan",
                last_name="Paz",
                email=LEGACY_EMAIL,
                account_id=account.id,
            )
        )
        db.commit()
        return account.id


def test_startup_keeps_existing_links(monkeypatch):
    """Una base sin la tabla nueva la recibe al iniciar sin tocar los vínculos."""
    engine = create_engine("sqlite://")
    try:
        database.import_models()
        Base.metadata.create_all(bind=engine)
        Base.metadata.tables["pending_passenger_signups"].drop(bind=engine)
        account_id = add_legacy_passenger(engine, verified=True)
        monkeypatch.setattr(database, "engine", engine)

        database.init_db()
        # Volver a iniciar no debe fallar ni cambiar nada.
        database.init_db()

        assert "pending_passenger_signups" in inspect(engine).get_table_names()
        with Session(engine) as db:
            account, token = authenticate_account(db, LEGACY_EMAIL, PASSWORD)
            assert token
            passenger = get_passenger_by_account_id(db, account_id)
            assert passenger.id_number == CEDULA
    finally:
        engine.dispose()


def test_existing_verified_account_keeps_its_profile(test_environment):
    client, engine = test_environment
    add_legacy_passenger(engine, verified=True)

    login(client, LEGACY_EMAIL)
    profile = client.get("/api/v1/passengers/me")

    assert profile.status_code == 200, profile.text
    assert CEDULA in profile.text
    # La cédula sigue rechazándose para otra persona, como antes.
    other = signup(client, email="otra.persona@example.com")
    assert other.status_code == 409
    assert other.json()["detail"] == "La identificación ya tiene un registro previo."


def test_existing_unverified_account_keeps_its_link_when_verifying(
    test_environment, fake_smtp
):
    client, engine = test_environment
    account_id = add_legacy_passenger(engine, verified=False)
    client.post(
        "/api/v1/auth/verify-email/resend",
        json={"email": LEGACY_EMAIL},
        headers=ORIGIN,
    )

    assert verify(client, fake_smtp, LEGACY_EMAIL).status_code == 200

    [stored] = passengers_with_id(engine)
    assert stored.account_id == account_id
    with Session(engine) as db:
        assert get_account_by_email(db, LEGACY_EMAIL).is_email_verified is True
        assert db.scalar(
            select(func.count()).select_from(PendingPassengerSignup)
        ) == 0
    login(client, LEGACY_EMAIL)
