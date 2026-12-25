from collections.abc import Iterator
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings


def normalize_url(url: str) -> str:
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def _needs_tls(url: str) -> bool:
    if get_settings().app_env != "production" or "sslmode=" in url:
        return False
    host = url.split("@")[-1].split("/")[0].split(":")[0]
    return host not in LOCAL_HOSTS


@lru_cache
def _engine_for(url: str) -> Engine:
    connect_args: dict[str, object] = {"connect_timeout": 10}
    if _needs_tls(url):
        connect_args["sslmode"] = "require"
    return create_engine(
        normalize_url(url),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_recycle=300,
        connect_args=connect_args,
    )


def get_engine() -> Engine | None:
    url = get_settings().database_url
    return _engine_for(url) if url else None


def get_session() -> Iterator[Session]:
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    with Session(engine, expire_on_commit=False) as session:
        yield session


def check_db() -> str:
    engine = get_engine()
    if engine is None:
        return "not_configured"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except SQLAlchemyError:
        return "error"
