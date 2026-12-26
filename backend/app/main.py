import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import DataError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import check_db, get_engine
from app.errors import DomainError, domain_error_handler, invalid_input_handler
from app.mcp_server.server import gateway
from app.middleware import BodyLimitMiddleware, GlobalRateLimitMiddleware, SecurityHeadersMiddleware
from app.models import Base
from app.ratelimit import client_ip
from app.routers import (
    auth,
    cart,
    chat,
    eval_token,
    guardrails,
    me,
    meta,
    orders,
    restaurants,
    suggestions,
)
from app.services import maintenance

log = logging.getLogger("twiggy")
PURGE_EVERY_SECONDS = 3600


def _maintain() -> None:
    engine = get_engine()
    if engine is None:
        return
    with Session(engine) as session:
        if maintenance.seed_if_empty(session):
            log.info("seeded an empty database")
        removed = maintenance.purge_stale(session)
        if any(removed.values()):
            log.info("purged %s", removed)


async def _maintenance_loop() -> None:
    while True:
        try:
            await anyio.to_thread.run_sync(_maintain)
        except Exception:
            log.exception("maintenance failed")
        await asyncio.sleep(PURGE_EVERY_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    engine = get_engine()
    if engine is not None:
        try:
            Base.metadata.create_all(engine)
        except SQLAlchemyError:
            pass
    task = asyncio.create_task(_maintenance_loop())
    try:
        async with gateway.running():
            yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Twiggy Genie", version="0.5.0", lifespan=lifespan)

app.add_middleware(BodyLimitMiddleware)
app.add_middleware(GlobalRateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Mcp-Session-Id"],
    max_age=600,
)
app.add_middleware(SecurityHeadersMiddleware)

app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(DataError, invalid_input_handler)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(meta.router)
app.include_router(eval_token.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(guardrails.router)
app.include_router(chat.router)
app.include_router(suggestions.router)


@app.api_route("/ping", methods=["GET", "HEAD"])
def ping() -> dict[str, bool]:
    return {"ok": True}


@app.api_route("/health", methods=["GET", "HEAD"])
def health(request: Request) -> dict[str, str]:
    return {
        "status": "ok",
        "env": get_settings().app_env,
        "db": check_db(),
        "you": client_ip(request),
    }


app.mount("/", gateway)
