from datetime import UTC, datetime, timedelta

import pytest

from app.constants import MIN_TRAVEL_MINUTES
from app.domain import lifecycle
from app.domain.eta import delivery_estimate, dish_eta_minutes, order_eta_minutes, travel_minutes
from app.domain.fingerprint import cart_fingerprint
from app.domain.geo import haversine_km

START = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


def test_haversine_known_distance():
    assert haversine_km(28.6139, 77.2090, 19.0760, 72.8777) == pytest.approx(1153, abs=10)


def test_haversine_zero_for_same_point():
    assert haversine_km(12.9, 77.6, 12.9, 77.6) == 0


def test_travel_has_a_minimum():
    assert travel_minutes(0) == MIN_TRAVEL_MINUTES
    assert travel_minutes(0.1) == MIN_TRAVEL_MINUTES


def test_travel_grows_with_distance():
    assert travel_minutes(10) == 26
    assert travel_minutes(20) > travel_minutes(10)


def test_eta_is_prep_plus_travel():
    assert dish_eta_minutes(15, 20) == 35
    assert order_eta_minutes([10, 25, 15], 20) == 45


def test_delivery_estimate_returns_distance_and_minutes():
    distance, minutes = delivery_estimate(12.9716, 77.5946, 13.0422, 77.6136)
    assert distance == pytest.approx(8.12, abs=0.05)
    assert minutes == travel_minutes(distance)


def make(speed=6.0, prep=10, travel=20):
    return lifecycle.Timeline(placed_at=START, speed=speed, prep_minutes=prep, travel_minutes=travel)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (-5, lifecycle.PLACED),
        (0, lifecycle.PLACED),
        (9.9, lifecycle.PLACED),
        (10, lifecycle.ACCEPTED),
        (19.9, lifecycle.ACCEPTED),
        (20, lifecycle.PREPARING),
        (99.9, lifecycle.PREPARING),
        (100, lifecycle.OUT_FOR_DELIVERY),
        (299.9, lifecycle.OUT_FOR_DELIVERY),
        (300, lifecycle.DELIVERED),
        (100000, lifecycle.DELIVERED),
    ],
)
def test_status_boundaries_at_6x(seconds, expected):
    assert make().status_at(START + timedelta(seconds=seconds)) == expected


def test_status_follows_real_time_when_speed_is_one():
    timeline = make(speed=1.0)
    assert timeline.status_at(START + timedelta(minutes=0.9)) == lifecycle.PLACED
    assert timeline.status_at(START + timedelta(minutes=1)) == lifecycle.ACCEPTED
    assert timeline.status_at(START + timedelta(minutes=10)) == lifecycle.OUT_FOR_DELIVERY
    assert timeline.status_at(START + timedelta(minutes=30)) == lifecycle.DELIVERED


def test_remaining_minutes_counts_down_to_zero():
    timeline = make()
    assert timeline.remaining_minutes(START) == 30
    assert timeline.remaining_minutes(START + timedelta(seconds=60)) == 24
    assert timeline.remaining_minutes(START + timedelta(seconds=150)) == 15
    assert timeline.remaining_minutes(START + timedelta(seconds=300)) == 0
    assert timeline.remaining_minutes(START + timedelta(days=1)) == 0


def test_delivery_time_matches_the_quoted_eta():
    timeline = make()
    assert timeline.delivery_time() == START + timedelta(seconds=300)
    assert timeline.total_minutes == 30


def test_only_early_statuses_can_be_cancelled():
    assert lifecycle.CANCELLABLE == {"PLACED", "ACCEPTED", "PREPARING"}


def test_fingerprint_ignores_line_order_but_not_content():
    base = cart_fingerprint("R001", [("D1", 1, 100), ("D2", 2, 50)], 12.9, 77.6, 200)
    assert base == cart_fingerprint("R001", [("D2", 2, 50), ("D1", 1, 100)], 12.9, 77.6, 200)
    assert base != cart_fingerprint("R001", [("D1", 2, 100), ("D2", 2, 50)], 12.9, 77.6, 300)
    assert base != cart_fingerprint("R001", [("D1", 1, 100), ("D2", 2, 50)], 13.0, 77.6, 200)
    assert base != cart_fingerprint("R002", [("D1", 1, 100), ("D2", 2, 50)], 12.9, 77.6, 200)
    assert base != cart_fingerprint("R001", [("D1", 1, 100), ("D2", 2, 51)], 12.9, 77.6, 200)
