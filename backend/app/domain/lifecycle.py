from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from app.constants import ACCEPTED_AFTER_MINUTES, PREPARING_AFTER_MINUTES

PLACED = "PLACED"
ACCEPTED = "ACCEPTED"
PREPARING = "PREPARING"
OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
DELIVERED = "DELIVERED"
CANCELLED = "CANCELLED"

STATUS_FLOW = (PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED)
ALL_STATUSES = STATUS_FLOW + (CANCELLED,)
CANCELLABLE = frozenset({PLACED, ACCEPTED, PREPARING})


@dataclass(frozen=True)
class Timeline:
    placed_at: datetime
    speed: float
    prep_minutes: int
    travel_minutes: int

    @property
    def offsets(self) -> dict[str, float]:
        return {
            PLACED: 0,
            ACCEPTED: ACCEPTED_AFTER_MINUTES,
            PREPARING: PREPARING_AFTER_MINUTES,
            OUT_FOR_DELIVERY: self.prep_minutes,
            DELIVERED: self.prep_minutes + self.travel_minutes,
        }

    @property
    def total_minutes(self) -> int:
        return self.prep_minutes + self.travel_minutes

    def elapsed_minutes(self, now: datetime) -> float:
        return max(0.0, (now - self.placed_at).total_seconds() * self.speed / 60)

    def status_at(self, now: datetime) -> str:
        elapsed = self.elapsed_minutes(now)
        offsets = self.offsets
        status = PLACED
        for candidate in STATUS_FLOW:
            if elapsed >= offsets[candidate]:
                status = candidate
        return status

    def reached_at(self, status: str) -> datetime:
        seconds = self.offsets[status] * 60 / self.speed
        return self.placed_at + timedelta(seconds=seconds)

    def remaining_minutes(self, now: datetime) -> int:
        return max(0, ceil(self.total_minutes - self.elapsed_minutes(now)))

    def delivery_time(self) -> datetime:
        return self.reached_at(DELIVERED)
