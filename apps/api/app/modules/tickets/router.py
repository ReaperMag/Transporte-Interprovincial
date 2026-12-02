
from typing import Annotated

from html import escape

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import validate_request_origin
from app.core.database import get_db
from app.core.dependencies import get_current_account
from app.modules.accounts.models import Account, AccountType
from app.modules.passengers.models import Passenger
from app.modules.reservations.models import Reservation
from app.core.permissions import get_office_staff, require_office_staff
from app.modules.reservations.router import require_passenger
from app.modules.staff.models import Staff
from app.modules.tickets import service
from app.modules.tickets.generator import render_qr_png
from app.modules.tickets.image import render_ticket_png
from app.modules.tickets.models import Ticket
from app.modules.tickets.schemas import (
    TicketChange,
    TicketChangeResult,
    TicketRead,
    TicketValidity,
)
from app.modules.trips.models import Trip

# Integraciones de Google Wallet y Apple Wallet
from app.modules.tickets.wallet import service as wallet_service
from app.modules.tickets.wallet.common import WalletTicketUnavailableError
from app.modules.tickets.wallet.service import WalletConfigurationError


router = APIRouter(
    prefix="/tickets",
    tags=["Boletos"],
)


# ============================================================
# MANEJO DE ERRORES
# ============================================================

def raise_ticket_error(exc: service.TicketError) -> None:
    """Traduce los errores de negocio a respuestas HTTP."""

    status_by_error = {
        service.TicketNotFoundError: status.HTTP_404_NOT_FOUND,
        service.TicketConflictError: status.HTTP_409_CONFLICT,
        service.TicketValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    }

    raise HTTPException(
        status_code=status_by_error.get(
            type(exc),
            status.HTTP_400_BAD_REQUEST,
        ),
        detail=str(exc),
    ) from exc


# ============================================================
# AUTORIZACIÓN Y ACCESO A BOLETOS
# ============================================================

def is_office_staff_of_trip(
    db: Session,
    account: Account,
    trip_id: int,
) -> bool:
    staff = get_office_staff(db, account)

    return (
        staff is not None
        and staff.cooperative_id == db.get(Trip, trip_id).cooperative_id
    )


def can_access_ticket(
    db: Session,
    account: Account,
    ticket: Ticket,
) -> bool:
    """
    Ve el boleto quien lo compró, el pasajero a cuyo nombre está
    y el personal de oficina de la cooperativa del viaje.
    """

    if account.account_type == AccountType.PASSENGER:
        reservation = service.get_ticket_reservation(db, ticket)

        if (
            reservation is not None
            and reservation.buyer_account_id == account.id
        ):
            return True

        passenger = db.get(Passenger, ticket.passenger_id)

        return passenger.account_id == account.id

    return is_office_staff_of_trip(
        db,
        account,
        ticket.trip_id,
    )


def get_accessible_ticket(
    db: Session,
    account: Account,
    ticket_id: int,
) -> Ticket:
    try:
        ticket = service.get_ticket(db, ticket_id)

    except service.TicketError as exc:
        raise_ticket_error(exc)

    if not can_access_ticket(db, account, ticket):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Boleto no encontrado.",
        )

    return ticket


# ============================================================
# LISTAR BOLETOS DEL PASAJERO
# ============================================================

@router.get(
    "/me",
    response_model=list[TicketRead],
)
def list_my_tickets(
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_passenger)],
):
    """
    Historial de boletos del pasajero,
    del viaje más reciente al más antiguo.
    """

    return [
        service.build_ticket_read(db, ticket)
        for ticket in service.list_account_tickets(
            db,
            account.id,
        )
    ]


# ============================================================
# LISTAR BOLETOS DE UNA RESERVA
# ============================================================

@router.get(
    "/reservations/{reservation_id}",
    response_model=list[TicketRead],
)
def list_reservation_tickets(
    reservation_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(get_current_account)],
):
    """
    Boletos de una reserva, para quien la compró
    o el personal de oficina.
    """

    reservation = db.get(
        Reservation,
        reservation_id,
    )

    allowed = reservation is not None and (
        reservation.buyer_account_id == account.id
        if account.account_type == AccountType.PASSENGER
        else is_office_staff_of_trip(
            db,
            account,
            reservation.trip_id,
        )
    )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reserva no encontrada.",
        )

    return [
        service.build_ticket_read(db, ticket)
        for ticket in service.list_reservation_tickets(
            db,
            reservation,
        )
    ]


# ============================================================
# CONSULTAR DETALLE DE UN BOLETO
# ============================================================

@router.get(
    "/{ticket_id}",
    response_model=TicketRead,
)
def get_ticket(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(get_current_account)],
):
    """Detalle de un boleto con su vigencia."""

    ticket = get_accessible_ticket(
        db,
        account,
        ticket_id,
    )

    return service.build_ticket_read(
        db,
        ticket,
    )


# ============================================================
# OBTENER CÓDIGO QR DEL BOLETO
# ============================================================

@router.get(
    "/{ticket_id}/qr",
    response_class=Response,
    responses={
        200: {
            "content": {
                "image/png": {}
            }
        }
    },
)
def get_ticket_qr(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(get_current_account)],
):
    """Imagen PNG del QR del boleto."""

    ticket = get_accessible_ticket(
        db,
        account,
        ticket_id,
    )

    return Response(
        content=render_qr_png(ticket.code),
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
        },
    )


