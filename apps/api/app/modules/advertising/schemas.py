from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.advertising.models import (
    AdvertisementStatus,
    AdvertisingPaymentMethod,
    AdvertisingPaymentStatus,
)


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class AdvertisingSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


class AdvertisementCreate(AdvertisingSchema):
    route_id: int = Field(strict=True, gt=0)
    duration_days: int = Field(strict=True, gt=0)
    payment_method: AdvertisingPaymentMethod


class AdvertisingDailyRate(AdvertisingSchema):
    daily_rate: Decimal
    currency: str = "USD"


class AdvertisingSlotLimit(AdvertisingSchema):
    max_slots: int
    occupied_slots: int
    available_slots: int


class EligibleAdvertisingRoute(AdvertisingSchema):
    id: int
    origin_city: str
    destination_city: str
    available_trips: int


class AdvertisingRouteSummary(AdvertisingSchema):
    id: int
    origin_city: str
    destination_city: str


class AdvertisingPaymentRead(AdvertisingSchema):
    id: int
    amount: Decimal
    method: AdvertisingPaymentMethod
    transaction_reference: str | None
    status: AdvertisingPaymentStatus
    attempted_at: datetime
    approved_at: datetime | None


class AdvertisementRead(AdvertisingSchema):
    id: int
    cooperative_id: int
    route_id: int
    route: AdvertisingRouteSummary
    duration_days: int
    daily_rate: Decimal
    total_amount: Decimal
    created_at: datetime
    starts_at: datetime | None
    expires_at: datetime | None
    status: AdvertisementStatus
    payment: AdvertisingPaymentRead


class ActiveAdvertisementRead(AdvertisingSchema):
    id: int
    cooperative_id: int
    cooperative_name: str
    cooperative_logo_url: str | None
    route_id: int
    route: AdvertisingRouteSummary
    starts_at: datetime
    expires_at: datetime


class ExpiredAdvertisementsRead(AdvertisingSchema):
    expired_count: int
