import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.modules.cooperatives.models import Cooperative
from app.modules.routes.models import Route
from app.shared.base_model import BaseModel, str_enum
from app.shared.tenant_model import TenantModel

if TYPE_CHECKING:
    from app.modules.accounts.models import Account


class AdvertisementStatus(enum.StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    EXPIRED = "expired"


class AdvertisingPaymentMethod(enum.StrEnum):
    CARD = "card"
    CASH = "cash"
    DEPOSIT = "deposit"
    TRANSFER = "transfer"


class AdvertisingPaymentStatus(enum.StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RouteAdvertisement(TenantModel):
    """Una contratación publicitaria individual para una ruta de la cooperativa."""

    __tablename__ = "route_advertisements"
    __table_args__ = (
        CheckConstraint("duration_days > 0", name="ck_route_ads_positive_duration"),
        CheckConstraint("daily_rate > 0", name="ck_route_ads_positive_daily_rate"),
        CheckConstraint("total_amount > 0", name="ck_route_ads_positive_total"),
        CheckConstraint(
            "(starts_at IS NULL AND expires_at IS NULL) OR "
            "(starts_at IS NOT NULL AND expires_at > starts_at)",
            name="ck_route_ads_valid_period",
        ),
        CheckConstraint(
            "status != 'active' OR (starts_at IS NOT NULL AND expires_at IS NOT NULL)",
            name="ck_route_ads_active_period",
        ),
        Index(
            "uq_route_ads_open_route",
            "route_id",
            unique=True,
            sqlite_where=text("status IN ('pending', 'active')"),
            postgresql_where=text("status IN ('pending', 'active')"),
        ),
    )

    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="RESTRICT"), index=True
    )
    duration_days: Mapped[int]
    daily_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[AdvertisementStatus] = mapped_column(
        str_enum(AdvertisementStatus), default=AdvertisementStatus.PENDING, index=True
    )

    cooperative: Mapped[Cooperative] = relationship()
    route: Mapped[Route] = relationship()
    payment: Mapped["RouteAdvertisementPayment"] = relationship(
        back_populates="advertisement",
        cascade="all, delete-orphan",
        uselist=False,
    )


class RouteAdvertisementPayment(BaseModel):
    """Registro de pago publicitario; no almacena datos de tarjetas."""

    __tablename__ = "route_advertisement_payments"
    __table_args__ = (
        UniqueConstraint("advertisement_id", name="uq_advertising_payments_advertisement"),
        CheckConstraint("amount > 0", name="ck_advertising_payments_positive_amount"),
    )

    advertisement_id: Mapped[int] = mapped_column(
        ForeignKey("route_advertisements.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    method: Mapped[AdvertisingPaymentMethod] = mapped_column(str_enum(AdvertisingPaymentMethod))
    transaction_reference: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[AdvertisingPaymentStatus] = mapped_column(
        str_enum(AdvertisingPaymentStatus), default=AdvertisingPaymentStatus.PENDING
    )
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    advertisement: Mapped[RouteAdvertisement] = relationship(back_populates="payment")
    attempts: Mapped[list["RouteAdvertisementPaymentAttempt"]] = relationship(
        back_populates="payment",
        cascade="all, delete-orphan",
        order_by="RouteAdvertisementPaymentAttempt.attempted_at",
    )


class RouteAdvertisementPaymentAttempt(BaseModel):
    """Historial de intentos sin conservar datos de la tarjeta simulada."""

    __tablename__ = "route_advertisement_payment_attempts"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_advertising_attempts_positive_amount"),
    )

    payment_id: Mapped[int] = mapped_column(
        ForeignKey("route_advertisement_payments.id", ondelete="CASCADE"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    method: Mapped[AdvertisingPaymentMethod] = mapped_column(str_enum(AdvertisingPaymentMethod))
    transaction_reference: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[AdvertisingPaymentStatus] = mapped_column(str_enum(AdvertisingPaymentStatus))
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    payment: Mapped[RouteAdvertisementPayment] = relationship(back_populates="attempts")


class CooperativeAdvertisingAssignment(BaseModel):
    """Espacios publicitarios asignados individualmente a una cooperativa."""

    __tablename__ = "cooperative_advertising_assignments"
    __table_args__ = (
        CheckConstraint(
            "assigned_slots >= 0",
            name="ck_cooperative_advertising_slots_nonnegative",
        ),
        UniqueConstraint(
            "cooperative_id",
            name="uq_cooperative_advertising_assignment_cooperative",
        ),
    )

    cooperative_id: Mapped[int] = mapped_column(
        ForeignKey("cooperatives.id", ondelete="CASCADE"), index=True
    )
    assigned_slots: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    updated_by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )

    cooperative: Mapped[Cooperative] = relationship()
    updated_by: Mapped["Account | None"] = relationship(
        "Account",
        foreign_keys=[updated_by_account_id],
    )
