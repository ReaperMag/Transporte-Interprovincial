from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.passengers.models import PassengerCategory
from app.modules.tickets.models import SaleChannel, TicketStatus
from app.modules.trips.models import TripProblemType, TripStatus


class BusStaffTripSummary(BaseModel):
    """Viaje del bus asignado, como lo ve el personal del bus en su lista."""

    id: int
    status: TripStatus
    departureAt: datetime
    originCityName: str
    destinationCityName: str
    busNumber: str
    ticketsSold: int
    passengersBoarded: int


class BusStaffPassenger(BaseModel):
    """Pasajero con boleto en el viaje y su estado de abordaje."""

    ticketId: int
    seatNumber: int
    passengerName: str
    passengerIdNumber: str
    passengerCategory: PassengerCategory
    originCityName: str
    destinationCityName: str
    channel: SaleChannel
    price: Decimal
    status: TicketStatus
    validatedAt: datetime | None
    rejectionReason: str | None


class BusStaffTripStop(BaseModel):
    stopOrder: int
    cityId: int
    cityName: str
    arrivalAt: datetime | None
    arrivedByName: str | None
    isNext: bool
    boardingStartedAt: datetime | None = None
    boardingStartedByName: str | None = None
    boardingFinishedAt: datetime | None = None
    boardingFinishedByName: str | None = None


class TripProblemRead(BaseModel):
    id: int
    tripId: int
    problemType: TripProblemType | None
    comment: str
    reportedByName: str | None
    reportedAt: datetime
    resolvedAt: datetime | None
    resolvedByName: str | None


class TripStopRead(BaseModel):
    cityId: int
    cityName: str


class BusStaffTripDetail(BusStaffTripSummary):
    boardingStartedAt: datetime | None
    startedAt: datetime | None
    finishedAt: datetime | None
    stops: list[BusStaffTripStop] = Field(default_factory=list)
    passengers: list[BusStaffPassenger]
    problems: list[TripProblemRead] = []


class TripStopArrivalRequest(BaseModel):
    """Optimistic version of the next stop shown to the bus staff."""

    expectedNextStopOrder: int = Field(gt=0)


class TicketValidationRequest(BaseModel):
    """Código leído del QR o escrito a mano por el personal del bus."""

    code: str = Field(min_length=1, max_length=64)


class TicketValidationResult(BaseModel):
    # boarded: el boleto quedó usado y la persona sube.
    # needs_category_check: hay que revisar la cédula o el carné antes de subir.
    result: Literal["boarded", "needs_category_check"]
    message: str
    passenger: BusStaffPassenger


class TripProblemCreate(BaseModel):
    """Problema que reporta el personal del bus: el comentario es obligatorio."""

    comment: str = Field(min_length=3, max_length=500)
    problemType: TripProblemType | None = None
