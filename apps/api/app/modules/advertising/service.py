from collections import deque
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.modules.advertising.card_validation import validate_simulated_mastercard
from app.modules.advertising.models import (
    AdvertisementStatus,
    AdvertisingPaymentMethod,
    AdvertisingPaymentStatus,
    CooperativeAdvertisingAssignment,
    RouteAdvertisement,
    RouteAdvertisementPayment,
    RouteAdvertisementPaymentAttempt,
)
from app.modules.accounts.models import Account
from app.modules.cooperatives.models import Cooperative
from app.modules.routes.models import Route
from app.modules.trips.service import search_trips


ADVERTISING_ROTATION_INTERVAL_SECONDS = 30


class AdvertisementNotFoundError(Exception):
    pass


class AdvertisementRouteNotEligibleError(Exception):
    pass


class AdvertisementLimitReachedError(Exception):
    pass


class AdvertisementPaymentConflictError(Exception):
    pass


class InvalidAdvertisementDurationError(Exception):
    pass


class InvalidSimulatedPaymentError(Exception):
    pass


class CooperativeNotFoundError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def daily_rate() -> Decimal:
    return settings.advertising_daily_rate


def expire_advertisements(db: Session, now: datetime | None = None) -> int:
    """Marca como expiradas las publicidades activas cuyo periodo terminó."""
    expired = db.execute(
        update(RouteAdvertisement)
        .where(
            RouteAdvertisement.status == AdvertisementStatus.ACTIVE,
            RouteAdvertisement.expires_at <= (now or _now()),
        )
        .values(status=AdvertisementStatus.EXPIRED)
        .execution_options(synchronize_session="fetch")
    ).rowcount
    if expired:
        db.commit()
    return expired or 0


def _available_trip_counts(
    db: Session,
    cooperative_id: int | None,
) -> dict[int, int]:
    counts: dict[int, int] = {}
    for trip in search_trips(db, cooperative_id=cooperative_id):
        if trip.availableSeats > 0:
            counts[trip.routeId] = counts.get(trip.routeId, 0) + 1
    return counts


def eligible_routes(db: Session, cooperative_id: int) -> list[dict]:
    now = _now()
    expire_advertisements(db, now)
    available_counts = _available_trip_counts(db, cooperative_id)
    if not available_counts:
        return []

    occupied_route_ids = set(
        db.scalars(
            select(RouteAdvertisement.route_id).where(
                RouteAdvertisement.route_id.in_(available_counts),
                RouteAdvertisement.status.in_(
                    (AdvertisementStatus.PENDING, AdvertisementStatus.ACTIVE)
                ),
                or_(
                    RouteAdvertisement.expires_at.is_(None),
                    RouteAdvertisement.expires_at > now,
                ),
            )
        ).all()
    )
    route_ids = set(available_counts) - occupied_route_ids
    if not route_ids:
        return []

    routes = db.scalars(
        select(Route)
        .options(joinedload(Route.origin_city), joinedload(Route.destination_city))
        .where(
            Route.id.in_(route_ids),
            Route.cooperative_id == cooperative_id,
            Route.is_active.is_(True),
        )
        .order_by(Route.id)
    ).all()
    return [
        {
            "id": route.id,
            "origin_city": route.origin_city.name,
            "destination_city": route.destination_city.name,
            "available_trips": available_counts[route.id],
        }
        for route in routes
    ]


def _slot_usage(
    db: Session,
    cooperative_id: int,
    now: datetime | None = None,
) -> int:
    now = now or _now()
    return db.scalar(
        select(func.count(RouteAdvertisement.id))
        .join(RouteAdvertisement.payment)
        .where(
            RouteAdvertisement.cooperative_id == cooperative_id,
            RouteAdvertisement.status == AdvertisementStatus.ACTIVE,
            RouteAdvertisementPayment.status == AdvertisingPaymentStatus.APPROVED,
            RouteAdvertisement.starts_at <= now,
            RouteAdvertisement.expires_at > now,
        )
    ) or 0


def _assignment(
    db: Session,
    cooperative_id: int,
) -> CooperativeAdvertisingAssignment | None:
    return db.scalar(
        select(CooperativeAdvertisingAssignment).where(
            CooperativeAdvertisingAssignment.cooperative_id == cooperative_id
        )
    )