# ============================================================
# DESCARGAR EL BOLETO COMO IMAGEN
# ============================================================

@router.get(
    "/{ticket_id}/image",
    response_class=Response,
    responses={
        200: {
            "content": {
                "image/png": {}
            }
        }
    },
)
def download_ticket_image(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(get_current_account)],
):
    """Imagen PNG del boleto completo para guardarla en el celular."""

    ticket = get_accessible_ticket(
        db,
        account,
        ticket_id,
    )
    ticket_read = service.build_ticket_read(db, ticket)

    if ticket_read.validity != TicketValidity.VALID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Solo puedes descargar boletos vigentes.",
        )

    return Response(
        content=render_ticket_png(ticket_read),
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="boleto-{ticket.id}.png"',
        },
    )


# ============================================================
# CAMBIAR CATEGORÍA O ASIENTO DE UN BOLETO
# ============================================================

@router.post(
    "/{ticket_id}/change",
    response_model=TicketChangeResult,
)
def change_ticket(
    ticket_id: int,
    payload: TicketChange,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[Staff, Depends(require_office_staff)],
    _: None = Depends(validate_request_origin),
):
    """
    El oficinista cambia la categoría o el asiento de un boleto.
    Se cancela el anterior, se emite uno nuevo
    y se cobra la diferencia.
    """

    try:
        previous, new, charged = service.change_ticket(
            db,
            ticket_id,
            staff,
            payload.category,
            payload.seatId,
        )

    except service.TicketError as exc:
        raise_ticket_error(exc)

    return TicketChangeResult(
        previousTicket=service.build_ticket_read(
            db,
            previous,
        ),
        newTicket=service.build_ticket_read(
            db,
            new,
        ),
        amountCharged=charged,
    )


# ============================================================
# GOOGLE WALLET - GENERAR ENLACE DEL BOLETO
# ============================================================

@router.get(
    "/{ticket_id}/wallet/google",
)
def get_ticket_google_wallet(
    ticket_id: int,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_passenger)],
):
    """
    Genera el enlace de Google Wallet
    para un boleto emitido y vigente.
    """

    ticket = get_accessible_ticket(
        db,
        account,
        ticket_id,
    )

    try:
        ticket_data = service.build_ticket_read(
            db,
            ticket,
        )

        wallet_url = wallet_service.build_google_wallet_link(
            ticket_data,
        )

    except WalletTicketUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except WalletConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google Wallet no está disponible "
                "por el momento."
            ),
        ) from exc

    response.headers["Cache-Control"] = "private, no-store"

    return {
        "url": wallet_url,
    }


# ============================================================
# GOOGLE WALLET - ENLACE DEL CORREO DEL BOLETO
# ============================================================

def wallet_message_page(message: str, status_code: int) -> HTMLResponse:
    """Página simple para quien abre el enlace del correo desde el celular."""

    return HTMLResponse(
        content=(
            '<!doctype html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>Google Wallet</title></head>"
            '<body style="font-family:Arial,sans-serif;max-width:480px;margin:48px auto;'
            'padding:0 20px;color:#14212b">'
            '<h1 style="font-size:20px;color:#0e5a6b">No se pudo abrir Google Wallet</h1>'
            f"<p>{escape(message)}</p></body></html>"
        ),
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    "/wallet/google/{code}",
    response_class=RedirectResponse,
)
def open_ticket_google_wallet(
    code: str,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Abre Google Wallet con el boleto desde el botón del correo.

    No pide sesión: el código del boleto es el mismo que va en el QR del correo,
    así que solo lo tiene quien recibió el boleto. Cada visita genera un enlace
    firmado nuevo, porque el de Google vence a los pocos minutos.
    """

    try:
        ticket = service.get_ticket_by_code(db, code)
    except service.TicketError:
        return wallet_message_page("El boleto no existe.", status.HTTP_404_NOT_FOUND)

    try:
        wallet_url = wallet_service.build_google_wallet_link(
            service.build_ticket_read(db, ticket),
        )
    except WalletTicketUnavailableError as exc:
        return wallet_message_page(str(exc), status.HTTP_409_CONFLICT)
    except WalletConfigurationError:
        return wallet_message_page(
            "Google Wallet no está disponible por el momento.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return RedirectResponse(
        wallet_url,
        status_code=status.HTTP_303_SEE_OTHER,
        headers={"Cache-Control": "no-store"},
    )


# ============================================================
# APPLE WALLET - DESCARGAR ARCHIVO PKPASS
# ============================================================

@router.get(
    "/{ticket_id}/wallet/apple",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/vnd.apple.pkpass": {}
            }
        }
    },
)
def get_ticket_apple_wallet(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_passenger)],
):
    """
    Genera y descarga el archivo .pkpass
    de Apple Wallet para un boleto vigente.
    """

    ticket = get_accessible_ticket(
        db,
        account,
        ticket_id,
    )

    try:
        ticket_data = service.build_ticket_read(
            db,
            ticket,
        )

        pass_bytes = wallet_service.build_apple_wallet_file(
            ticket_data,
        )

    except WalletTicketUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except WalletConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Apple Wallet no está disponible "
                "por el momento."
            ),
        ) from exc

    return Response(
        content=pass_bytes,
        media_type="application/vnd.apple.pkpass",
        headers={
            "Content-Disposition": (
                f'attachment; filename="boleto-{ticket.id}.pkpass"'
            ),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
