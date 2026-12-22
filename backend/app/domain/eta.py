from collections.abc import Iterable
from math import ceil

from app.constants import AVERAGE_SPEED_KMH, MIN_TRAVEL_MINUTES, ROAD_DISTANCE_FACTOR
from app.domain.geo import haversine_km


def travel_minutes(distance_km: float) -> int:
    minutes = ceil(distance_km * ROAD_DISTANCE_FACTOR * 60 / AVERAGE_SPEED_KMH)
    return max(MIN_TRAVEL_MINUTES, minutes)


def delivery_estimate(
    from_lat: float, from_lng: float, to_lat: float, to_lng: float
) -> tuple[float, int]:
    distance = haversine_km(from_lat, from_lng, to_lat, to_lng)
    return round(distance, 2), travel_minutes(distance)


def dish_eta_minutes(prep_minutes: int, travel: int) -> int:
    return prep_minutes + travel


def order_eta_minutes(prep_minutes: Iterable[int], travel: int) -> int:
    return max(prep_minutes) + travel
