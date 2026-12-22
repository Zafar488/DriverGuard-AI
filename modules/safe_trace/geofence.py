from __future__ import annotations

from math import asin, cos, radians, sin, sqrt


def distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius = 6_371_000
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    value = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * earth_radius * asin(sqrt(value))


def contains(geofence, latitude: float, longitude: float) -> bool:
    return distance_meters(
        geofence.center_latitude,
        geofence.center_longitude,
        latitude,
        longitude,
    ) <= geofence.radius_meters
