"""Distance provider interface. The assignment engine asks for distances through this, never a maps SDK directly."""

from typing import Protocol


class DistanceProvider(Protocol):
    name: str

    def distance_km(self, origin: tuple[float, float], destination: tuple[float, float]) -> float:
        """Distance in kilometres between two (latitude, longitude) points."""
        ...
