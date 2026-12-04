import enum
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Numeric,
    Text,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.modules.buses.models import BusGroup, SeatType
from app.shared.base_model import BaseModel, str_enum
from app.shared.tenant_model import TenantModel


class RouteType(enum.StrEnum):
    DIRECT = "direct"  # Solo se compra desde la ciudad de origen
    WITH_STOPS = "with_stops"  # Se puede comprar entre paradas intermedias


class City(BaseModel):
    """Ubicación geográfica compartida por todas las cooperativas."""

    __tablename__ = "cities"
    __table_args__ = (
        UniqueConstraint("name", "province", "canton", name="uq_cities_name_province_canton"),
    )

    name: Mapped[str] = mapped_column(String(100))
    province: Mapped[str] = mapped_column(String(100))
    canton: Mapped[str] = mapped_column(
        String(100), default="", server_default="", nullable=False
    )
    is_catalogued: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )


class Route(TenantModel):
    """Recorrido entre dos ciudades, directo o con paradas intermedias."""

    __tablename__ = "routes"
    __table_args__ = (Index("idx_routes_bus_group_id", "bus_group_id"),)

    origin_city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    destination_city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    route_type: Mapped[RouteType] = mapped_column(str_enum(RouteType))
    duration_minutes: Mapped[int | None]
    total_distance_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool] = mapped_column(default=True)
    bus_group_id: Mapped[int | None] = mapped_column(
        ForeignKey("bus_groups.id", ondelete="RESTRICT"), nullable=True
    )

    origin_city: Mapped[City] = relationship(foreign_keys=[origin_city_id])
    destination_city: Mapped[City] = relationship(foreign_keys=[destination_city_id])
    bus_group: Mapped["BusGroup | None"] = relationship()
    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", order_by="RouteStop.stop_order"
    )
    fares: Mapped[list["Fare"]] = relationship(back_populates="route", cascade="all, delete-orphan")


class RouteStop(BaseModel):
    """Parada intermedia de una ruta con paradas, por ejemplo Latacunga en Quito - Loja."""

    __tablename__ = "route_stops"
    __table_args__ = (UniqueConstraint("route_id", "stop_order"),)

    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    stop_order: Mapped[int]
    # Minutos desde la salida, para mostrar la hora de cada parada en la hoja de ruta
    minutes_from_origin: Mapped[int | None]
    distance_from_origin_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    route: Mapped[Route] = relationship(back_populates="stops")
    city: Mapped[City] = relationship()


class Fare(BaseModel):
    """Precio de un tramo de la ruta según el tipo de asiento (base: tarifas de la ANT)."""

    __tablename__ = "fares"
    __table_args__ = (
        UniqueConstraint("route_id", "origin_city_id", "destination_city_id", "seat_type"),
    )

    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"))
    origin_city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    destination_city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="RESTRICT"))
    seat_type: Mapped[SeatType] = mapped_column(str_enum(SeatType))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    route: Mapped[Route] = relationship(back_populates="fares")


class RouteSegmentGeometry(BaseModel):
    """Trazo por carretera entre dos puntos, guardado para no consultarlo cada vez."""

    __tablename__ = "route_segment_geometries"

    # "lat,lng;lat,lng" del inicio y el fin, redondeados a 4 decimales
    key: Mapped[str] = mapped_column(String(80), unique=True)
    # JSON con la lista de pares [latitud, longitud]
    path: Mapped[str] = mapped_column(Text)
