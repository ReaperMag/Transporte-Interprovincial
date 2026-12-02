from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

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


class SimulatedCardPayment(AdvertisingSchema):
    card_number: SecretStr = Field(repr=False)
    expiry_date: SecretStr = Field(repr=False)
    security_code: SecretStr = Field(repr=False)

    @model_validator(mode="before")
    @classmethod
    def mask_payment_fields(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        masked = dict(values)
        for field in ("card_number", "expiry_date", "security_code"):
            if field in masked and not isinstance(masked[field], SecretStr):
                masked[field] = SecretStr(str(masked[field]))
        return masked


class AdvertisingDailyRate(AdvertisingSchema):
    daily_rate: Decimal
    currency: str = "USD"


class AdvertisingSlotLimit(AdvertisingSchema):
    assigned_slots: int
    occupied_slots: int
    available_slots: int


class AdvertisingAssignmentUpdate(AdvertisingSchema):
    assigned_slots: int = Field(strict=True, ge=0)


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
    payment_history: list[AdvertisingPaymentRead] = Field(default_factory=list)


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


class AdvertisingAdminItem(AdvertisingSchema):
    id: int
    cooperative_id: int
    cooperative_name: str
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
    payment_history: list[AdvertisingPaymentRead] = Field(default_factory=list)


class AdvertisingAdminSummary(AdvertisingSchema):
    active_advertisements: int
    expired_advertisements: int
    approved_payments: int
    rejected_payments: int


class AdvertisingCooperativeOption(AdvertisingSchema):
    id: int
    name: str


class AdvertisingAdminAssignment(AdvertisingSchema):
    id: int | None
    cooperative_id: int
    cooperative_name: str
    assigned_slots: int
    occupied_slots: int
    available_slots: int
    created_at: datetime | None
    updated_at: datetime | None
    updated_by_email: str | None


class AdvertisingAdminOverview(AdvertisingSchema):
    items: list[AdvertisingAdminItem]
    summary: AdvertisingAdminSummary
    assignments: list[AdvertisingAdminAssignment]
    cooperatives: list[AdvertisingCooperativeOption]
