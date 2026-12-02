from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.csrf import validate_request_origin
from app.core.database import get_db
from app.core.dependencies import get_current_account
from app.core.permissions import require_admin_access, require_cooperative_access
from app.modules.accounts.models import Account
from app.modules.advertising import service
from app.modules.advertising.models import AdvertisementStatus
from app.modules.advertising.schemas import (
    AdvertisingAssignmentUpdate,
    AdvertisingAdminOverview,
    ActiveAdvertisementRead,
    AdvertisementCreate,
    AdvertisementRead,
    AdvertisingDailyRate,
    AdvertisingSlotLimit,
    EligibleAdvertisingRoute,
    ExpiredAdvertisementsRead,
    SimulatedCardPayment,
)


router = APIRouter(tags=["Publicidad de rutas"])


def _cooperative_id(account: Account) -> int:
    if account.cooperative_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta no tiene una cooperativa asociada.",
        )
    return account.cooperative_id


@router.get("/advertising/daily-rate", response_model=AdvertisingDailyRate)
def read_daily_rate() -> dict:
    return {"daily_rate": service.daily_rate()}


@router.get(
    "/cooperatives/me/advertising/slots",
    response_model=AdvertisingSlotLimit,
)
def read_slot_limit(
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
) -> dict:
    return service.slot_limit(db, _cooperative_id(account))


@router.get(
    "/cooperatives/me/advertising/eligible-routes",
    response_model=list[EligibleAdvertisingRoute],
)
def read_eligible_routes(
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
) -> list[dict]:
    return service.eligible_routes(db, _cooperative_id(account))


@router.post(
    "/cooperatives/me/advertising",
    response_model=AdvertisementRead,
    status_code=status.HTTP_201_CREATED,
)
def add_advertisement(
    payload: AdvertisementCreate,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> dict:
    try:
        return service.create_advertisement(
            db,
            _cooperative_id(account),
            payload.route_id,
            payload.duration_days,
            payload.payment_method,
        )
    except service.InvalidAdvertisementDurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La duración debe ser un número entero positivo.",
        ) from exc
    except service.AdvertisementLimitReachedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La cooperativa alcanzó el límite de espacios publicitarios.",
        ) from exc
    except service.AdvertisementRouteNotEligibleError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La ruta no es elegible o ya tiene una contratación pendiente o activa.",
        ) from exc


@router.post(
    "/cooperatives/me/advertising/{advertisement_id}/simulate-payment",
    response_model=AdvertisementRead,
)
def pay_advertisement(
    advertisement_id: int,
    payload: SimulatedCardPayment,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> dict:
    try:
        return service.process_simulated_payment(
            db,
            _cooperative_id(account),
            advertisement_id,
            payload.card_number.get_secret_value(),
            payload.expiry_date.get_secret_value(),
            payload.security_code.get_secret_value(),
        )
    except service.AdvertisementNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicidad no existe en tu cooperativa.",
        ) from exc
    except service.AdvertisementPaymentConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La publicidad ya no admite pagos.",
        ) from exc
    except service.AdvertisementLimitReachedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No hay espacios publicitarios disponibles para activar esta contratación.",
        ) from exc
    except service.InvalidSimulatedPaymentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Los datos de la tarjeta de prueba no son válidos. Solo se aceptan "
                "Visa y Mastercard. Revísalos e inténtalo nuevamente."
            ),
        ) from exc


@router.get(
    "/cooperatives/me/advertising",
    response_model=list[AdvertisementRead],
)
def read_advertisements(
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
) -> list[dict]:
    return service.list_advertisements(db, _cooperative_id(account))


@router.get(
    "/cooperatives/me/advertising/{advertisement_id}",
    response_model=AdvertisementRead,
)
def read_advertisement(
    advertisement_id: int,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(require_cooperative_access)],
) -> dict:
    try:
        return service.get_advertisement(
            db,
            _cooperative_id(account),
            advertisement_id,
        )
    except service.AdvertisementNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicidad no existe en tu cooperativa.",
        ) from exc


@router.get(
    "/advertising/active",
    response_model=list[ActiveAdvertisementRead],
)
def read_active_advertisements(
    db: Annotated[Session, Depends(get_db)],
    response: Response,
) -> list[dict]:
    response.headers["X-Advertising-Rotation-Seconds"] = str(
        service.ADVERTISING_ROTATION_INTERVAL_SECONDS
    )
    return service.active_advertisements(db)


@router.post(
    "/admin/advertising/expire",
    response_model=ExpiredAdvertisementsRead,
)
def expire_active_advertisements(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_admin_access)],
    __: Annotated[None, Depends(validate_request_origin)],
) -> dict[str, int]:
    return {"expired_count": service.expire_advertisements(db)}


@router.get(
    "/admin/advertising",
    response_model=AdvertisingAdminOverview,
)
def read_admin_advertising(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_admin_access)],
    cooperative_id: int | None = Query(default=None, gt=0),
    route_id: int | None = Query(default=None, gt=0),
    advertisement_status: AdvertisementStatus | None = Query(
        default=None, alias="status"
    ),
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    if date_from is not None and date_to is not None and date_to < date_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La fecha final debe ser igual o posterior a la fecha inicial.",
        )
    return service.admin_overview(
        db,
        cooperative_id=cooperative_id,
        route_id=route_id,
        status=advertisement_status,
        date_from=date_from,
        date_to=date_to,
    )


@router.put(
    "/admin/advertising/assignments/{cooperative_id}",
    response_model=AdvertisingAdminOverview,
)
def update_cooperative_advertising_assignment(
    cooperative_id: int,
    payload: AdvertisingAssignmentUpdate,
    db: Annotated[Session, Depends(get_db)],
    account: Annotated[Account, Depends(get_current_account)],
    _: Annotated[None, Depends(require_admin_access)],
    __: Annotated[None, Depends(validate_request_origin)],
) -> dict:
    try:
        service.update_cooperative_assignment(
            db,
            cooperative_id,
            payload.assigned_slots,
            account.id,
        )
    except service.CooperativeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La cooperativa no existe.",
        ) from exc
    return service.admin_overview(db)
