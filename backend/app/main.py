from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import DataError, SQLAlchemyError

from app.config import get_settings
from app.db import check_db, get_engine
from app.errors import DomainError, domain_error_handler, invalid_input_handler
from app.mcp_server.server import gateway
from app.models import Base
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


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    engine = get_engine()
    if engine is not None:
        try:
            Base.metadata.create_all(engine)
        except SQLAlchemyError:
            pass
    async with gateway.running():
        yield


app = FastAPI(title="Twiggy Genie", version="0.5.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "env": get_settings().app_env, "db": check_db()}


app.mount("/", gateway)
