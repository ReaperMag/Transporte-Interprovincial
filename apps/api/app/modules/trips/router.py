from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_account
from app.core.permissions import require_office_staff
from app.core.storage import resolve_upload
from app.modules.accounts.models import Account, AccountType
from app.modules.staff.models import Staff
from app.modules.trips import service
from app.modules.trips.schemas import (
    CityOption,
    TripRoutePath,
    TripSearchResult,
)
from app.modules.trips.models import Trip
from app.modules.buses.models import Bus, BusPhoto


router = APIRouter(
    prefix="/trips",
    tags=["Viajes"],
)


def require_passenger(
    account: Annotated[Account, Depends(get_current_account)],
) -> Account:
    """
    Permite consultar viajes desde una cuenta de pasajero.
    """
    if account.account_type != AccountType.PASSENGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta operación es exclusiva para pasajeros.",
        )

    return account


def ensure_valid_travel_date(travel_date: date | None) -> None:
    """Responde 422 si la fecha pedida ya pasó o supera el límite de anticipación."""
    if travel_date is None:
        return
    try:
        service.validate_travel_date(travel_date)
    except service.InvalidTravelDateError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error


@router.get("/public/cities", response_model=list[CityOption])
def list_public_cities(db: Annotated[Session, Depends(get_db)]):
    return service.get_cities(db)


@router.get("/public/search", response_model=list[TripSearchResult])
def search_public_trips(
    db: Annotated[Session, Depends(get_db)],
    origin_city_id: Annotated[int | None, Query(gt=0)] = None,
    destination_city_id: Annotated[int | None, Query(gt=0)] = None,
    route_id: Annotated[int | None, Query(gt=0)] = None,
    travel_date: date | None = None,
):
    """
    Lista los viajes publicados sin necesidad de iniciar sesión.

    Con travel_date devuelve solo los viajes de ese día; sin ella, los de hoy y
    los seis días siguientes. Las salidas de hoy que ya pasaron se incluyen
    marcadas con isPast para mostrarlas bloqueadas.
    """
    if origin_city_id is not None and origin_city_id == destination_city_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El origen y el destino deben ser diferentes.",
        )
    ensure_valid_travel_date(travel_date)
    if travel_date is not None:
        start_date, end_date = travel_date, travel_date
    else:
        start_date = datetime.now(service.ECUADOR_TIMEZONE).date()
        end_date = start_date + timedelta(days=6)
    return service.search_trips(
        db=db,
        origin_city_id=origin_city_id,
        destination_city_id=destination_city_id,
        travel_date=start_date,
        end_date=end_date,
        include_past=True,
        route_id=route_id,
    )


def _route_path_or_404(
    db: Session,
    trip_id: int,
    origin_city_id: int | None,
    destination_city_id: int | None,
    public_view: bool = False,
) -> TripRoutePath:
    path = service.get_trip_route_path(
        db,
        trip_id,
        origin_city_id,
        destination_city_id,
        public_view=public_view,
    )
    if path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el recorrido de este viaje.",
        )
    return path


@router.get("/public/{trip_id}/route-path", response_model=TripRoutePath)
def get_public_trip_route_path(
    trip_id: int,
    db: Annotated[Session, Depends(get_db)],
    origin_city_id: Annotated[int | None, Query(gt=0)] = None,
    destination_city_id: Annotated[int | None, Query(gt=0)] = None,
):
    """Recorrido del viaje (origen, paradas y destino) para dibujarlo en un mapa."""
    return _route_path_or_404(
        db,
        trip_id,
        origin_city_id,
        destination_city_id,
        public_view=True,
    )


def _get_trip_bus_photo(db: Session, trip_id: int, photo_id: int) -> BusPhoto:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Viaje no encontrado.")
    bus = db.get(Bus, trip.bus_id)
    if bus is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bus no encontrado.")
    photo = next((item for item in bus.photos if item.id == photo_id), None)
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada.")
    return photo


@router.get("/public/{trip_id}/bus/photos/{photo_id}")
def get_public_trip_bus_photo(trip_id: int, photo_id: int, db: Annotated[Session, Depends(get_db)]):
    photo = _get_trip_bus_photo(db, trip_id, photo_id)
    try:
        return FileResponse(resolve_upload(photo.file_path))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Foto no encontrada.") from None


@router.get("/{trip_id}/bus/photos/{photo_id}")
def get_trip_bus_photo(
    trip_id: int,
    photo_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_passenger)],
):
    photo = _get_trip_bus_photo(db, trip_id, photo_id)
    try:
        return FileResponse(resolve_upload(photo.file_path))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Foto no encontrada.") from None


@router.get("/{trip_id}/route-path", response_model=TripRoutePath)
def get_trip_route_path(
    trip_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_passenger)],
    origin_city_id: Annotated[int | None, Query(gt=0)] = None,
    destination_city_id: Annotated[int | None, Query(gt=0)] = None,
):
    """Igual que la versión pública, para pasajeros con sesión."""
    return _route_path_or_404(db, trip_id, origin_city_id, destination_city_id)


@router.get(
    "/cities",
    response_model=list[CityOption],
)
def list_cities(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_passenger)],
):
    """
    Devuelve las ciudades registradas.
    """
    return service.get_cities(db)


@router.get(
    "/search",
    response_model=list[TripSearchResult],
)
def search_available_trips(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[Account, Depends(require_passenger)],
    origin_city_id: Annotated[int | None, Query(gt=0)] = None,
    destination_city_id: Annotated[int | None, Query(gt=0)] = None,
    route_id: Annotated[int | None, Query(gt=0)] = None,
    travel_date: date | None = None,
    end_date: date | None = None,
    include_past: bool = False,
):
    """
    Lista los viajes programados disponibles.

    Sin filtros devuelve todos; el origen, el destino y el rango de fechas son
    opcionales y sirven para reducir los resultados. Si include_past es True,
    incluye también viajes pasados para poder identificarlos y bloquearlos.
    """

    if (
        origin_city_id is not None
        and destination_city_id is not None
        and origin_city_id == destination_city_id
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El origen y el destino deben ser diferentes.",
        )
    if travel_date is not None and end_date is not None and end_date < travel_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La fecha final no puede ser anterior a la fecha inicial.",
        )
    ensure_valid_travel_date(travel_date)

    return service.search_trips(
        db=db,
        origin_city_id=origin_city_id,
        destination_city_id=destination_city_id,
        travel_date=travel_date,
        end_date=end_date,
        include_past=include_past,
        route_id=route_id,
    )


@router.get(
    "/cities-for-sale",
    response_model=list[CityOption],
)
def list_office_cities(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[Staff, Depends(require_office_staff)],
):
    return service.get_cities_for_cooperative(db, staff.cooperative_id)


@router.get(
    "/search-for-sale",
    response_model=list[TripSearchResult],
)
def search_office_trips(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[Staff, Depends(require_office_staff)],
    origin_city_id: Annotated[int, Query(gt=0)],
    destination_city_id: Annotated[int, Query(gt=0)],
    travel_date: date,
):
    if origin_city_id == destination_city_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El origen y el destino deben ser diferentes.",
        )
    return service.search_trips(
        db=db,
        origin_city_id=origin_city_id,
        destination_city_id=destination_city_id,
        travel_date=travel_date,
        cooperative_id=staff.cooperative_id,
    )
