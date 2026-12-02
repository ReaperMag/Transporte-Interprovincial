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
    latitude: float | None = None
    longitude: float | None = None
    # False cuando el punto queda fuera del tramo que el pasajero busca.
    inSegment: bool = True


class TripRoutePath(BaseModel):
    tripId: int
    routeId: int
    durationMinutes: int | None = None
    points: list[RoutePathPoint]
