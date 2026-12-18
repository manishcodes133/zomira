import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.users.models import User

# Indian mobile numbers are 10 digits; allow an optional +91 / country code prefix.
PhoneNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{10,15}$")]


class UserProfile(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    roles: list[str]
    permissions: list[str]
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserProfile":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            roles=user.role_names,
            permissions=sorted(user.permission_codes),
            created_at=user.created_at,
        )


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    # Explicit null clears the phone number; omitting the field leaves it unchanged.
    phone: PhoneNumber | None = None
