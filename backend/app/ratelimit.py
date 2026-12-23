import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request

from app.config import get_settings

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(name: str, limit: int, window_seconds: int) -> Callable[[Request], None]:
    def check(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        hits = _hits[(name, client_ip(request))]
        now = time.monotonic()
        while hits and now - hits[0] > window_seconds:
            hits.popleft()
        if len(hits) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests, slow down",
                headers={"Retry-After": str(window_seconds)},
            )
        hits.append(now)

    return check


def too_many(name: str, key: str, limit: int, window_seconds: int) -> bool:
    if not get_settings().rate_limit_enabled:
        return False
    hits = _hits[(name, key)]
    now = time.monotonic()
    while hits and now - hits[0] > window_seconds:
        hits.popleft()
    if len(hits) >= limit:
        return True
    hits.append(now)
    return False


def reset_rate_limits() -> None:
    _hits.clear()
