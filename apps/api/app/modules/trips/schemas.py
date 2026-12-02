from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.modules.buses.models import SeatType


class CityOption(BaseModel):
    id: int
    name: str
    province: str
    canton: str | None = None


class TripFareOption(BaseModel):
    seatType: SeatType
    price: Decimal


class TripSearchResult(BaseModel):
    tripId: int
    routeId: int

    cooperativeId: int
    cooperativeName: str

    originCityId: int
    originCityName: str

    destinationCityId: int
    destinationCityName: str

    departureAt: datetime
    durationMinutes: int | None

    busId: int
    busNumber: str
    busTemplateId: int

    isPast: bool = False
    totalSeats: int = 0
    availableSeats: int = 0

    fares: list[TripFareOption]

class RoutePathPoint(BaseModel):
    cityId: int
    name: str
    province: str
    order: int
    kind: Literal["origin", "stop", "destination"]
    minutesFromOrigin: int | None = None
    distanceFromOriginKm: Decimal | None = None
    latitude: float | None = None
    longitude: float | None = None
    # False cuando el punto queda fuera del tramo que el pasajero busca.
    inSegment: bool = True


class RoutePathSegment(BaseModel):
    fromCityId: int
    toCityId: int
    # Pares [latitud, longitud] del trazo entre los dos puntos.
    path: list[tuple[float, float]]
    # True si sigue la carretera; False si es una línea recta de respaldo.
    isRoad: bool
    inSegment: bool = True
    distanceKm: Decimal | None = None


class TripBusDetails(BaseModel):
    busId: int
    number: str
    plate: str
    brand: str | None = None
    model: str | None = None
    year: int | None = None
    origin: str | None = None
    passengerCapacity: int | None = None
    floors: int = 1
    chassisBrand: str
    chassisNumber: str | None = None
    bodyBrand: str
    photoUrls: list[str] = []


class TripRoutePath(BaseModel):
    tripId: int
    routeId: int
    durationMinutes: int | None = None
    points: list[RoutePathPoint]
    segments: list[RoutePathSegment] = []
    bus: TripBusDetails | None = None
