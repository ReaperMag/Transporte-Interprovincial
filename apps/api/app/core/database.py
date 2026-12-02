from collections.abc import Generator
from importlib import import_module
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, make_url, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import API_ROOT, settings
from app.core.schema_lock import schema_initialization_lock
from app.shared.base_model import Base

# Módulos que definen entidades. Al importarlos, sus tablas se registran en Base.metadata.
MODEL_MODULES = (
    "app.modules.roles_permissions.models",
    "app.modules.cooperatives.models",
    "app.modules.accounts.models",
    "app.modules.auth.models",
    "app.modules.staff.models",
    "app.modules.passengers.models",
    "app.modules.buses.models",
    "app.modules.vehicle_catalog.models",
    "app.modules.routes.models",
    "app.modules.schedules.models",
    "app.modules.trips.models",
    "app.modules.reservations.models",
    "app.modules.sales.models",
    "app.modules.tickets.models",
    "app.modules.notifications.models",
    "app.modules.login_attempts.models",
    "app.modules.advertising.models",
)

_is_sqlite = settings.database_url.startswith("sqlite")

_database_url = make_url(settings.database_url)
if (
    _database_url.drivername.startswith("sqlite")
    and _database_url.database not in (None, "", ":memory:")
):
    _database_path = Path(_database_url.database)
    if not _database_path.is_absolute():
        _database_path = (API_ROOT / _database_path).resolve()
        _database_url = _database_url.set(database=str(_database_path))

