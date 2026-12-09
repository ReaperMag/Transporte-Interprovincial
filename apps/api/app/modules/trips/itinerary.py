from datetime import UTC, datetime

from sqlalchemy import DateTime, inspect, select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, selectinload

from app.core.schema_lock import schema_initialization_lock
from app.modules.reservations.service import get_route_city_order
from app.modules.routes.models import Route
from app.modules.schedules.models import Frequency
from app.modules.trips.models import Trip, TripStop


def snapshot_trip_stops(db: Session, trip: Trip) -> list[TripStop]:
    """Persist the intermediate itinerary once so later route edits cannot rewrite history."""
    existing_stops = list(
        db.scalars(
            select(TripStop)
            .where(TripStop.trip_id == trip.id)
            .order_by(TripStop.stop_order)
        ).all()
    )
    if trip.itinerary_snapshot_at is not None:
        return existing_stops

    route = trip.frequency.route
    intermediate_city_ids = get_route_city_order(route)[1:-1]
    existing_orders = {stop.stop_order for stop in existing_stops}
    new_stops = []
    for order, city_id in enumerate(intermediate_city_ids, start=1):
        if order not in existing_orders:
            stop = TripStop(trip_id=trip.id, city_id=city_id, stop_order=order)
            db.add(stop)
            new_stops.append(stop)
    trip.itinerary_snapshot_at = datetime.now(UTC)
    return sorted([*existing_stops, *new_stops], key=lambda stop: stop.stop_order)


def _ensure_snapshot_column(connection: Connection) -> None:
    columns = {column["name"] for column in inspect(connection).get_columns("trips")}
    if "itinerary_snapshot_at" not in columns:
        datetime_type = DateTime(timezone=True).compile(dialect=connection.dialect)
        connection.execute(
            text(f"ALTER TABLE trips ADD COLUMN itinerary_snapshot_at {datetime_type}")
        )


def _backfill_trip_itineraries(connection: Connection) -> None:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
        trips = db.scalars(
            select(Trip)
            .where(Trip.itinerary_snapshot_at.is_(None))
            .options(
                selectinload(Trip.frequency)
                .selectinload(Frequency.route)
                .selectinload(Route.stops)
            )
            .order_by(Trip.id)
        ).all()
        for trip in trips:
            snapshot_trip_stops(db, trip)
        db.commit()


def ensure_trip_itinerary_schema(db_engine: Engine) -> None:
    """Add the snapshot marker and backfill under a process-wide schema lock."""
    with schema_initialization_lock(db_engine) as connection:
        _ensure_snapshot_column(connection)
        _backfill_trip_itineraries(connection)
