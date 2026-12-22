from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app


def test_startup_creates_missing_tables(database):
    with database.begin() as conn:
        conn.execute(text("DROP TABLE order_items, orders, order_confirmations, cart_items, carts CASCADE"))
    with TestClient(app) as started:
        assert started.get("/health").json()["db"] == "ok"
    with database.connect() as conn:
        tables = {
            row[0]
            for row in conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
        }
    assert {"carts", "cart_items", "orders", "order_items", "order_confirmations"} <= tables


def test_startup_survives_a_database_that_is_down(set_env):
    set_env(database_url="postgresql://nobody:nothing@127.0.0.1:1/none")
    with TestClient(app) as started:
        assert started.get("/health").json()["db"] == "error"
