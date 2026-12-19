import uuid

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from typing import Annotated

from app.modules.users.schemas import PhoneNumber

PostalCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{6}$")]

# Fields that must always have a value. A PATCH may change them but never clear them.
REQUIRED_FIELDS = ("recipient_name", "phone", "line1", "city", "state", "postal_code")


class AddressIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    label: str | None = Field(default=None, max_length=30)
    recipient_name: str = Field(min_length=2, max_length=120)
    phone: PhoneNumber
    line1: str = Field(min_length=5, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    landmark: str | None = Field(default=None, max_length=120)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    postal_code: PostalCode
    is_default: bool = False


class AddressPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    label: str | None = Field(default=None, max_length=30)
    recipient_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: PhoneNumber | None = None
    line1: str | None = Field(default=None, min_length=5, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    landmark: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, min_length=2, max_length=80)
    postal_code: PostalCode | None = None
    is_default: bool | None = None

    @model_validator(mode="after")
    def _required_fields_keep_a_value(self) -> "AddressPatch":
        provided = self.model_fields_set
        for name in REQUIRED_FIELDS:
            if name in provided and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be cleared.")
        return self


class AddressOut(BaseModel):
    id: uuid.UUID
    label: str | None
    recipient_name: str
    phone: str
    line1: str
    line2: str | None
    landmark: str | None
    city: str
    state: str
    postal_code: str
    is_default: bool

    model_config = ConfigDict(from_attributes=True)
