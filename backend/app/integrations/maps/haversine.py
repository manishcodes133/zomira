"""Development fallback: great-circle (straight-line) distance.

It ignores roads, so it understates real travel distance. It exists so assignment works without a maps account.
Production should configure a road-distance provider instead.
"""

import math

EARTH_RADIUS_KM = 6371.0088


class HaversineDistanceProvider:
    name = "haversine"

    def distance_km(self, origin: tuple[float, float], destination: tuple[float, float]) -> float:
        return haversine_km(origin, destination)


def haversine_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, origin)
    lat2, lon2 = map(math.radians, destination)
    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    a = math.sin(d_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))
