from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.validators import Cedula, EmailWithDomain, PersonName, Phone
from app.modules.buses.models import SeatType
from app.modules.passengers.models import PassengerCategory
from app.modules.reservations.models import ReservationStatus
from app.modules.tickets.models import SaleChannel


class SeatAvailability(BaseModel):
    seatId: int
    number: int
    floor: int
    row: int
    column: int
    seatType: SeatType
    isAvailable: bool


class PublicTripFare(BaseModel):
    seatType: SeatType
    price: Decimal


class TripRouteStop(BaseModel):
    cityId: int
    cityName: str
    distanceFromOriginKm: Decimal | None = None


class TripSeatsResponse(BaseModel):
    tripId: int
    originCityId: int
    destinationCityId: int

    busTemplateId: int
    floors: int
    rows: int
    columns: int

    seats: list[SeatAvailability]
    fares: list[PublicTripFare] = Field(default_factory=list)
    routeStops: list[TripRouteStop] = Field(default_factory=list)
    totalDistanceKm: Decimal | None = None


class PublicTripSeatsResponse(TripSeatsResponse):
    pass


class ReservationPassengerInput(BaseModel):
    # Solo cédulas ecuatorianas, con su dígito verificador.
    idNumber: Cedula
    firstName: PersonName = Field(max_length=100)
    lastName: PersonName = Field(max_length=100)
    birthDate: date | None = None
    phone: Phone | None = Field(default=None, max_length=20)
    email: EmailWithDomain | None = Field(default=None, max_length=150)
    # Categoría que declara quien compra. El chofer la verifica al subir al bus.
    category: PassengerCategory = PassengerCategory.REGULAR

    @field_validator("phone", "email", mode="before")
    @classmethod
    def empty_optional_text(cls, value: object) -> object:
        # Un campo opcional que llega vacío se guarda como no registrado.
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ReservationSeatInput(BaseModel):
    seatId: int = Field(gt=0)
    passenger: ReservationPassengerInput


class ReservationSeatSelection(BaseModel):
    seatType: SeatType
    quantity: int = Field(ge=1, le=10)


class ReservationCreate(BaseModel):
    tripId: int = Field(gt=0)
    originCityId: int = Field(gt=0)
    destinationCityId: int = Field(gt=0)
    paymentMethod: Literal["deposit", "transfer"] | None = None
    seats: list[ReservationSeatInput] = Field(min_length=1, max_length=10)
    seatSelections: list[ReservationSeatSelection] | None = None

    @model_validator(mode="after")
    def validate_seats(self) -> "ReservationCreate":
        if self.originCityId == self.destinationCityId:
            raise ValueError("El origen y el destino deben ser diferentes.")

        seat_ids = [seat.seatId for seat in self.seats]
        if len(seat_ids) != len(set(seat_ids)):
            raise ValueError("No se puede repetir un asiento en la misma reserva.")

        id_numbers = [seat.passenger.idNumber.upper() for seat in self.seats]
        if len(id_numbers) != len(set(id_numbers)):
            raise ValueError("Un pasajero no puede ocupar dos asientos en la misma reserva.")

        if self.seatSelections is not None:
            selection_types = [selection.seatType for selection in self.seatSelections]
            if len(selection_types) != len(set(selection_types)):
                raise ValueError("No se puede repetir el tipo de asiento en la selección.")
            requested_total = sum(selection.quantity for selection in self.seatSelections)
            if requested_total != len(seat_ids):
                raise ValueError(
                    "La cantidad de asientos seleccionados no coincide con la cantidad solicitada."
                )

        return self


class ReservationSeatRead(BaseModel):
    seatId: int
    seatNumber: int
    seatType: SeatType

    passengerId: int
    passengerIdNumber: str
    passengerName: str
    passengerCategory: PassengerCategory

    basePrice: Decimal
    discountAmount: Decimal
    price: Decimal


class ReservationRead(BaseModel):
    id: int
    tripId: int
    status: ReservationStatus
    # online: la hizo el pasajero en la app; office: la vendió un oficinista.
    channel: SaleChannel

    originCityId: int
    originCityName: str
    destinationCityId: int
    destinationCityName: str
    departureAt: datetime

    expiresAt: datetime | None
    total: Decimal

    seats: list[ReservationSeatRead]
