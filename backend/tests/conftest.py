import os
import socket
import threading
import time
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
import uvicorn
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_engine, normalize_url
from app.models import Base
from app.ratelimit import reset_rate_limits
from app.seed import seed_all


def _prepare_test_database() -> str:
    base = os.environ.get("DATABASE_URL") or Settings().database_url
    if not base:
        pytest.exit("Set DATABASE_URL (in .env or the environment) to run the tests", returncode=2)
    url = make_url(normalize_url(base))
    test_name = f"{url.database}_test"
    admin = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_name,))
        if exists.fetchone() is None:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(test_name)))
    return url.set(drivername="postgresql", database=test_name).render_as_string(
        hide_password=False
    )


os.environ["DATABASE_URL"] = _prepare_test_database()
os.environ["RATE_LIMIT_ENABLED"] = "false"
get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def database():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        seed_all(session)
    return engine


@pytest.fixture(autouse=True)
def clean_state(database):
    reset_rate_limits()
    yield
    with database.begin() as conn:
        conn.execute(text("TRUNCATE users CASCADE"))


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


@pytest.fixture
def db_session(database):
    with Session(database) as session:
        yield session


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs: float) -> None:
        self.current += timedelta(**kwargs)


@pytest.fixture
def fake_clock(monkeypatch):
    clock = FakeClock(datetime.now(UTC))
    monkeypatch.setattr("app.clock.now", clock.now)
    return clock


@pytest.fixture
def set_env(monkeypatch):
    def apply(**values: str) -> None:
        for key, value in values.items():
            monkeypatch.setenv(key.upper(), value)
        get_settings.cache_clear()

    yield apply
    get_settings.cache_clear()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def live_server(database):
    from app.main import app

    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="on")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "live server did not start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(15)


@pytest.fixture
def mcp_url(live_server):
    return live_server + "/mcp"
