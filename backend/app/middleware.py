import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings
from app.ratelimit import _over, client_ip

BASE_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
    b"cross-origin-opener-policy": b"same-origin",
}
HSTS = b"max-age=31536000; includeSubDomains"
JSON_HEADERS = [(b"content-type", b"application/json")]


async def _send_json(send: Send, status: int, body: dict, extra: list | None = None) -> None:
    payload = json.dumps(body).encode()
    headers = [*JSON_HEADERS, (b"content-length", str(len(payload)).encode()), *(extra or [])]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        production = get_settings().app_env == "production"
        api = scope["path"].startswith("/api")

        async def wrapped(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                present = {name.lower() for name, _ in headers}
                for name, value in BASE_HEADERS.items():
                    if name not in present:
                        headers.append((name, value))
                if production and b"strict-transport-security" not in present:
                    headers.append((b"strict-transport-security", HSTS))
                if api and b"cache-control" not in present:
                    headers.append((b"cache-control", b"no-store"))
            await send(message)

        await self.app(scope, receive, wrapped)


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in {"GET", "HEAD", "OPTIONS"}:
            await self.app(scope, receive, send)
            return
        limit = get_settings().max_body_bytes
        declared = dict(scope["headers"]).get(b"content-length")
        too_big = {"error": {"code": "PAYLOAD_TOO_LARGE", "message": "Request body is too large."}}
        if declared is not None:
            try:
                if int(declared) > limit:
                    await _send_json(send, 413, too_big)
                    return
            except ValueError:
                await _send_json(
                    send, 400, {"error": {"code": "BAD_REQUEST", "message": "Bad length."}}
                )
                return
        seen = 0
        started = False

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise _TooLarge
            return message

        async def tracked(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted, tracked)
        except _TooLarge:
            if not started:
                await _send_json(send, 413, too_big)


class _TooLarge(Exception):
    pass


class GlobalRateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        settings = get_settings()
        if (
            scope["type"] != "http"
            or not settings.rate_limit_enabled
            or not scope["path"].startswith("/api")
            or scope["method"] == "OPTIONS"
        ):
            await self.app(scope, receive, send)
            return
        from starlette.requests import Request

        request = Request(scope)
        if _over("global", client_ip(request), settings.global_rate_limit_per_minute, 60):
            await _send_json(
                send,
                429,
                {"error": {"code": "RATE_LIMITED", "message": "Too many requests. Slow down."}},
                [(b"retry-after", b"60")],
            )
            return
        await self.app(scope, receive, send)