engine = create_engine(
    _database_url,
    echo=settings.database_echo,
    # SQLite no permite por defecto usar la conexión desde varios hilos (FastAPI sí lo hace).
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


if _is_sqlite:

    @event.listens_for(Engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        # SQLite ignora las claves foráneas si no se activan en cada conexión.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()



def import_models() -> None:
    for module in MODEL_MODULES:
        import_module(module)


def create_schema_tables(db_engine: Engine = engine) -> None:
    import_models()
    with schema_initialization_lock(db_engine) as connection:
        Base.metadata.create_all(bind=connection)


def ensure_bus_catalog_columns(db_engine: Engine) -> None:
    """Issue #63: agrega referencias sin eliminar buses existentes."""

    bus_columns = {
        column["name"]
        for column in inspect(db_engine).get_columns("buses")
    }

    catalog_references = {
        "chassis_brand_id": (
            "INTEGER REFERENCES chassis_brands(id) ON DELETE SET NULL"
        ),
        "bodywork_brand_id": (
            "INTEGER REFERENCES bodywork_brands(id) ON DELETE SET NULL"
        ),
    }

    with db_engine.begin() as connection:
        for column, definition in catalog_references.items():
            if column not in bus_columns:
                connection.execute(
                    text(f"ALTER TABLE buses ADD COLUMN {column} {definition}")
                )


def init_db() -> None:
    """Crea las tablas que aún no existen y aplica cambios aditivos de esquema."""
    create_schema_tables(engine)
    route_columns = {
        column["name"] for column in inspect(engine).get_columns("routes")
    }
    if "total_distance_km" not in route_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE routes "
                    "ADD COLUMN total_distance_km NUMERIC(10, 2)"
                )
            )
    route_stop_columns = {
        column["name"] for column in inspect(engine).get_columns("route_stops")
    }
    if "distance_from_origin_km" not in route_stop_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE route_stops "
                    "ADD COLUMN distance_from_origin_km NUMERIC(10, 2)"
                )
            )
    trip_stop_columns = {
        column["name"] for column in inspect(engine).get_columns("trip_stops")
    }
    stop_boarding_columns = {
        "boarding_started_at": "DATETIME",
        "boarding_started_by_id": "INTEGER",
        "boarding_finished_at": "DATETIME",
        "boarding_finished_by_id": "INTEGER",
    }
    with engine.begin() as connection:
        for column_name, column_type in stop_boarding_columns.items():
            if column_name not in trip_stop_columns:
                connection.execute(
                    text(f"ALTER TABLE trip_stops ADD COLUMN {column_name} {column_type}")
                )
    from app.modules.advertising.schema import ensure_cooperative_advertising_assignments

    ensure_cooperative_advertising_assignments(engine)
    # Issue #66: guardar la plantilla usada por cada viaje, independiente
    # de posibles cambios posteriores en el bus. Migración aditiva.
    trip_columns = {column["name"] for column in inspect(engine).get_columns("trips")}
    if "template_id" not in trip_columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE trips ADD COLUMN template_id INTEGER "
                "REFERENCES bus_templates(id) ON DELETE RESTRICT"
            ))
    # Para los viajes ya existentes, se asigna el plano actual del bus como
    # mejor referencia histórica disponible. No se borran registros.
    with engine.begin() as connection:
        connection.execute(text(
            "UPDATE trips SET template_id = "
            "(SELECT buses.template_id FROM buses WHERE buses.id = trips.bus_id) "
            "WHERE template_id IS NULL"
        ))

    catalog_columns = {
        "chassis_brands": ("image_url", "origin_country"),
        "bodywork_brands": ("image_url", "location"),
    }
    for table_name, additive_columns in catalog_columns.items():
        columns = {column["name"] for column in inspect(engine).get_columns(table_name)}
        with engine.begin() as connection:
            for column_name in additive_columns:
                if column_name not in columns:
                    definition = "VARCHAR(100)" if column_name == "origin_country" else "VARCHAR(150)" if column_name == "location" else "VARCHAR(500)"
                    connection.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")
                    )
    # Issue #63: referencias a catálogos globales.
    ensure_bus_catalog_columns(engine)

    # Catálogo geográfico incorporado desde develop.
    from app.modules.routes.geographic_schema import ensure_geographic_schema

    ensure_geographic_schema(engine)

    # Issue #54: relación opcional entre asientos y catálogo.
    seat_columns = {
        column["name"] for column in inspect(engine).get_columns("template_seats")
    }

    if "seat_type_id" not in seat_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE template_seats "
                    "ADD COLUMN seat_type_id INTEGER "
                    "REFERENCES cooperative_seat_types(id) "
                    "ON DELETE RESTRICT"
                )
            )

    from app.modules.buses.group_schema import ensure_bus_group_name_index

    ensure_bus_group_name_index(engine)


    # Restaurar el campo de buses de descanso de cada grupo.
    # La migración es aditiva y conserva los grupos existentes.
    group_columns = {
        column["name"]
        for column in inspect(engine).get_columns("bus_groups")
    }

    if "rest_buses_count" not in group_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE bus_groups "
                    "ADD COLUMN rest_buses_count "
                    "INTEGER NOT NULL DEFAULT 1"
                )
            )


    frequency_columns = {
        column["name"] for column in inspect(engine).get_columns("frequencies")
    }

    if "bus_group_id" not in frequency_columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE frequencies ADD COLUMN bus_group_id INTEGER")
            )
    bus_columns = {
        column["name"] for column in inspect(engine).get_columns("buses")
    }
    additive_bus_columns = {
        "brand": "VARCHAR(50)",
        "model": "VARCHAR(50)",
        "passenger_capacity": "INTEGER",
        "floors": "INTEGER NOT NULL DEFAULT 2",
        "origin": "VARCHAR(30)",
        "status": "VARCHAR(30) NOT NULL DEFAULT 'operativo'",
    }
    with engine.begin() as connection:
        for column, definition in additive_bus_columns.items():
            if column not in bus_columns:
                connection.execute(
                    text(f"ALTER TABLE buses ADD COLUMN {column} {definition}")
                )
    columns = {
        column["name"] for column in inspect(engine).get_columns("cooperatives")
    }
    if "description" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE cooperatives ADD COLUMN description VARCHAR(1000)")
            )
    # Issue #70: tiempo máximo para revisar el comprobante de pago.
    if "payment_review_timeout_minutes" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE cooperatives ADD COLUMN payment_review_timeout_minutes "
                    "INTEGER NOT NULL DEFAULT 30"
                )
            )
    # Issue #74: abordaje del viaje y boletos rechazados por categoría.
    trip_columns = {column["name"] for column in inspect(engine).get_columns("trips")}
    with engine.begin() as connection:
        if "boarding_started_at" not in trip_columns:
            connection.execute(
                text("ALTER TABLE trips ADD COLUMN boarding_started_at DATETIME")
            )
        if "boarding_started_by_id" not in trip_columns:
            connection.execute(
                text(
                    "ALTER TABLE trips ADD COLUMN boarding_started_by_id INTEGER "
                    "REFERENCES staff(id) ON DELETE SET NULL"
                )
            )
        if "current_stop_index" not in trip_columns:
            connection.execute(
                text("ALTER TABLE trips ADD COLUMN current_stop_index INTEGER NOT NULL DEFAULT 0")
            )
    ticket_columns = {column["name"] for column in inspect(engine).get_columns("tickets")}
    if "rejection_reason" not in ticket_columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE tickets ADD COLUMN rejection_reason VARCHAR(255)")
            )
    # Issue #70: hora límite de revisión del comprobante y aviso a oficinistas.
    reservation_columns = {
        column["name"] for column in inspect(engine).get_columns("reservations")
    }
    with engine.begin() as connection:
        for column_name in ("review_expires_at", "review_alert_sent_at"):
            if column_name not in reservation_columns:
                connection.execute(
                    text(f"ALTER TABLE reservations ADD COLUMN {column_name} DATETIME")
                )
    account_columns = {
        column["name"] for column in inspect(engine).get_columns("accounts")
    }
    if "is_email_verified" not in account_columns:
        # DEFAULT 1 deja verificadas todas las cuentas que ya existen
        # (administrador, cooperativas y pasajeros), así nadie pierde el acceso.
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE accounts ADD COLUMN is_email_verified "
                    "BOOLEAN NOT NULL DEFAULT 1"
                )
            )
    if "pending_passenger_id" not in account_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE accounts ADD COLUMN pending_passenger_id INTEGER "
                    "REFERENCES passengers(id) ON DELETE SET NULL"
                )
            )
    # Issue #83: el personal del bus ya no se divide en conductor y controlador.
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE staff SET position = 'bus_staff' "
                "WHERE position IN ('driver', 'controller')"
            )
        )

    from app.modules.trips.itinerary import ensure_trip_itinerary_schema

    ensure_trip_itinerary_schema(engine)


def reset_db() -> None:
    """Borra todas las tablas y las vuelve a crear. Se pierden todos los datos."""
    import_models()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependencia de FastAPI: entrega una sesión y la cierra al terminar la petición."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
