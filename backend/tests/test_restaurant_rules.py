from datetime import time
from types import SimpleNamespace

import pydantic
import pytest

from app.modules.restaurants.constants import RestaurantStatus
from app.modules.restaurants.errors import InvalidStatusTransitionError
from app.modules.restaurants.schemas import OperatingHours, RestaurantCreate
from app.modules.restaurants.service import apply_transition, missing_for_submission
from app.shared.slugs import slugify, unique_suffix_slug


def test_open_day_needs_both_times_and_a_positive_window() -> None:
    OperatingHours(day_of_week=0, opens_at=time(10), closes_at=time(22))

    with pytest.raises(pydantic.ValidationError):
        OperatingHours(day_of_week=0, opens_at=time(10))
    with pytest.raises(pydantic.ValidationError):
        OperatingHours(day_of_week=0, opens_at=time(22), closes_at=time(10))


def test_closed_day_must_not_carry_times() -> None:
    OperatingHours(day_of_week=6, is_closed=True)

    with pytest.raises(pydantic.ValidationError):
        OperatingHours(day_of_week=6, is_closed=True, opens_at=time(10), closes_at=time(11))


def test_coordinates_must_be_given_together() -> None:
    base = {
        "name": "Spice Route",
        "phone": "9876543210",
        "address_line1": "12 MG Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "postal_code": "560001",
    }
    RestaurantCreate(**base, latitude=12.97, longitude=77.59)

    with pytest.raises(pydantic.ValidationError):
        RestaurantCreate(**base, latitude=12.97)


def test_slugify_produces_url_safe_text() -> None:
    assert slugify("  Biryani & Kebab House!! ") == "biryani-kebab-house"
    assert slugify("!!!") == "item"


def test_unique_suffix_keeps_the_readable_prefix() -> None:
    first, second = unique_suffix_slug("Spice Route"), unique_suffix_slug("Spice Route")

    assert first.startswith("spice-route-")
    assert first != second


def test_review_transitions_follow_the_state_machine() -> None:
    restaurant = SimpleNamespace(status=RestaurantStatus.DRAFT.value)

    apply_transition(restaurant, "submit")
    assert restaurant.status == "pending_approval"
    apply_transition(restaurant, "reject")
    assert restaurant.status == "rejected"
    apply_transition(restaurant, "submit")
    apply_transition(restaurant, "approve")
    assert restaurant.status == "approved"


def test_invalid_transitions_are_refused() -> None:
    draft = SimpleNamespace(status=RestaurantStatus.DRAFT.value)

    with pytest.raises(InvalidStatusTransitionError):
        apply_transition(draft, "approve")  # cannot approve without submission
    with pytest.raises(InvalidStatusTransitionError):
        apply_transition(SimpleNamespace(status="approved"), "submit")


def _complete_restaurant(**overrides):  # type: ignore[no-untyped-def]
    hours = [SimpleNamespace(day_of_week=day) for day in range(7)]
    base = dict(
        description="Family-run kitchen serving slow-cooked North Indian classics.",
        fssai_license_number="10015021000123",
        categories=[object()],
        cuisines=[object()],
        operating_hours=hours,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_complete_restaurant_has_nothing_missing() -> None:
    assert missing_for_submission(_complete_restaurant()) == []


def test_submission_checklist_lists_each_gap() -> None:
    incomplete = _complete_restaurant(
        description="Too short",
        fssai_license_number=None,
        categories=[],
        cuisines=[],
        operating_hours=[SimpleNamespace(day_of_week=0)],
    )

    missing = missing_for_submission(incomplete)

    assert len(missing) == 5
    assert any(item.startswith("description") for item in missing)
    assert "fssai_license_number" in missing
    assert "categories" in missing and "cuisines" in missing
