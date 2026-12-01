"""
Vinculación de una cuenta nueva con su cédula.

Al registrarse, la cédula no se asigna a la cuenta: se asigna solo cuando la
cuenta verifica su correo o restablece su contraseña. Así, un registro que
nunca se verifica no impide que el dueño real de la cédula se registre.

Cuando el oficinista vende un boleto, la cédula queda registrada en
passengers sin cuenta. Si esa persona se registra después, puede reclamar
ese registro para ver sus viajes anteriores, con la misma regla.
"""

import unicodedata

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.accounts.models import Account
from app.modules.notifications.models import NotificationEvent
from app.modules.notifications.service import notify
from app.modules.passengers.models import Passenger
from app.modules.passengers.repository import (
    create_passenger,
    get_passenger_by_id_number,
    get_pending_signup,
)
from app.modules.tickets.models import Ticket, TicketStatus


GENERIC_MISMATCH_MESSAGE = (
    "Los datos no coinciden con el registro existente de esta identificación. "
    "Acércate a una oficina de la cooperativa."
)


class PassengerLinkError(Exception):
    """El registro del pasajero no se puede vincular con la cuenta."""

    def __init__(self, message: str = GENERIC_MISMATCH_MESSAGE):
        super().__init__(message)


def normalize_name(value: str | None) -> str:
    """Compara nombres sin distinguir mayúsculas, tildes ni espacios extra."""
    decomposed = unicodedata.normalize("NFKD", value or "")
    without_accents = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(without_accents.casefold().split())


def can_claim_passenger(
    passenger: Passenger,
    *,
    first_name: str,
    last_name: str,
    email: str,
) -> bool:
    """
    Indica si quien se registra puede reclamar el registro de una venta de
    oficina.

    Los nombres y apellidos deben coincidir. Si la venta guardó un correo,
    también debe coincidir con el del registro: así no basta con conocer el
    nombre y la cédula de otra persona para ver sus viajes.
    """
    if passenger.account_id is not None:
        return False

    if normalize_name(passenger.first_name) != normalize_name(first_name):
        return False
    if normalize_name(passenger.last_name) != normalize_name(last_name):
        return False

    if passenger.email and passenger.email.strip().lower() != email.strip().lower():
        return False

    return True


def link_account_passenger(db: Session, account: Account) -> Passenger | None:
    """
    Concreta el pasajero de una cuenta cuando demuestra que controla su
    correo (al verificarlo o al restablecer la contraseña).

    Es el único punto donde se asigna una cédula a una cuenta después del
    registro. No confirma la transacción.
    """
    if account.pending_passenger_id is not None:
        return link_pending_passenger(db, account)
    return link_pending_signup(db, account)


def link_pending_signup(db: Session, account: Account) -> Passenger | None:
    """
    Asigna la cédula que la cuenta declaró al registrarse y crea su perfil de
    pasajero. No confirma la transacción.

    La cédula pudo registrarse mientras la cuenta estaba pendiente:
    - si otra cuenta la verificó primero, se rechaza con el mensaje genérico,
      sin revelar los datos de esa cuenta;
    - si se usó en una venta de oficina, se reclama ese registro con las
      mismas reglas que al registrarse (nombres y correo deben coincidir).
    """
    pending = get_pending_signup(db, account.id)
    if pending is None:
        return None

    existing = get_passenger_by_id_number(db, pending.id_number)
    if existing is not None:
        if not can_claim_passenger(
            existing,
            first_name=pending.first_name,
            last_name=pending.last_name,
            email=account.email,
        ):
            raise PassengerLinkError()
        db.delete(pending)
        return _attach_passenger(db, account, existing)

    try:
        passenger = create_passenger(
            db,
            id_number=pending.id_number,
            first_name=pending.first_name,
            last_name=pending.last_name,
            email=account.email,
            account_id=account.id,
        )
    except IntegrityError as error:
        # Otra cuenta con la misma cédula verificó al mismo tiempo y se
        # registró primero: la base rechaza el duplicado por la cédula única.
        raise PassengerLinkError() from error
    db.delete(pending)
    db.flush()
    return passenger


def link_pending_passenger(db: Session, account: Account) -> Passenger | None:
    """
    Concreta la vinculación pendiente cuando la cuenta verifica su correo.

    Conserva la cédula, los nombres y la categoría registrados en la venta y
    solo completa el correo si estaba vacío. Si otra cuenta ya se vinculó
    primero o la venta registró después un correo distinto, no se vincula.
    No confirma la transacción.
    """
    if account.pending_passenger_id is None:
        return None

    passenger = db.get(Passenger, account.pending_passenger_id)
    if (
        passenger is None
        or passenger.account_id is not None
        or (
            passenger.email
            and passenger.email.strip().lower() != account.email.strip().lower()
        )
    ):
        raise PassengerLinkError()

    account.pending_passenger_id = None
    return _attach_passenger(db, account, passenger)


def _attach_passenger(db: Session, account: Account, passenger: Passenger) -> Passenger:
    """
    Vincula un pasajero existente (sin cuenta) y avisa los viajes que tenía.
    Conserva sus datos y solo completa el correo si estaba vacío.

    La asignación es condicional (solo si el pasajero sigue sin cuenta) para
    que dos verificaciones simultáneas no se quiten el vínculo entre sí: si
    otra cuenta se vinculó después de nuestra lectura, se rechaza.
    """
    claimed = db.execute(
        update(Passenger)
        .where(Passenger.id == passenger.id, Passenger.account_id.is_(None))
        .values(account_id=account.id)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        raise PassengerLinkError()

    passenger.account_id = account.id
    if not passenger.email:
        passenger.email = account.email
    db.flush()

    notify_linked_trips(db, account, passenger)
    return passenger


def count_passenger_trips(db: Session, passenger: Passenger) -> int:
    """Viajes distintos con boletos emitidos o usados a nombre del pasajero."""
    return int(
        db.scalar(
            select(func.count(func.distinct(Ticket.trip_id))).where(
                Ticket.passenger_id == passenger.id,
                Ticket.status != TicketStatus.CANCELLED,
            )
        )
        or 0
    )


def notify_linked_trips(db: Session, account: Account, passenger: Passenger) -> None:
    """
    Avisa cuántos viajes se encontraron con la cédula. Pasa por notify(),
    así que también se envía por correo cuando se confirma la transacción.
    Si no hay boletos emitidos (por ejemplo, una reserva sin pagar), no avisa.
    """
    trips = count_passenger_trips(db, passenger)
    if trips == 0:
        return

    message = (
        "Encontramos 1 viaje registrado con tu identificación."
        if trips == 1
        else f"Encontramos {trips} viajes registrados con tu identificación."
    )
    notify(
        db,
        account_id=account.id,
        event=NotificationEvent.PASSENGER_LINKED,
        title="Viajes vinculados a tu cuenta",
        message=f"{message} Puedes verlos en Mis boletos y Mis reservas.",
    )
