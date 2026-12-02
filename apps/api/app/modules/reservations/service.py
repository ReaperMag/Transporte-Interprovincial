from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from app.modules.buses.models import Bus, BusTemplate, TemplateSeat
from app.modules.cooperatives.models import Cooperative
from app.modules.notifications.models import NotificationEvent
from app.modules.notifications.service import notify
from app.modules.passengers.models import Passenger, PassengerCategory
from app.modules.passengers.repository import get_passenger_by_id_number
from app.modules.reservations.models import (
    Reservation,
    ReservationSeat,
    ReservationStatus,
)
from app.modules.reservations.schemas import (
    ReservationCreate,
    ReservationPassengerInput,
    ReservationRead,
    ReservationSeatRead,
    PublicTripFare,
    PublicTripSeatsResponse,
    SeatAvailability,
    TripSeatsResponse,
    TripRouteStop,
)
from app.modules.sales.models import Payment, PaymentMethod, PaymentStatus
from app.modules.routes.models import City, Fare, Route, RouteType
from app.modules.schedules.models import Frequency, RouteSheet, RouteSheetStatus
from app.modules.accounts.models import Account
from app.modules.staff.models import Staff, StaffPosition
from app.modules.tickets.models import SaleChannel, Ticket, TicketStatus
from app.modules.trips.models import Trip, TripStatus
from app.modules.trips.service import ECUADOR_TIMEZONE


# Estados en los que una reserva sigue ocupando sus asientos.
ACTIVE_STATUSES = (
    ReservationStatus.PENDING_PAYMENT,
    ReservationStatus.PAYMENT_REVIEW,
    ReservationStatus.CONFIRMED,
)

# Estados en los que todavía se puede cancelar una reserva.
CANCELLABLE_STATUSES = (
    ReservationStatus.PENDING_PAYMENT,
)

# Menores de edad, tercera edad y personas con discapacidad pagan la mitad.
DISCOUNT_RATE = Decimal("0.50")

CENTS = Decimal("0.01")


class ReservationError(Exception):
    """Error de negocio al consultar o crear una reserva."""


class TripNotFoundError(ReservationError):
    pass


class InvalidSegmentError(ReservationError):
    pass


class SeatUnavailableError(ReservationError):
    pass


class FareNotFoundError(ReservationError):
    pass


class ReservationNotFoundError(ReservationError):
    pass


class ReservationNotCancellableError(ReservationError):
    pass


def now_local() -> datetime:
    """Hora actual de Ecuador, la misma que usa la búsqueda de viajes."""
    return datetime.now(ECUADOR_TIMEZONE)