def _lock_cooperative_assignment(
    db: Session,
    cooperative_id: int,
) -> CooperativeAdvertisingAssignment | None:
    db.commit()
    if db.bind is not None and db.bind.dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    else:
        db.scalar(
            select(Cooperative.id)
            .where(Cooperative.id == cooperative_id)
            .with_for_update()
        )
    return db.scalar(
        select(CooperativeAdvertisingAssignment)
        .where(CooperativeAdvertisingAssignment.cooperative_id == cooperative_id)
        .with_for_update()
    )


def _slot_summary(
    db: Session,
    cooperative_id: int,
    now: datetime | None = None,
) -> dict[str, int]:
    assignment = _assignment(db, cooperative_id)
    assigned = assignment.assigned_slots if assignment is not None else 0
    occupied = _slot_usage(db, cooperative_id, now)
    return {
        "assigned_slots": assigned,
        "occupied_slots": occupied,
        "available_slots": max(0, assigned - occupied),
    }


def slot_limit(db: Session, cooperative_id: int) -> dict[str, int]:
    expire_advertisements(db)
    return _slot_summary(db, cooperative_id)


def update_cooperative_assignment(
    db: Session,
    cooperative_id: int,
    assigned_slots: int,
    administrator_id: int,
) -> None:
    if (
        isinstance(assigned_slots, bool)
        or not isinstance(assigned_slots, int)
        or assigned_slots < 0
    ):
        raise ValueError("La asignación debe ser un número entero no negativo.")
    expire_advertisements(db)
    assignment = _lock_cooperative_assignment(db, cooperative_id)
    if db.get(Cooperative, cooperative_id) is None:
        db.rollback()
        raise CooperativeNotFoundError
    if assignment is None:
        assignment = CooperativeAdvertisingAssignment(
            cooperative_id=cooperative_id,
            assigned_slots=assigned_slots,
            updated_by_account_id=administrator_id,
        )
        db.add(assignment)
    else:
        assignment.assigned_slots = assigned_slots
        assignment.updated_by_account_id = administrator_id
    db.commit()


def _advertisement_query():
    return select(RouteAdvertisement).options(
        joinedload(RouteAdvertisement.cooperative),
        joinedload(RouteAdvertisement.route).joinedload(Route.origin_city),
        joinedload(RouteAdvertisement.route).joinedload(Route.destination_city),
        joinedload(RouteAdvertisement.payment).joinedload(
            RouteAdvertisementPayment.attempts
        ),
    )


