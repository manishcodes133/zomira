"""Chooses the configured distance provider."""

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.integrations.maps.base import DistanceProvider
from app.integrations.maps.haversine import HaversineDistanceProvider


def get_distance_provider() -> DistanceProvider:
    provider = get_settings().distance_provider
    if provider == "haversine":
        return HaversineDistanceProvider()
    raise ServiceUnavailableError(f"Unknown distance provider: {provider}.")