def as_local(value: datetime) -> datetime:
    """
    SQLite devuelve las fechas sin zona horaria.
    Se interpretan como hora de Ecuador para poder compararlas.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=ECUADOR_TIMEZONE)
    return value.astimezone(ECUADOR_TIMEZONE)


# ---------------------------------------------------------------------------
# Viaje y tramo
# ---------------------------------------------------------------------------


def get_bookable_trip(db: Session, trip_id: int) -> Trip:
    """
    Obtiene un viaje que todavía se puede vender:
    programado, con salida futura y de una cooperativa activa.
    """
    trip = db.scalar(
        select(Trip)
        .where(Trip.id == trip_id)
        .with_for_update()
        .options(
            selectinload(Trip.frequency)
            .selectinload(Frequency.route)
            .selectinload(Route.stops),
            selectinload(Trip.bus).selectinload(Bus.template),
        )
    )

    if trip is None or trip.status != TripStatus.SCHEDULED:
        raise TripNotFoundError("El viaje no existe o ya no está disponible.")

    if as_local(trip.departure_at) <= now_local():
        raise TripNotFoundError("El viaje ya salió.")

    cooperative = db.get(Cooperative, trip.cooperative_id)
    if cooperative is None or not cooperative.is_active:
        raise TripNotFoundError("El viaje no existe o ya no está disponible.")

    return trip


def get_route_city_order(route: Route) -> list[int]:
    """
    Devuelve las ciudades de la ruta en el orden en que las recorre el bus:
    origen, paradas intermedias y destino.
    """
    stops = sorted(route.stops, key=lambda stop: stop.stop_order)
    return [
        route.origin_city_id,
        *(stop.city_id for stop in stops),
        route.destination_city_id,
    ]


def get_segment(
    route: Route,
    origin_city_id: int,
    destination_city_id: int,
) -> tuple[int, int]:
    """
    Convierte un tramo en posiciones dentro de la ruta.

    Por ejemplo, en Quito - Latacunga - Ambato - Loja,
    el tramo Latacunga - Loja es (1, 3).
    """
    city_order = get_route_city_order(route)

    if (
        origin_city_id not in city_order
        or destination_city_id not in city_order
    ):
        raise InvalidSegmentError("El tramo no pertenece a la ruta del viaje.")

    start = city_order.index(origin_city_id)
    end = city_order.index(destination_city_id)

    if start >= end:
        raise InvalidSegmentError("El destino debe estar después del origen en la ruta.")

    if route.route_type == RouteType.DIRECT and start != 0:
        raise InvalidSegmentError(
            "En una ruta directa solo se puede comprar desde la ciudad de origen."
        )

    return start, end


def segments_overlap(first: tuple[int, int], second: tuple[int, int]) -> bool:
    """
    Dos tramos se cruzan si comparten al menos una parte del recorrido.
    Quito - Latacunga y Latacunga - Loja no se cruzan.
    """
    return first[0] < second[1] and second[0] < first[1]


# ---------------------------------------------------------------------------
# Asientos ocupados
# ---------------------------------------------------------------------------


REVIEW_EXPIRED_MESSAGE = (
    "El comprobante no se alcanzó a revisar a tiempo, así que la reserva se canceló "
    "y los asientos se liberaron. Acércate a una oficina de la cooperativa con tu "
    "comprobante para que te emitan el boleto o te devuelvan el dinero."
)


def cancel_expired_reviews(db: Session, current_time: datetime) -> int:
    """
    Cancela las reservas cuyo comprobante nadie revisó dentro del tiempo máximo.
    El pago queda vencido y el pasajero recibe el aviso de ir a la oficina.
    """
    in_review = db.scalars(
        select(Reservation).where(
            Reservation.status == ReservationStatus.PAYMENT_REVIEW,
            Reservation.review_expires_at.is_not(None),
        )
    ).all()

    cancelled = 0
    for reservation in in_review:
        if as_local(reservation.review_expires_at) > current_time:
            continue

        reservation.status = ReservationStatus.CANCELLED
        reservation.review_expires_at = None
        for payment in db.scalars(
            select(Payment).where(
                Payment.reservation_id == reservation.id,
                Payment.status == PaymentStatus.PENDING,
            )
        ).all():
            payment.status = PaymentStatus.EXPIRED

        notify(
            db,
            account_id=reservation.buyer_account_id,
            event=NotificationEvent.PAYMENT_REVIEW_EXPIRED,
            title="Comprobante sin revisar",
            message=REVIEW_EXPIRED_MESSAGE,
            reservation_id=reservation.id,
        )
        cancelled += 1

    return cancelled


def alert_clerks_about_due_reviews(db: Session, current_time: datetime) -> int:
    """
    Avisa a los oficinistas de la cooperativa cuando un comprobante llega a la
    mitad de su tiempo de revisión. Cada reserva se avisa una sola vez.
    """
    in_review = db.scalars(
        select(Reservation).where(
            Reservation.status == ReservationStatus.PAYMENT_REVIEW,
            Reservation.review_expires_at.is_not(None),
            Reservation.review_alert_sent_at.is_(None),
        )
    ).all()

    alerted = 0
    for reservation in in_review:
        trip = db.get(Trip, reservation.trip_id)
        cooperative = db.get(Cooperative, trip.cooperative_id)
        deadline = as_local(reservation.review_expires_at)
        half_time = timedelta(minutes=cooperative.payment_review_timeout_minutes / 2)
        if current_time < deadline - half_time:
            continue

        clerk_account_ids = db.scalars(
            select(Staff.account_id)
            .join(Account, Staff.account_id == Account.id)
            .where(
                Staff.cooperative_id == trip.cooperative_id,
                Staff.position == StaffPosition.CLERK,
                Staff.is_active.is_(True),
                Account.is_active.is_(True),
            )
        ).all()
        for account_id in clerk_account_ids:
            notify(
                db,
                account_id=account_id,
                event=NotificationEvent.PAYMENT_REVIEW_DUE,
                title="Comprobante por vencer",
                message=(
                    f"El comprobante de la reserva #{reservation.id} vence a las "
                    f"{deadline:%H:%M}. Revísalo antes de que la reserva se cancele."
                ),
                reservation_id=reservation.id,
            )

        reservation.review_alert_sent_at = current_time
        alerted += 1

    return alerted


def release_expired_reservations(db: Session) -> int:
    """
    Marca como vencidas las reservas que no se pagaron a tiempo y cancela
    las que tienen el comprobante sin revisar después del tiempo máximo.
    Sus asientos quedan libres para otros pasajeros.
    """
    current_time = now_local()

    pending = db.scalars(
        select(Reservation).where(
            Reservation.status == ReservationStatus.PENDING_PAYMENT,
            Reservation.expires_at.is_not(None),
        )
    ).all()

    expired = 0
    for reservation in pending:
        if as_local(reservation.expires_at) <= current_time:
            reservation.status = ReservationStatus.EXPIRED
            notify(
                db,
                account_id=reservation.buyer_account_id,
                event=NotificationEvent.RESERVATION_EXPIRED,
                title="Reserva vencida",
                message=(
                    "Tu reserva venció porque el pago no se completó a tiempo. "
                    "Los asientos quedaron libres; puedes hacer una nueva reserva."
                ),
                reservation_id=reservation.id,
            )
            expired += 1

    expired += cancel_expired_reviews(db, current_time)
    # La sesión no hace autoflush: sin esto, la consulta siguiente devolvería las
    # reservas recién canceladas (aún como «en revisión» en la base) con la fecha ya vacía.
    db.flush()
    alerted = alert_clerks_about_due_reviews(db, current_time)

    if expired or alerted:
        db.commit()

    return expired


def get_occupied_seat_ids(
    db: Session,
    trip: Trip,
    segment: tuple[int, int],
) -> set[int]:
    """
    Devuelve los asientos del viaje que ya están ocupados
    en alguna parte del tramo consultado.
    """
    route = trip.frequency.route
    city_order = get_route_city_order(route)
    occupied: set[int] = set()

    # Asientos de pasajeros que no abordaron: se liberan al iniciar el viaje.
    no_show_seat_ids = select(Ticket.reservation_seat_id).where(
        Ticket.trip_id == trip.id,
        Ticket.status == TicketStatus.NO_SHOW,
        Ticket.reservation_seat_id.is_not(None),
    )

    reserved_seats = db.scalars(
        select(ReservationSeat)
        .join(Reservation, ReservationSeat.reservation_id == Reservation.id)
        .where(
            Reservation.trip_id == trip.id,
            Reservation.status.in_(ACTIVE_STATUSES),
            or_(
                Reservation.status != ReservationStatus.PENDING_PAYMENT,
                Reservation.expires_at.is_(None),
                Reservation.expires_at > now_local(),
            ),
            ReservationSeat.id.not_in(no_show_seat_ids),
        )
    ).all()

    # Boletos que no pasan por una reserva, como la venta extra del chofer.
    direct_tickets = db.scalars(
        select(Ticket).where(
            Ticket.trip_id == trip.id,
            Ticket.reservation_seat_id.is_(None),
            Ticket.status.not_in((TicketStatus.CANCELLED, TicketStatus.NO_SHOW)),
        )
    ).all()

    for item in [*reserved_seats, *direct_tickets]:
        if (
            item.origin_city_id not in city_order
            or item.destination_city_id not in city_order
        ):
            # Si no se puede ubicar el tramo, se considera ocupado todo el viaje.
            occupied.add(item.seat_id)
            continue

        taken = (
            city_order.index(item.origin_city_id),
            city_order.index(item.destination_city_id),
        )
        if segments_overlap(segment, taken):
            occupied.add(item.seat_id)

    return occupied


def get_trip_seats(
    db: Session,
    trip_id: int,
    origin_city_id: int,
    destination_city_id: int,
    *,
    release_expired: bool = True,
) -> TripSeatsResponse:
    """
    Devuelve el mapa de asientos del bus del viaje,
    indicando cuáles están libres para el tramo consultado.
    """
    if release_expired:
        release_expired_reservations(db)

    trip = get_bookable_trip(db, trip_id)
    segment = get_segment(trip.frequency.route, origin_city_id, destination_city_id)
    occupied = get_occupied_seat_ids(db, trip, segment)

    template: BusTemplate = trip.template or trip.bus.template
    seats = sorted(
        template.seats,
        key=lambda seat: (seat.floor, seat.number),
    )
    seat_types = sorted(
        {seat.seat_type for seat in template.seats},
        key=lambda seat_type: seat_type.value,
    )
    fares = [
        PublicTripFare(
            seatType=seat_type,
            price=get_fare_price(
                db,
                trip.frequency.route_id,
                origin_city_id,
                destination_city_id,
                next(seat for seat in template.seats if seat.seat_type == seat_type),
            ),
        )
        for seat_type in seat_types
    ]
    route = trip.frequency.route
    route_stops = [
        TripRouteStop(
            cityId=route.origin_city_id,
            cityName=db.get(City, route.origin_city_id).name,
            distanceFromOriginKm=Decimal("0.00"),
        ),
        *[
            TripRouteStop(
                cityId=stop.city_id,
                cityName=db.get(City, stop.city_id).name,
                distanceFromOriginKm=stop.distance_from_origin_km,
            )
            for stop in sorted(route.stops, key=lambda item: item.stop_order)
        ],
        TripRouteStop(
            cityId=route.destination_city_id,
            cityName=db.get(City, route.destination_city_id).name,
            distanceFromOriginKm=route.total_distance_km,
        ),
    ]

    return TripSeatsResponse(
        tripId=trip.id,
        originCityId=origin_city_id,
        destinationCityId=destination_city_id,
        busTemplateId=template.id,
        floors=template.floors,
        rows=template.rows,
        columns=template.columns,
        seats=[
            SeatAvailability(
                seatId=seat.id,
                number=seat.number,
                floor=seat.floor,
                row=seat.row,
                column=seat.column,
                seatType=seat.seat_type,
                isAvailable=seat.id not in occupied,
            )
            for seat in seats
        ],
        fares=fares,
        routeStops=route_stops,
        totalDistanceKm=route.total_distance_km,
    )


def get_public_trip_seats(
    db: Session,
    trip_id: int,
    origin_city_id: int,
    destination_city_id: int,
) -> PublicTripSeatsResponse:
    visible_trip = db.scalar(
        select(Trip.id)
        .join(Frequency, Trip.frequency_id == Frequency.id)
        .join(Route, Frequency.route_id == Route.id)
        .join(Bus, Trip.bus_id == Bus.id)
        .outerjoin(
            RouteSheet,
            and_(
                Trip.route_sheet_id == RouteSheet.id,
                RouteSheet.cooperative_id == Trip.cooperative_id,
            ),
        )
        .where(
            Trip.id == trip_id,
            Trip.cooperative_id == Frequency.cooperative_id,
            Trip.cooperative_id == Route.cooperative_id,
            Trip.cooperative_id == Bus.cooperative_id,
            Frequency.is_active.is_(True),
            Route.is_active.is_(True),
            Bus.is_active.is_(True),
            or_(
                Trip.route_sheet_id.is_(None),
                RouteSheet.status == RouteSheetStatus.PUBLISHED,
            ),
        )
    )
    if visible_trip is None:
        raise TripNotFoundError("El viaje no existe o ya no está disponible.")

    availability = get_trip_seats(
        db, trip_id, origin_city_id, destination_city_id, release_expired=False
    )
    return PublicTripSeatsResponse(
        **availability.model_dump(exclude={"fares"}),
        fares=availability.fares,
    )


# ---------------------------------------------------------------------------
# Precio
# ---------------------------------------------------------------------------


def get_fare_price(
    db: Session,
    route_id: int,
    origin_city_id: int,
    destination_city_id: int,
    seat: TemplateSeat,
) -> Decimal:
    """Busca la tarifa exacta; si falta, la calcula proporcionalmente por kilómetros."""
    fare = db.scalar(
        select(Fare).where(
            Fare.route_id == route_id,
            Fare.origin_city_id == origin_city_id,
            Fare.destination_city_id == destination_city_id,
            Fare.seat_type == seat.seat_type,
        )
    )

    if fare is not None:
        return fare.price

    route = db.get(Route, route_id)
    if route is None:
        raise FareNotFoundError(
            f"No hay una tarifa registrada para el asiento {seat.number} en este tramo."
        )

    city_order = get_route_city_order(route)
    if (
        origin_city_id not in city_order
        or destination_city_id not in city_order
    ):
        raise FareNotFoundError(
            f"No hay una tarifa registrada para el asiento {seat.number} en este tramo."
        )

    kilometer = {
        route.origin_city_id: Decimal("0.00"),
        route.destination_city_id: route.total_distance_km or Decimal("0"),
    }
    for stop in sorted(route.stops, key=lambda item: item.stop_order):
        kilometer[stop.city_id] = stop.distance_from_origin_km or Decimal("0")

    if origin_city_id not in kilometer or destination_city_id not in kilometer:
        raise FareNotFoundError(
            f"No hay una tarifa registrada para el asiento {seat.number} en este tramo."
        )
    traveled_km = abs(kilometer[destination_city_id] - kilometer[origin_city_id])
    total_km = route.total_distance_km
    full_fare = db.scalar(
        select(Fare).where(
            Fare.route_id == route_id,
            Fare.origin_city_id == route.origin_city_id,
            Fare.destination_city_id == route.destination_city_id,
            Fare.seat_type == seat.seat_type,
        )
    )
    if full_fare is None:
        raise FareNotFoundError(
            f"No hay una tarifa registrada para el asiento {seat.number} en este tramo "
            "ni una tarifa completa para calcular una estimación."
        )
    if total_km is None or total_km <= 0:
        start_index = city_order.index(origin_city_id)
        end_index = city_order.index(destination_city_id)
        traveled_segments = end_index - start_index
        total_segments = len(city_order) - 1
        provisional = (
            full_fare.price
            * Decimal(traveled_segments)
            / Decimal(total_segments)
        ).quantize(CENTS, rounding=ROUND_HALF_UP)
        return provisional

    provisional = (
        full_fare.price
        * traveled_km
        / total_km
    ).quantize(CENTS, rounding=ROUND_HALF_UP)
    return provisional


def calculate_discount(base_price: Decimal, category: PassengerCategory) -> Decimal:
    """
    Aplica el descuento de ley según la categoría que declara quien compra.

    En la oficina, el oficinista confía en lo que dice el comprador; en línea,
    el pasajero sube su documento con el comprobante de pago. En ambos casos el chofer verifica la categoría
    al subir al bus, y si no corresponde, el pasajero cambia el boleto en oficina.
    """
    if category == PassengerCategory.REGULAR:
        return Decimal("0.00")

    return (base_price * DISCOUNT_RATE).quantize(CENTS, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Crear reservas
# ---------------------------------------------------------------------------


def get_or_create_passenger(
    db: Session,
    data: ReservationPassengerInput,
) -> Passenger:
    """
    Reutiliza al pasajero si su cédula ya está registrada.
    Si no existe, lo registra sin cuenta, como acompañante.
    """
    passenger = get_passenger_by_id_number(db, data.idNumber)

    if passenger is not None:
        # Solo completa los datos que faltan; no reemplaza los existentes.
        if passenger.birth_date is None and data.birthDate is not None:
            passenger.birth_date = data.birthDate
        if passenger.phone is None and data.phone:
            passenger.phone = data.phone.strip()
        if passenger.email is None and data.email:
            passenger.email = data.email.strip().lower()
        return passenger

    passenger = Passenger(
        id_number=data.idNumber.upper(),
        first_name=data.firstName,
        last_name=data.lastName,
        birth_date=data.birthDate,
        phone=data.phone.strip() if data.phone else None,
        email=data.email.strip().lower() if data.email else None,
        category=data.category,
    )
    db.add(passenger)
    db.flush()

    return passenger


def create_reservation(
    db: Session,
    payload: ReservationCreate,
    *,
    buyer_account_id: int | None = None,
    sold_by: Staff | None = None,
) -> Reservation:
    """
    Aparta los asientos de un viaje para uno o varios pasajeros.

    La reserva queda pendiente de pago y vence según el tiempo
    configurado por la cooperativa. Si la vende un oficinista,
    queda registrado quién la vendió.
    """
    release_expired_reservations(db)

    trip = get_bookable_trip(db, payload.tripId)

    if sold_by is not None and sold_by.cooperative_id != trip.cooperative_id:
        raise TripNotFoundError("El viaje no pertenece a tu cooperativa.")

    route = trip.frequency.route
    segment = get_segment(route, payload.originCityId, payload.destinationCityId)
    occupied = get_occupied_seat_ids(db, trip, segment)

    template_seats = {seat.id: seat for seat in (trip.template or trip.bus.template).seats}
    if payload.seatSelections is not None:
        requested_counts = {
            selection.seatType: selection.quantity
            for selection in payload.seatSelections
        }
        actual_counts: dict[object, int] = {}
        for item in payload.seats:
            seat = template_seats.get(item.seatId)
            if seat is None:
                raise SeatUnavailableError("El asiento no pertenece al bus de este viaje.")
            actual_counts[seat.seat_type] = actual_counts.get(seat.seat_type, 0) + 1
        if actual_counts != {
            seat_type: requested_counts.get(seat_type, 0)
            for seat_type in actual_counts
        } or set(actual_counts) != set(requested_counts):
            raise SeatUnavailableError(
                "Los asientos seleccionados no coinciden con las cantidades solicitadas por tipo."
            )

    reservation_seats: list[ReservationSeat] = []
    total = Decimal("0.00")

    for item in payload.seats:
        seat = template_seats.get(item.seatId)
        if seat is None:
            raise SeatUnavailableError("El asiento no pertenece al bus de este viaje.")

        if seat.id in occupied:
            raise SeatUnavailableError(f"El asiento {seat.number} ya está ocupado.")

        passenger = get_or_create_passenger(db, item.passenger)

        base_price = get_fare_price(
            db,
            route.id,
            payload.originCityId,
            payload.destinationCityId,
            seat,
        )
        discount = calculate_discount(base_price, item.passenger.category)
        price = base_price - discount

        reservation_seats.append(
            ReservationSeat(
                seat_id=seat.id,
                passenger_id=passenger.id,
                origin_city_id=payload.originCityId,
                destination_city_id=payload.destinationCityId,
                seat_type=seat.seat_type,
                passenger_category=item.passenger.category,
                base_price=base_price,
                discount_amount=discount,
                price=price,
            )
        )
        total += price

    cooperative = db.get(Cooperative, trip.cooperative_id)
    expires_at = now_local() + timedelta(
        minutes=cooperative.reservation_timeout_minutes
    )

    reservation = Reservation(
        trip_id=trip.id,
        buyer_account_id=buyer_account_id,
        sold_by_id=sold_by.id if sold_by is not None else None,
        status=ReservationStatus.PENDING_PAYMENT,
        expires_at=expires_at,
        total=total,
        seats=reservation_seats,
    )
    db.add(reservation)
    db.flush()

    if buyer_account_id is not None and payload.paymentMethod is not None:
        db.add(
            Payment(
                reservation_id=reservation.id,
                method=PaymentMethod(payload.paymentMethod),
                amount=reservation.total,
                status=PaymentStatus.PENDING,
            )
        )

    seat_count = len(reservation_seats)
    notify(
        db,
        account_id=buyer_account_id,
        event=NotificationEvent.RESERVATION_CREATED,
        title="Reserva creada",
        message=(
            f"Apartamos {seat_count} "
            f"{'asiento' if seat_count == 1 else 'asientos'} por un total de "
            f"${total:.2f}. Completa el pago antes del "
            f"{as_local(expires_at):%d/%m/%Y a las %H:%M}; si no, los asientos "
            "se liberarán."
        ),
        reservation_id=reservation.id,
    )
    db.commit()
    db.refresh(reservation)

    return reservation


# ---------------------------------------------------------------------------
# Consultar y cancelar
# ---------------------------------------------------------------------------


def get_reservation(db: Session, reservation_id: int) -> Reservation:
    reservation = db.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .options(selectinload(Reservation.seats))
    )
    if reservation is None:
        raise ReservationNotFoundError("Reserva no encontrada.")
    return reservation


def get_reservation_cooperative_id(db: Session, reservation: Reservation) -> int:
    """Cooperativa dueña del viaje de la reserva."""
    trip = db.get(Trip, reservation.trip_id)
    return trip.cooperative_id


def list_account_reservations(db: Session, account_id: int) -> list[Reservation]:
    """
    Reservas de un pasajero con cuenta, de la más reciente a la más antigua:
    las que hizo en la app y las que un oficinista vendió a su nombre (antes
    o después de registrarse).
    """
    release_expired_reservations(db)

    own_passenger = select(Passenger.id).where(Passenger.account_id == account_id)
    with_own_seat = select(ReservationSeat.reservation_id).where(
        ReservationSeat.passenger_id.in_(own_passenger)
    )

    return list(
        db.scalars(
            select(Reservation)
            .where(
                or_(
                    Reservation.buyer_account_id == account_id,
                    Reservation.id.in_(with_own_seat),
                )
            )
            .options(selectinload(Reservation.seats))
            .order_by(Reservation.created_at.desc(), Reservation.id.desc())
        ).all()
    )


def build_account_reservation_read(
    db: Session,
    reservation: Reservation,
    account_id: int,
) -> ReservationRead:
    """
    Arma la reserva para el historial del pasajero. Si no la compró él (por
    ejemplo, una venta en oficina para un grupo), solo muestra sus asientos
    para no exponer los datos de las demás personas.
    """
    if reservation.buyer_account_id == account_id:
        return build_reservation_read(db, reservation)

    passenger_id = db.scalar(select(Passenger.id).where(Passenger.account_id == account_id))
    return build_reservation_read(db, reservation, only_passenger_id=passenger_id)


def cancel_reservation(db: Session, reservation: Reservation) -> Reservation:
    """Cancela una reserva que todavía no tiene boletos emitidos."""
    release_expired_reservations(db)
    db.refresh(reservation)

    if reservation.status not in CANCELLABLE_STATUSES:
        raise ReservationNotCancellableError(
            "Solo se pueden cancelar reservas antes de enviar el comprobante de pago."
        )

    reservation.status = ReservationStatus.CANCELLED
    notify(
        db,
        account_id=reservation.buyer_account_id,
        event=NotificationEvent.RESERVATION_CANCELLED,
        title="Reserva cancelada",
        message="Tu reserva fue cancelada y los asientos quedaron libres.",
        reservation_id=reservation.id,
    )
    db.commit()
    db.refresh(reservation)

    return reservation


def build_reservation_read(
    db: Session,
    reservation: Reservation,
    *,
    only_passenger_id: int | None = None,
) -> ReservationRead:
    """
    Arma la respuesta de una reserva con sus asientos y pasajeros.

    Con only_passenger_id solo incluye los asientos de ese pasajero y el
    total corresponde a esos asientos.
    """
    trip = db.get(Trip, reservation.trip_id)
    seats = sorted(reservation.seats, key=lambda item: item.id)
    if only_passenger_id is not None:
        seats = [item for item in seats if item.passenger_id == only_passenger_id]
    first_seat = seats[0]

    seat_rows: list[ReservationSeatRead] = []
    for item in seats:
        template_seat = db.get(TemplateSeat, item.seat_id)
        passenger = db.get(Passenger, item.passenger_id)
        seat_rows.append(
            ReservationSeatRead(
                seatId=item.seat_id,
                seatNumber=template_seat.number,
                seatType=item.seat_type,
                passengerId=passenger.id,
                passengerIdNumber=passenger.id_number,
                passengerName=f"{passenger.first_name} {passenger.last_name}",
                passengerCategory=item.passenger_category,
                basePrice=item.base_price,
                discountAmount=item.discount_amount,
                price=item.price,
            )
        )

    return ReservationRead(
        id=reservation.id,
        tripId=reservation.trip_id,
        status=reservation.status,
        originCityId=first_seat.origin_city_id,
        originCityName=db.get(City, first_seat.origin_city_id).name,
        destinationCityId=first_seat.destination_city_id,
        destinationCityName=db.get(City, first_seat.destination_city_id).name,
        departureAt=trip.departure_at,
        expiresAt=reservation.expires_at,
        total=(
            reservation.total
            if only_passenger_id is None
            else sum((item.price for item in seats), Decimal("0.00"))
        ),
        seats=seat_rows,
        channel=SaleChannel.OFFICE if reservation.sold_by_id else SaleChannel.ONLINE,
    )
