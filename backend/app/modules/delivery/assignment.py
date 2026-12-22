"""The delivery assignment rules, as pure functions. No database or request objects, so each rule is unit-tested.

Choosing a partner is kept apart from loading candidates and sending offers (dispatch.py). Improve the ranking here
without touching the persistence code.

Rules, in order:
1. A partner must be approved, online, and below their capacity (capacity counts pending offers too). The
   repository filters these before a candidate reaches this module.
2. A partner who already holds an offer for this delivery is never offered it again. Also filtered upstream.
3. When both the partner and the restaurant have a location, the partner must be within the search radius.
4. Nearest first. Partners without a known location come after those with one, since their distance is unknown.
5. Ties go to the partner with fewer open deliveries, then to the earliest registration (stable ordering).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class Candidate:
    partner_id: UUID
    open_load: int  # active deliveries plus pending offers
    registered_at: datetime
    distance_km: float | None  # None when the partner or the restaurant has no location


def within_radius(candidate: Candidate, radius_km: float) -> bool:
    return candidate.distance_km is None or candidate.distance_km <= radius_km


def rank_candidates(candidates: list[Candidate], radius_km: float) -> list[Candidate]:
    """Returns the eligible candidates, best first. The first element is the partner to offer."""
    eligible = [candidate for candidate in candidates if within_radius(candidate, radius_km)]
    return sorted(
        eligible,
        key=lambda c: (
            c.distance_km is None,  # known distances first
            c.distance_km if c.distance_km is not None else 0.0,
            c.open_load,
            c.registered_at,
            str(c.partner_id),
        ),
    )


def choose_partner(candidates: list[Candidate], radius_km: float) -> Candidate | None:
    ranked = rank_candidates(candidates, radius_km)
    return ranked[0] if ranked else None
