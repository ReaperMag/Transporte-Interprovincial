from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.csrf import validate_request_origin
from app.core.database import get_db
from app.core.permissions import require_admin_access, require_cooperative_access
from app.modules.accounts.models import Account
from app.modules.advertising import service
from app.modules.advertising.schemas import (
    ActiveAdvertisementRead,
    AdvertisementCreate,
    AdvertisementRead,
    AdvertisingDailyRate,
    AdvertisingSlotLimit,
    EligibleAdvertisingRoute,
    ExpiredAdvertisementsRead,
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
) -> list[dict]:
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
