import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request

from app.config import get_settings

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_failures: dict[str, deque[float]] = defaultdict(deque)
MAX_TRACKED_KEYS = 20000
_last_sweep = 0.0
SWEEP_EVERY_SECONDS = 60.0
LONGEST_WINDOW_SECONDS = 3600.0


def client_ip(request: Request) -> str:
    settings = get_settings()
    peer = request.client.host if request.client else "unknown"
    header = settings.client_ip_header.strip().lower()
    if header:
        value = request.headers.get(header, "").split(",")[0].strip()
        if value:
            return value
    hops = settings.trusted_proxy_hops
    if hops > 0:
        parts = [
            p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()
        ]
        if len(parts) >= hops:
            return parts[-hops]
    return peer


def _sweep(now: float) -> None:
    global _last_sweep
    if now - _last_sweep < SWEEP_EVERY_SECONDS and len(_hits) < MAX_TRACKED_KEYS:
        return
    _last_sweep = now
    for key in [k for k, v in _hits.items() if not v or now - v[-1] > LONGEST_WINDOW_SECONDS]:
        del _hits[key]
    for key in [k for k, v in _failures.items() if not v or now - v[-1] > LONGEST_WINDOW_SECONDS]:
        del _failures[key]
    if len(_hits) > MAX_TRACKED_KEYS:
        for key in list(_hits)[: len(_hits) - MAX_TRACKED_KEYS]:
            del _hits[key]


def _over(name: str, key: str, limit: int, window_seconds: float) -> bool:
    now = time.monotonic()
    _sweep(now)
    hits = _hits[(name, key)]
    while hits and now - hits[0] > window_seconds:
        hits.popleft()
    if len(hits) >= limit:
        return True
    hits.append(now)
    return False


def rate_limit(name: str, limit: int, window_seconds: int) -> Callable[[Request], None]:
    def check(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        if _over(name, client_ip(request), limit, window_seconds):
            raise HTTPException(
                status_code=429,
                detail="Too many requests, slow down",
                headers={"Retry-After": str(window_seconds)},
            )

    return check


def too_many(name: str, key: str, limit: int, window_seconds: int) -> bool:
    if not get_settings().rate_limit_enabled:
        return False
    return _over(name, key, limit, window_seconds)


def locked_out(key: str) -> bool:
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return False
    now = time.monotonic()
    recent = _failures[key]
    while recent and now - recent[0] > settings.login_lock_seconds:
        recent.popleft()
    return len(recent) >= settings.login_failures_before_lock


def record_failure(key: str) -> None:
    if get_settings().rate_limit_enabled:
        _failures[key].append(time.monotonic())


def clear_failures(key: str) -> None:
    _failures.pop(key, None)


def reset_rate_limits() -> None:
    _hits.clear()
    _failures.clear()
