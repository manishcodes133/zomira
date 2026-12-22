import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

VehicleTypeValue = Literal["bicycle", "scooter", "motorcycle", "car"]


class PartnerRegisterIn(BaseModel):
    vehicle_type: VehicleTypeValue
    vehicle_number: str | None = Field(default=None, max_length=20)
    city: str = Field(min_length=2, max_length=80)


class AvailabilityIn(BaseModel):
    online: bool


class LocationIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class CashCollectionIn(BaseModel):
    # Required for cash-on-delivery orders; ignored for orders already paid online.
    cash_collected: bool = False


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class ReviewReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PartnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    availability: str
    vehicle_type: str
    vehicle_number: str | None
    city: str
    review_note: str | None
    last_location_at: datetime | None
    created_at: datetime


class PartnerReviewOut(PartnerOut):
    full_name: str
    email: str
    phone: str | None
    reviewed_at: datetime | None


class OfferOut(BaseModel):
    id: uuid.UUID
    delivery_id: uuid.UUID
    restaurant_name: str
    restaurant_city: str
    distance_km: Decimal | None
    cod_amount: Decimal | None
    offered_at: datetime
    expires_at: datetime


class StatusEventOut(BaseModel):
    from_status: str | None
    to_status: str
    actor: str
    note: str | None
    created_at: datetime


class AddressOut(BaseModel):
    name: str
    line1: str
    line2: str | None
    landmark: str | None
    city: str
    postal_code: str


class DeliveryOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    order_number: str
    status: str
    restaurant_name: str
    restaurant_address: AddressOut
    # Customer details are shown only once the partner holds the delivery and it is not yet delivered.
    customer: AddressOut | None
    customer_phone: str | None
    total: Decimal
    payment_method: str
    cod_amount: Decimal | None
    cod_collected_at: datetime | None
    ready_at: datetime
    assigned_at: datetime | None
    picked_up_at: datetime | None
    delivered_at: datetime | None
    history: list[StatusEventOut] = []


class StatsOut(BaseModel):
    delivered_total: int
    delivered_today: int
    cod_collected_total: Decimal
    open_deliveries: int
    pending_offers: int
