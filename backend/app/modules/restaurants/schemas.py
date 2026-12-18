import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.modules.restaurants.models import Restaurant
from app.modules.users.schemas import PhoneNumber

PostalCode = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{5}$")]  # Indian PIN code
FssaiNumber = Annotated[str, StringConstraints(pattern=r"^[0-9]{14}$")]  # Food licence number
GstNumber = Annotated[str, StringConstraints(pattern=r"^[0-9A-Z]{15}$")]  # GSTIN

_REQUIRED_ON_UPDATE = ("name", "phone", "address_line1", "city", "state", "postal_code")


class RestaurantFields(BaseModel):
    """Editable restaurant details. Shared by create (all optional here) and update (partial)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    phone: PhoneNumber | None = None
    email: EmailStr | None = None
    address_line1: str | None = Field(default=None, min_length=5, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    postal_code: PostalCode | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    fssai_license_number: FssaiNumber | None = None
    gst_number: GstNumber | None = None
    price_category: int | None = Field(default=None, ge=1, le=4)
    avg_prep_time_minutes: int | None = Field(default=None, ge=5, le=180)
    min_order_amount: Decimal | None = Field(default=None, ge=0, le=10000, max_digits=10, decimal_places=2)


class RestaurantCreate(RestaurantFields):
    """Creation requires the core identity and address. Everything else can be filled in later."""

    name: str = Field(min_length=2, max_length=120)
    phone: PhoneNumber
    address_line1: str = Field(min_length=5, max_length=200)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: PostalCode
    price_category: int = Field(default=2, ge=1, le=4)
    avg_prep_time_minutes: int = Field(default=30, ge=5, le=180)
    min_order_amount: Decimal = Field(default=Decimal("0"), ge=0, le=10000, max_digits=10, decimal_places=2)

    @model_validator(mode="after")
    def _coordinates_come_together(self) -> "RestaurantCreate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude, or neither.")
        return self


class RestaurantUpdate(RestaurantFields):
    """Partial update. Fields that are omitted stay unchanged. Required fields cannot be set to null."""

    @model_validator(mode="after")
    def _required_fields_not_null(self) -> "RestaurantUpdate":
        sent = self.model_fields_set
        for field in _REQUIRED_ON_UPDATE:
            if field in sent and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty.")
        return self


class CatalogRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str


class OperatingHours(BaseModel):
    """Opening hours for one weekday. Times are local to the restaurant (IST for all current locations)."""

    model_config = ConfigDict(from_attributes=True)

    day_of_week: int = Field(ge=0, le=6, description="0 = Monday")
    is_closed: bool = False
    opens_at: time | None = None
    closes_at: time | None = None

    @model_validator(mode="after")
    def _valid_window(self) -> "OperatingHours":
        if self.is_closed:
            if self.opens_at is not None or self.closes_at is not None:
                raise ValueError("Closed days must not have opening times.")
        else:
            if self.opens_at is None or self.closes_at is None:
                raise ValueError("Open days need both opening and closing times.")
            if self.closes_at <= self.opens_at:
                raise ValueError("Closing time must be after opening time (overnight hours are not supported yet).")
        return self


class OperatingHoursReplace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: list[OperatingHours] = Field(min_length=7, max_length=7)

    @model_validator(mode="after")
    def _one_entry_per_day(self) -> "OperatingHoursReplace":
        if sorted(entry.day_of_week for entry in self.days) != list(range(7)):
            raise ValueError("Provide exactly one entry for each day of the week (0 to 6).")
        return self


class CatalogSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[uuid.UUID] = Field(max_length=20)

    @model_validator(mode="after")
    def _unique(self) -> "CatalogSelection":
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("Each category or cuisine may only be selected once.")
        return self


class AvailabilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_accepting_orders: bool


class RestaurantResponse(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str | None
    phone: str
    email: str | None
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    postal_code: str
    latitude: float | None
    longitude: float | None
    fssai_license_number: str | None
    gst_number: str | None
    price_category: int
    avg_prep_time_minutes: int
    min_order_amount: Decimal
    currency: str
    status: str
    is_accepting_orders: bool
    rejection_reason: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    categories: list[CatalogRef]
    cuisines: list[CatalogRef]
    operating_hours: list[OperatingHours]
    my_role: Literal["owner", "manager", "staff", "admin"]

    @classmethod
    def from_restaurant(cls, restaurant: Restaurant, my_role: str) -> "RestaurantResponse":
        return cls(
            id=restaurant.id,
            slug=restaurant.slug,
            name=restaurant.name,
            description=restaurant.description,
            phone=restaurant.phone,
            email=restaurant.email,
            address_line1=restaurant.address_line1,
            address_line2=restaurant.address_line2,
            city=restaurant.city,
            state=restaurant.state,
            postal_code=restaurant.postal_code,
            latitude=float(restaurant.latitude) if restaurant.latitude is not None else None,
            longitude=float(restaurant.longitude) if restaurant.longitude is not None else None,
            fssai_license_number=restaurant.fssai_license_number,
            gst_number=restaurant.gst_number,
            price_category=restaurant.price_category,
            avg_prep_time_minutes=restaurant.avg_prep_time_minutes,
            min_order_amount=restaurant.min_order_amount,
            currency=restaurant.currency,
            status=restaurant.status,
            is_accepting_orders=restaurant.is_accepting_orders,
            rejection_reason=restaurant.rejection_reason,
            submitted_at=restaurant.submitted_at,
            reviewed_at=restaurant.reviewed_at,
            categories=[CatalogRef.model_validate(c) for c in sorted(restaurant.categories, key=lambda c: c.name)],
            cuisines=[CatalogRef.model_validate(c) for c in sorted(restaurant.cuisines, key=lambda c: c.name)],
            operating_hours=[
                OperatingHours.model_validate(h) for h in sorted(restaurant.operating_hours, key=lambda h: h.day_of_week)
            ],
            my_role=my_role,  # type: ignore[arg-type]
        )


class RejectRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    reason: str = Field(min_length=5, max_length=500)


class SuspendRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    reason: str = Field(min_length=5, max_length=500)
