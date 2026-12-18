from enum import StrEnum


class RestaurantStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class Membership(StrEnum):
    """Relationship of a user to one restaurant. OWNER is derived from restaurants.owner_user_id."""

    OWNER = "owner"
    MANAGER = "manager"
    STAFF = "staff"
    ADMIN = "admin"  # platform administrator, read-only access


# Changing any of these on an approved restaurant sends it back for review (legal and identity details).
LEGAL_FIELDS = frozenset(
    {
        "name",
        "fssai_license_number",
        "gst_number",
        "address_line1",
        "address_line2",
        "city",
        "state",
        "postal_code",
    }
)
