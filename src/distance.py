"""Distance and travel-time calculations."""
from __future__ import annotations

from math import asin, cos, radians, sin, sqrt

from .models import Place, Trip

EARTH_RADIUS_KM = 6371.0088
DEFAULT_SPEED_KMH = 40.0  # assumed average city driving speed


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points, in kilometers.

    a = sin^2(dlat/2) + cos(lat1) * cos(lat2) * sin^2(dlon/2)
    d = 2R * asin(sqrt(a))
    """
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = phi2 - phi1
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def travel_time_min(km: float, speed_kmh: float = DEFAULT_SPEED_KMH) -> float:
    """Travel time in minutes for a distance at a constant speed."""
    return km / speed_kmh * 60.0


def build_time_matrix(
    trip: Trip, places: list[Place], speed_kmh: float = DEFAULT_SPEED_KMH
) -> list[list[float]]:
    """Travel-time matrix in minutes.

    Index 0 is the trip's start location; index i (1..n) is places[i-1].
    matrix[i][j] = minutes to travel from point i to point j.
    """
    points = [(trip.start_lat, trip.start_lon)] + [(p.lat, p.lon) for p in places]
    n = len(points)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                km = haversine_km(*points[i], *points[j])
                matrix[i][j] = travel_time_min(km, speed_kmh)
    return matrix
