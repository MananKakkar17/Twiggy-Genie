import asyncio
import json
from typing import Annotated

import anyio
from fastapi import APIRouter, Body, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.commerce_schemas import (
    CancelOrderIn,
    OrderListOut,
    OrderOut,
    PlaceOrderIn,
    PreviewOut,
)
from app.config import get_settings
from app.db import get_engine
from app.deps import AuthDep, SessionDep, parse_bearer
from app.domain import lifecycle
from app.errors import DomainError
from app.services import orders as order_service
from app.services.auth import resolve_token

router = APIRouter(prefix="/api/orders", tags=["orders"])

STREAM_TICK_SECONDS = 2.0
STREAM_PING_SECONDS = 15.0
STREAM_MAX_SECONDS = 2400.0
_open_streams: dict[str, int] = {}
TERMINAL = frozenset({lifecycle.DELIVERED, lifecycle.CANCELLED})


def _snapshot(raw_token: str, order_id: str) -> dict:
    engine = get_engine()
    if engine is None:
        raise DomainError("SERVICE_UNAVAILABLE", "The database is not available.", 503)
    with Session(engine, expire_on_commit=False) as session:
        token = resolve_token(session, raw_token)
        if token is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return order_service.track_order(session, token.user_id, order_id).model_dump(mode="json")


def _frame(kind: str, order: dict | None = None) -> bytes:
    body = {"type": kind}
    if order is not None:
        body["order"] = order
    return f"event: {kind}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n".encode()


@router.post("/preview", response_model=PreviewOut)
def preview(auth: AuthDep, session: SessionDep) -> PreviewOut:
    return order_service.preview_order(session, auth.profile, auth.user.id)


@router.post("", response_model=OrderOut, status_code=201)
def place(body: PlaceOrderIn, auth: AuthDep, session: SessionDep) -> OrderOut:
    return order_service.place_order(
        session, auth.profile, auth.user.id, body.confirmation_id, body.acknowledged_warnings
    )


@router.get("", response_model=OrderListOut)
def list_my_orders(
    auth: AuthDep, session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> OrderListOut:
    return order_service.list_orders(session, auth.user.id, limit)


@router.get("/{order_id}/stream")
async def stream(
    order_id: str,
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    raw = parse_bearer(authorization)
    if raw is None:
        raise HTTPException(
            status_code=401,
            detail="Missing or malformed bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    first = await anyio.to_thread.run_sync(_snapshot, raw, order_id)
    if _open_streams.get(raw, 0) >= get_settings().max_streams_per_user:
        raise HTTPException(status_code=429, detail="Too many open live streams")

    async def feed():
        last = first["status"]
        yield _frame("status", first)
        if last in TERMINAL:
            yield _frame("end")
            return
        _open_streams[raw] = _open_streams.get(raw, 0) + 1
        try:
            async for chunk in follow(last):
                yield chunk
        finally:
            remaining = _open_streams.get(raw, 1) - 1
            if remaining > 0:
                _open_streams[raw] = remaining
            else:
                _open_streams.pop(raw, None)

    async def follow(last):
        waited = 0.0
        quiet = 0.0
        while waited < STREAM_MAX_SECONDS:
            await asyncio.sleep(STREAM_TICK_SECONDS)
            waited += STREAM_TICK_SECONDS
            quiet += STREAM_TICK_SECONDS
            if await request.is_disconnected():
                return
            try:
                current = await anyio.to_thread.run_sync(_snapshot, raw, order_id)
            except Exception:
                break
            if current["status"] != last:
                last = current["status"]
                quiet = 0.0
                yield _frame("status", current)
            elif quiet >= STREAM_PING_SECONDS:
                quiet = 0.0
                yield b": ping\n\n"
            if last in TERMINAL:
                break
        yield _frame("end")

    return StreamingResponse(
        feed(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{order_id}", response_model=OrderOut)
def track(order_id: str, auth: AuthDep, session: SessionDep) -> OrderOut:
    return order_service.track_order(session, auth.user.id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(
    order_id: str,
    auth: AuthDep,
    session: SessionDep,
    body: Annotated[CancelOrderIn | None, Body()] = None,
) -> OrderOut:
    reason = body.reason if body else None
    return order_service.cancel_order(session, auth.user.id, order_id, reason)
