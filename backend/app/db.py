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


@lru_cache
def _engine_for(url: str) -> Engine:
    return create_engine(
        normalize_url(url), pool_pre_ping=True, connect_args={"connect_timeout": 5}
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
