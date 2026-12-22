"""Pure assignment rules and the distance fallback. No database."""

import math
import uuid
from datetime import UTC, datetime

from app.integrations.maps.haversine import haversine_km
from app.modules.delivery.assignment import Candidate, choose_partner, rank_candidates

REGISTERED = datetime(2026, 12, 1, tzinfo=UTC)
A, B, C = uuid.UUID(int=1), uuid.UUID(int=2), uuid.UUID(int=3)


def candidate(partner: uuid.UUID, distance: float | None, load: int = 0, days: int = 0) -> Candidate:
    return Candidate(partner, load, REGISTERED.replace(day=1 + days), distance)


def test_nearest_partner_is_offered_first() -> None:
    ranked = rank_candidates([candidate(A, 4.0), candidate(B, 1.5), candidate(C, 2.5)], radius_km=10)
    assert [c.partner_id for c in ranked] == [B, C, A]


def test_partners_beyond_the_search_radius_are_never_offered() -> None:
    ranked = rank_candidates([candidate(A, 12.0), candidate(B, 3.0)], radius_km=10)
    assert [c.partner_id for c in ranked] == [B]


def test_partners_with_unknown_distance_rank_after_known_ones_but_stay_eligible() -> None:
    ranked = rank_candidates([candidate(A, None), candidate(B, 8.0)], radius_km=10)
    assert [c.partner_id for c in ranked] == [B, A]
    assert choose_partner([candidate(A, None)], radius_km=10) is not None


def test_ties_go_to_the_less_loaded_partner_then_the_earliest_registered() -> None:
    lightly = candidate(A, 2.0, load=0, days=3)
    busy = candidate(B, 2.0, load=1, days=0)
    assert choose_partner([busy, lightly], radius_km=10) == lightly
    early = candidate(B, 2.0, load=0, days=0)
    late = candidate(C, 2.0, load=0, days=5)
    assert choose_partner([late, early], radius_km=10) == early


def test_no_candidates_means_no_choice() -> None:
    assert choose_partner([], radius_km=10) is None
    assert choose_partner([candidate(A, 50.0)], radius_km=10) is None


def test_haversine_matches_a_known_distance() -> None:
    # Bengaluru to Chennai is roughly 290 km in a straight line.
    distance = haversine_km((12.9716, 77.5946), (13.0827, 80.2707))
    assert 285 < distance < 295
    assert haversine_km((12.97, 77.59), (12.97, 77.59)) == 0
    assert math.isclose(haversine_km((0, 0), (0, 1)), 111.19, rel_tol=0.01)