def admin_overview(
    db: Session,
    cooperative_id: int | None = None,
    route_id: int | None = None,
    status: AdvertisementStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    now = _now()
    expire_advertisements(db, now)
    all_advertisements = db.scalars(
        _advertisement_query().order_by(
            RouteAdvertisement.created_at.desc(), RouteAdvertisement.id.desc()
        )
    ).unique().all()
    summary = {
        "active_advertisements": sum(
            item.status == AdvertisementStatus.ACTIVE for item in all_advertisements
        ),
        "expired_advertisements": sum(
            item.status == AdvertisementStatus.EXPIRED for item in all_advertisements
        ),
        "approved_payments": sum(
            attempt.status == AdvertisingPaymentStatus.APPROVED
            for item in all_advertisements
            for attempt in item.payment.attempts
        ),
        "rejected_payments": sum(
            attempt.status == AdvertisingPaymentStatus.REJECTED
            for item in all_advertisements
            for attempt in item.payment.attempts
        ),
    }

    filters = []
    if cooperative_id is not None:
        filters.append(RouteAdvertisement.cooperative_id == cooperative_id)
    if route_id is not None:
        filters.append(RouteAdvertisement.route_id == route_id)
    if status is not None:
        filters.append(RouteAdvertisement.status == status)
    if date_from is not None:
        filters.append(
            RouteAdvertisement.created_at
            >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        filters.append(
            RouteAdvertisement.created_at
            < datetime.combine(
                date_to + timedelta(days=1), time.min, tzinfo=timezone.utc
            )
        )

    query = _advertisement_query().order_by(
        RouteAdvertisement.created_at.desc(), RouteAdvertisement.id.desc()
    )
    if filters:
        query = query.where(*filters)
    advertisements = db.scalars(query).unique().all()
    assignment_rows = db.execute(
        select(Cooperative, CooperativeAdvertisingAssignment, Account.email)
        .outerjoin(
            CooperativeAdvertisingAssignment,
            CooperativeAdvertisingAssignment.cooperative_id == Cooperative.id,
        )
        .outerjoin(
            Account,
            Account.id == CooperativeAdvertisingAssignment.updated_by_account_id,
        )
        .order_by(Cooperative.name)
    ).all()
    return {
        "items": [
            {
                **_advertisement_read(advertisement),
                "cooperative_name": advertisement.cooperative.name,
            }
            for advertisement in advertisements
        ],
        "summary": summary,
        "assignments": [
            {
                "id": assignment.id if assignment is not None else None,
                "cooperative_id": cooperative.id,
                "cooperative_name": cooperative.name,
                **_slot_summary(db, cooperative.id, now),
                "created_at": (
                    _as_utc(assignment.created_at)
                    if assignment is not None
                    else None
                ),
                "updated_at": (
                    _as_utc(assignment.updated_at)
                    if assignment is not None
                    else None
                ),
                "updated_by_email": administrator_email,
            }
            for cooperative, assignment, administrator_email in assignment_rows
        ],
        "cooperatives": [
            {"id": cooperative.id, "name": cooperative.name}
            for cooperative, _, _ in assignment_rows
        ],
    }


def _payment_history_read(attempt: RouteAdvertisementPaymentAttempt) -> dict:
    return {
        "id": attempt.id,
        "amount": attempt.amount,
        "method": attempt.method,
        "transaction_reference": attempt.transaction_reference,
        "status": attempt.status,
        "attempted_at": _as_utc(attempt.attempted_at),
        "approved_at": _as_utc(attempt.approved_at),
    }


def _advertisement_read(advertisement: RouteAdvertisement) -> dict:
    route = advertisement.route
    payment = advertisement.payment
    return {
        "id": advertisement.id,
        "cooperative_id": advertisement.cooperative_id,
        "route_id": advertisement.route_id,
        "route": {
            "id": route.id,
            "origin_city": route.origin_city.name,
            "destination_city": route.destination_city.name,
        },
        "duration_days": advertisement.duration_days,
        "daily_rate": advertisement.daily_rate,
        "total_amount": advertisement.total_amount,
        "created_at": _as_utc(advertisement.created_at),
        "starts_at": _as_utc(advertisement.starts_at),
        "expires_at": _as_utc(advertisement.expires_at),
        "status": advertisement.status,
        "payment": {
            "id": payment.id,
            "amount": payment.amount,
            "method": payment.method,
            "transaction_reference": payment.transaction_reference,
            "status": payment.status,
            "attempted_at": _as_utc(payment.attempted_at),
            "approved_at": _as_utc(payment.approved_at),
        },
        "payment_history": [
            _payment_history_read(attempt) for attempt in payment.attempts
        ],
    }


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def create_advertisement(
    db: Session,
    cooperative_id: int,
    route_id: int,
    duration_days: int,
    payment_method: AdvertisingPaymentMethod,
) -> dict:
    if isinstance(duration_days, bool) or duration_days <= 0:
        raise InvalidAdvertisementDurationError
    if slot_limit(db, cooperative_id)["available_slots"] <= 0:
        raise AdvertisementLimitReachedError
    if not any(route["id"] == route_id for route in eligible_routes(db, cooperative_id)):
        raise AdvertisementRouteNotEligibleError

    rate = daily_rate()
    total = (rate * duration_days).quantize(Decimal("0.01"))
    advertisement = RouteAdvertisement(
        cooperative_id=cooperative_id,
        route_id=route_id,
        duration_days=duration_days,
        daily_rate=rate,
        total_amount=total,
        status=AdvertisementStatus.PENDING,
        payment=RouteAdvertisementPayment(
            amount=total,
            method=payment_method,
            status=AdvertisingPaymentStatus.PENDING,
        ),
    )
    db.add(advertisement)
    db.commit()
    return get_advertisement(db, cooperative_id, advertisement.id)


def process_simulated_payment(
    db: Session,
    cooperative_id: int,
    advertisement_id: int,
    card_number: str,
    expiry_date: str,
    security_code: str,
) -> dict:
    expire_advertisements(db)
    _lock_cooperative_assignment(db, cooperative_id)
    advertisement = db.scalars(
        _advertisement_query().where(
            RouteAdvertisement.id == advertisement_id,
            RouteAdvertisement.cooperative_id == cooperative_id,
        )
    ).unique().first()
    if advertisement is None:
        raise AdvertisementNotFoundError
    payment = advertisement.payment
    if (
        advertisement.status != AdvertisementStatus.PENDING
        or payment.status == AdvertisingPaymentStatus.APPROVED
    ):
        raise AdvertisementPaymentConflictError

    attempted_at = _now()
    payment.amount = advertisement.total_amount
    payment.method = AdvertisingPaymentMethod.CARD
    payment.status = AdvertisingPaymentStatus.PENDING
    payment.attempted_at = attempted_at
    payment.approved_at = None
    attempt = RouteAdvertisementPaymentAttempt(
        amount=advertisement.total_amount,
        method=AdvertisingPaymentMethod.CARD,
        status=AdvertisingPaymentStatus.PENDING,
        attempted_at=attempted_at,
    )
    payment.attempts.append(attempt)

    if not validate_simulated_mastercard(card_number, expiry_date, security_code):
        payment.status = AdvertisingPaymentStatus.REJECTED
        attempt.status = AdvertisingPaymentStatus.REJECTED
        db.commit()
        raise InvalidSimulatedPaymentError

    if _slot_summary(db, cooperative_id, attempted_at)["available_slots"] <= 0:
        payment.status = AdvertisingPaymentStatus.REJECTED
        attempt.status = AdvertisingPaymentStatus.REJECTED
        db.commit()
        raise AdvertisementLimitReachedError

    payment.status = AdvertisingPaymentStatus.APPROVED
    payment.approved_at = attempted_at
    advertisement.starts_at = attempted_at
    advertisement.expires_at = attempted_at + timedelta(
        days=advertisement.duration_days
    )
    advertisement.status = AdvertisementStatus.ACTIVE
    attempt.status = AdvertisingPaymentStatus.APPROVED
    attempt.approved_at = attempted_at
    db.commit()
    return get_advertisement(db, cooperative_id, advertisement_id)


def list_advertisements(db: Session, cooperative_id: int) -> list[dict]:
    expire_advertisements(db)
    advertisements = db.scalars(
        _advertisement_query()
        .where(RouteAdvertisement.cooperative_id == cooperative_id)
        .order_by(RouteAdvertisement.created_at.desc(), RouteAdvertisement.id.desc())
    ).unique().all()
    return [_advertisement_read(advertisement) for advertisement in advertisements]


def get_advertisement(
    db: Session,
    cooperative_id: int,
    advertisement_id: int,
) -> dict:
    expire_advertisements(db)
    advertisement = db.scalars(
        _advertisement_query().where(
            RouteAdvertisement.id == advertisement_id,
            RouteAdvertisement.cooperative_id == cooperative_id,
        )
    ).unique().first()
    if advertisement is None:
        raise AdvertisementNotFoundError
    return _advertisement_read(advertisement)


def _rotate_advertisements(
    advertisements: list[RouteAdvertisement],
    now: datetime,
) -> list[RouteAdvertisement]:
    grouped: dict[int, deque[RouteAdvertisement]] = {}
    for advertisement in sorted(
        advertisements,
        key=lambda item: (item.cooperative_id, item.id),
    ):
        grouped.setdefault(advertisement.cooperative_id, deque()).append(advertisement)

    fairly_ordered: list[RouteAdvertisement] = []
    cooperative_ids = sorted(grouped)
    while any(grouped.values()):
        for cooperative_id in cooperative_ids:
            if grouped[cooperative_id]:
                fairly_ordered.append(grouped[cooperative_id].popleft())

    if len(fairly_ordered) < 2:
        return fairly_ordered
    interval = int(now.timestamp()) // ADVERTISING_ROTATION_INTERVAL_SECONDS
    offset = interval % len(fairly_ordered)
    return fairly_ordered[offset:] + fairly_ordered[:offset]


def active_advertisements(
    db: Session,
    now: datetime | None = None,
) -> list[dict]:
    now = now or _now()
    expire_advertisements(db, now)
    available_route_ids = set(_available_trip_counts(db, cooperative_id=None))
    if not available_route_ids:
        return []

    advertisements = db.scalars(
        _advertisement_query()
        .join(RouteAdvertisement.route)
        .join(RouteAdvertisement.cooperative)
        .join(RouteAdvertisement.payment)
        .where(
            RouteAdvertisement.status == AdvertisementStatus.ACTIVE,
            RouteAdvertisementPayment.status == AdvertisingPaymentStatus.APPROVED,
            RouteAdvertisement.starts_at <= now,
            RouteAdvertisement.expires_at > now,
            RouteAdvertisement.route_id.in_(available_route_ids),
            Route.is_active.is_(True),
            Cooperative.is_active.is_(True),
        )
        .order_by(RouteAdvertisement.cooperative_id, RouteAdvertisement.id)
    ).unique().all()
    advertisements = _rotate_advertisements(advertisements, now)
    return [
        {
            "id": advertisement.id,
            "cooperative_id": advertisement.cooperative_id,
            "cooperative_name": advertisement.cooperative.name,
            "cooperative_logo_url": advertisement.cooperative.logo_url,
            "route_id": advertisement.route_id,
            "route": {
                "id": advertisement.route.id,
                "origin_city": advertisement.route.origin_city.name,
                "destination_city": advertisement.route.destination_city.name,
            },
            "starts_at": _as_utc(advertisement.starts_at),
            "expires_at": _as_utc(advertisement.expires_at),
        }
        for advertisement in advertisements
    ]


def approve_advertisement_payment(
    db: Session,
    cooperative_id: int,
    advertisement_id: int,
    approved_at: datetime | None = None,
) -> dict:
    """Activa una publicidad al aprobar su pago desde el flujo de pagos."""
    expire_advertisements(db)
    _lock_cooperative_assignment(db, cooperative_id)
    advertisement = db.scalars(
        _advertisement_query().where(
            RouteAdvertisement.id == advertisement_id,
            RouteAdvertisement.cooperative_id == cooperative_id,
        )
    ).unique().first()
    if advertisement is None:
        raise AdvertisementNotFoundError
    if (
        advertisement.status != AdvertisementStatus.PENDING
        or advertisement.payment.status != AdvertisingPaymentStatus.PENDING
    ):
        raise AdvertisementPaymentConflictError

    start = approved_at or _now()
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    else:
        start = start.astimezone(timezone.utc)
    if _slot_summary(db, cooperative_id, start)["available_slots"] <= 0:
        db.rollback()
        raise AdvertisementLimitReachedError
    advertisement.payment.status = AdvertisingPaymentStatus.APPROVED
    advertisement.payment.approved_at = start
    advertisement.starts_at = start
    advertisement.expires_at = start + timedelta(days=advertisement.duration_days)
    advertisement.status = AdvertisementStatus.ACTIVE
    advertisement.payment.attempts.append(
        RouteAdvertisementPaymentAttempt(
            amount=advertisement.total_amount,
            method=advertisement.payment.method,
            status=AdvertisingPaymentStatus.APPROVED,
            attempted_at=_as_utc(advertisement.payment.attempted_at) or start,
            approved_at=start,
        )
    )
    db.commit()
    return get_advertisement(db, cooperative_id, advertisement_id)


def reject_advertisement_payment(
    db: Session,
    cooperative_id: int,
    advertisement_id: int,
) -> dict:
    """Registra un rechazo sin activar la publicidad."""
    advertisement = db.scalars(
        _advertisement_query().where(
            RouteAdvertisement.id == advertisement_id,
            RouteAdvertisement.cooperative_id == cooperative_id,
        )
    ).unique().first()
    if advertisement is None:
        raise AdvertisementNotFoundError
    if (
        advertisement.status != AdvertisementStatus.PENDING
        or advertisement.payment.status != AdvertisingPaymentStatus.PENDING
    ):
        raise AdvertisementPaymentConflictError

    advertisement.payment.status = AdvertisingPaymentStatus.REJECTED
    advertisement.payment.attempts.append(
        RouteAdvertisementPaymentAttempt(
            amount=advertisement.total_amount,
            method=advertisement.payment.method,
            status=AdvertisingPaymentStatus.REJECTED,
            attempted_at=_as_utc(advertisement.payment.attempted_at) or _now(),
        )
    )
    db.commit()
    return get_advertisement(db, cooperative_id, advertisement_id)
