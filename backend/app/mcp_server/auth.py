import json
import uuid
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass

import anyio
from sqlalchemy.orm import Session
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import get_settings
from app.db import get_engine
from app.deps import parse_bearer
from app.ratelimit import too_many
from app.security import hash_token
from app.services.auth import resolve_token

MCP_PATH = "/mcp"


@dataclass(frozen=True)
class Caller:
    user_id: uuid.UUID


_caller: ContextVar[Caller | None] = ContextVar("mcp_caller", default=None)


def current_caller() -> Caller | None:
    return _caller.get()


def _lookup(raw: str) -> Caller | None:
    engine = get_engine()
    if engine is None:
        return None
    with Session(engine, expire_on_commit=False) as session:
        token = resolve_token(session, raw)
        return Caller(user_id=token.user_id) if token is not None else None


async def _reject(send: Send, status: int, code: str, message: str, headers=()) -> None:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                *headers,
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class BearerAuthMiddleware:
    def __init__(self, app: ASGIApp, lookup: Callable[[str], Caller | None] = _lookup) -> None:
        self.app = app
        self.lookup = lookup

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].rstrip("/") != MCP_PATH:
            await self.app(scope, receive, send)
            return
        if scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        raw = parse_bearer(headers.get("authorization"))
        challenge = [(b"www-authenticate", b"Bearer")]
        if raw is None:
            await _reject(
                send,
                401,
                "UNAUTHENTICATED",
                "Send your token as 'Authorization: Bearer <token>'.",
                challenge,
            )
            return
        caller = await anyio.to_thread.run_sync(self.lookup, raw)
        if caller is None:
            await _reject(
                send, 401, "INVALID_TOKEN", "This token is invalid or has expired.", challenge
            )
            return
        limit = get_settings().mcp_rate_limit_per_minute
        if too_many("mcp", hash_token(raw), limit, 60):
            await _reject(
                send,
                429,
                "RATE_LIMITED",
                "Too many requests. Wait a few seconds and retry.",
                [(b"retry-after", b"5")],
            )
            return

        marker = _caller.set(caller)
        try:
            await self.app(scope, receive, send)
        finally:
            _caller.reset(marker)
