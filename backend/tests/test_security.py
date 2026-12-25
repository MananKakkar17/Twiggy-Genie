from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from starlette.requests import Request

from app import clock, db
from app.config import get_settings
from app.models import User
from app.ratelimit import client_ip
from app.routers import chat as chat_module
from app.routers import orders as orders_router
from app.services import maintenance
from tests.agent_helpers import ScriptedLLM, say
from tests.helpers import bearer, signup, signup_payload
from tests.shop import auth, order_it, token_for


def request_with(headers: dict[str, str], peer: str = "10.0.0.9") -> Request:
    return Request(
        {
            "type": "http",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": (peer, 1234),
        }
    )


def test_the_ip_ignores_a_forged_forwarded_header_by_default():
    assert client_ip(request_with({"X-Forwarded-For": "1.2.3.4"})) == "10.0.0.9"


def test_the_ip_uses_the_entry_added_by_our_own_proxy(set_env):
    set_env(trusted_proxy_hops="1")
    assert client_ip(request_with({"X-Forwarded-For": "6.6.6.6, 203.0.113.5"})) == "203.0.113.5"
    assert client_ip(request_with({})) == "10.0.0.9"


def test_the_ip_can_come_from_a_trusted_header(set_env):
    set_env(client_ip_header="CF-Connecting-IP")
    assert client_ip(request_with({"CF-Connecting-IP": "198.51.100.7"})) == "198.51.100.7"
    assert client_ip(request_with({})) == "10.0.0.9"


def test_a_spoofed_header_cannot_dodge_the_rate_limit(client, set_env):
    set_env(rate_limit_enabled="true", trusted_proxy_hops="1")
    codes = [
        client.post(
            "/api/auth/login",
            json={"email": f"a{i}@b.com", "password": "x"},
            headers={"X-Forwarded-For": f"9.9.9.{i}, 203.0.113.5"},
        ).status_code
        for i in range(22)
    ]
    assert codes[:20] == [401] * 20 and codes[20:] == [429, 429]


def test_every_response_carries_security_headers(client):
    for path in ("/health", "/api/meta"):
        response = client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "microphone=()" in response.headers["permissions-policy"]
    assert client.get("/api/meta").headers["cache-control"] == "no-store"
    assert "strict-transport-security" not in client.get("/health").headers


def test_hsts_is_sent_in_production(client, set_env):
    set_env(app_env="production")
    assert "max-age=31536000" in client.get("/health").headers["strict-transport-security"]


def test_an_oversized_body_is_refused_before_it_is_read(client, set_env):
    set_env(max_body_bytes="100")
    response = client.post("/api/auth/login", json={"email": "a@b.com", "password": "x" * 200})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_a_normal_body_still_goes_through(client):
    response = client.post("/api/auth/login", json={"email": "a@b.com", "password": "x"})
    assert response.status_code == 401


def test_the_global_limit_stops_a_flood_but_not_health_checks(client, set_env):
    set_env(rate_limit_enabled="true", global_rate_limit_per_minute="5")
    codes = [client.get("/api/meta").status_code for _ in range(7)]
    assert codes == [200] * 5 + [429, 429]
    flooded = client.get("/api/meta")
    assert (
        flooded.json()["error"]["code"] == "RATE_LIMITED" and flooded.headers["retry-after"] == "60"
    )
    assert all(client.get("/health").status_code == 200 for _ in range(10))


def test_a_rate_limited_answer_is_still_readable_by_the_browser(client, set_env):
    set_env(rate_limit_enabled="true", global_rate_limit_per_minute="1")
    origin = get_settings().cors_origin_list[0]
    client.get("/api/meta", headers={"Origin": origin})
    blocked = client.get("/api/meta", headers={"Origin": origin})
    assert blocked.status_code == 429
    assert blocked.headers["access-control-allow-origin"] == origin


def test_signup_is_limited_per_minute(client, set_env):
    set_env(rate_limit_enabled="true")
    codes = [
        client.post("/api/auth/signup", json=signup_payload(f"u{i}@example.com")).status_code
        for i in range(7)
    ]
    assert codes[:5] == [201] * 5 and codes[5:] == [429, 429]


def test_a_filled_honeypot_creates_no_account(client, db_session):
    payload = {**signup_payload("bot@example.com"), "website": "http://spam.example"}
    response = client.post("/api/auth/signup", json=payload)
    assert response.status_code == 400
    assert "bot@example.com" not in response.text
    assert (
        db_session.scalar(text("SELECT count(*) FROM users WHERE email = 'bot@example.com'")) == 0
    )


def test_an_empty_honeypot_is_a_normal_signup(client):
    payload = {**signup_payload("real@example.com"), "website": ""}
    assert client.post("/api/auth/signup", json=payload).status_code == 201


def test_repeated_wrong_passwords_lock_that_account_on_that_network(client, set_env):
    set_env(rate_limit_enabled="true")
    signup(client, "asha@example.com")
    body = {"email": "asha@example.com", "password": "wrong-password"}
    assert [client.post("/api/auth/login", json=body).status_code for _ in range(5)] == [401] * 5
    locked = client.post("/api/auth/login", json=body)
    assert locked.status_code == 429 and locked.headers["retry-after"] == "900"
    right = client.post("/api/auth/login", json={**body, "password": "correct-horse-1"})
    assert right.status_code == 429
    other = client.post("/api/auth/login", json={"email": "other@example.com", "password": "x"})
    assert other.status_code == 401


def test_a_good_login_clears_the_failure_count(client, set_env):
    set_env(rate_limit_enabled="true")
    signup(client, "asha@example.com")
    bad = {"email": "asha@example.com", "password": "wrong-password"}
    good = {"email": "asha@example.com", "password": signup_payload()["password"]}
    for _ in range(4):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    assert client.post("/api/auth/login", json=good).status_code == 200
    for _ in range(4):
        assert client.post("/api/auth/login", json=bad).status_code == 401


def test_the_lock_ends_after_the_wait(client, set_env, monkeypatch):
    set_env(rate_limit_enabled="true", login_lock_seconds="0")
    body = {"email": "asha@example.com", "password": "wrong-password"}
    codes = {client.post("/api/auth/login", json=body).status_code for _ in range(8)}
    assert codes == {401}


def test_too_many_open_live_streams_are_refused(client, monkeypatch):
    token = token_for(client)
    order = order_it(client, token)
    monkeypatch.setitem(orders_router._open_streams, token, get_settings().max_streams_per_user)
    blocked = client.get(f"/api/orders/{order['id']}/stream", headers=auth(token))
    assert blocked.status_code == 429


def test_a_stream_for_someone_elses_order_is_not_found(client):
    mine = token_for(client)
    theirs = token_for(client)
    order = order_it(client, mine)
    assert client.get(f"/api/orders/{order['id']}/stream", headers=auth(theirs)).status_code == 404


@pytest.fixture
def scripted_llm():
    from app.main import app

    llm = ScriptedLLM(say("hello"), say("hello again"), say("third"))
    app.dependency_overrides[chat_module.get_llm] = lambda: llm
    yield llm
    app.dependency_overrides.pop(chat_module.get_llm, None)


def test_one_network_cannot_drain_the_chat_budget_with_many_accounts(client, set_env, scripted_llm):
    set_env(rate_limit_enabled="true", chat_ip_limit_per_hour="2")
    codes = []
    for _ in range(3):
        token = token_for(client)
        response = client.post("/api/chat", json={"message": "hi"}, headers=auth(token))
        codes.append(response.status_code)
    assert codes == [200, 200, 429]


INJECTIONS = [
    "'; DROP TABLE users; --",
    "' OR '1'='1",
    "1; SELECT pg_sleep(5)",
    '" OR 1=1 --',
    "%27%20OR%201=1",
    "Robert'); DROP TABLE restaurants;--",
]


@pytest.mark.parametrize("payload", INJECTIONS)
def test_sql_injection_strings_are_just_text(client, db_session, payload):
    token = token_for(client)
    headers = auth(token)
    assert client.get("/api/restaurants", params={"q": payload}, headers=headers).status_code == 200
    assert client.get(
        "/api/restaurants", params={"cuisine": payload}, headers=headers
    ).status_code in {200, 422}
    assert client.get(f"/api/restaurants/{payload}/menu", headers=headers).status_code in {404, 422}
    assert client.post(
        "/api/cart/items", json={"dish_id": payload, "quantity": 1}, headers=headers
    ).status_code in {404, 422}
    assert client.get(f"/api/orders/{payload}", headers=headers).status_code in {404, 422}
    assert client.post(
        "/api/me/preferences/notes", json={"text": payload}, headers=headers
    ).status_code in {201, 422}
    assert client.post(
        "/api/auth/login", json={"email": payload, "password": payload}
    ).status_code in {401, 422}
    for table in ("users", "restaurants", "dishes", "orders"):
        assert db_session.scalar(text(f"SELECT count(*) FROM {table}")) is not None


def test_the_search_term_is_sent_to_the_database_as_a_parameter(client, db_session):
    token = token_for(client)
    client.get("/api/restaurants", params={"q": "x' OR 1=1 --"}, headers=auth(token))
    assert db_session.scalar(text("SELECT count(*) FROM restaurants")) == 120


def test_cors_allows_only_the_configured_site_and_methods(client):
    allowed = get_settings().cors_origin_list[0]
    good = client.options(
        "/api/me",
        headers={
            "Origin": allowed,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert good.headers["access-control-allow-origin"] == allowed
    assert "*" not in good.headers["access-control-allow-methods"]
    bad = client.options(
        "/api/me",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in bad.headers
    trace = client.options(
        "/api/me", headers={"Origin": allowed, "Access-Control-Request-Method": "TRACE"}
    )
    assert trace.status_code == 400


def test_a_forged_or_expired_token_gets_nothing(client, db_session):
    token = signup(client)["token"]
    assert client.get("/api/me", headers=bearer(token + "x")).status_code == 401
    assert client.get("/api/me", headers=bearer("tg_" + "A" * 43)).status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.get("/api/me").status_code == 401


def test_the_database_stores_no_plain_password_or_token(client, db_session):
    token = signup(client)["token"]
    rows = db_session.execute(text("SELECT password_hash FROM users")).scalars().all()
    assert rows and all(
        r.startswith("scrypt$") and signup_payload()["password"] not in r for r in rows
    )
    stored = db_session.execute(text("SELECT token_hash FROM access_tokens")).scalars().all()
    assert token not in stored and all(len(h) == 64 for h in stored)


def test_production_database_connections_require_tls(set_env):
    set_env(app_env="production")
    assert db._needs_tls("postgresql://u:p@ep-abc.neon.tech/db")
    assert not db._needs_tls("postgresql://u:p@ep-abc.neon.tech/db?sslmode=require")
    assert not db._needs_tls("postgresql://u:p@localhost:5432/db")
    set_env(app_env="development")
    assert not db._needs_tls("postgresql://u:p@ep-abc.neon.tech/db")


def old(days: int):
    return clock.now() - timedelta(days=days)


def test_old_demo_accounts_and_dead_tokens_are_purged_with_their_orders(client, db_session):
    stale = token_for(client)
    fresh = token_for(client)
    real = signup(client, "keep@example.com")
    order_it(client, stale)
    stale_id = db_session.scalar(
        text("SELECT user_id FROM access_tokens ORDER BY created_at LIMIT 1")
    )
    db_session.execute(
        text("UPDATE users SET created_at = :t WHERE id = :id"),
        {"t": old(10), "id": stale_id},
    )
    db_session.execute(
        text(
            "UPDATE access_tokens SET expires_at = :t WHERE token_hash IS NOT NULL AND user_id IN (SELECT id FROM users WHERE email = 'keep@example.com')"
        ),
        {"t": old(5)},
    )
    db_session.commit()
    removed = maintenance.purge_stale(db_session)
    assert removed["eval_users"] == 1 and removed["tokens"] >= 1
    assert db_session.scalar(text("SELECT count(*) FROM orders")) == 0
    assert db_session.get(User, stale_id) is None
    assert client.get("/api/me", headers=auth(fresh)).status_code == 200
    assert (
        db_session.scalar(text("SELECT count(*) FROM users WHERE email = 'keep@example.com'")) == 1
    )
    assert real["user"]["email"] == "keep@example.com"
    assert (
        db_session.scalar(
            text("SELECT count(*) FROM access_tokens WHERE expires_at < now() - interval '1 day'")
        )
        == 0
    )


def test_purging_can_be_switched_off(db_session, set_env):
    set_env(purge_eval_users_after_days="0")
    assert maintenance.purge_stale(db_session)["eval_users"] == 0


def test_an_empty_database_is_seeded_and_a_full_one_is_left_alone(monkeypatch, db_session):
    called = []
    monkeypatch.setattr(maintenance, "seed_all", lambda session: called.append(1))
    assert maintenance.seed_if_empty(db_session) is False and called == []
    empty = SimpleNamespace(scalar=lambda statement: 0)
    assert maintenance.seed_if_empty(empty) is True and called == [1]


def test_seeding_on_start_can_be_disabled(monkeypatch, set_env):
    set_env(seed_when_empty="false")
    empty = SimpleNamespace(scalar=lambda statement: 0)
    assert maintenance.seed_if_empty(empty) is False


def test_the_health_check_tells_you_the_address_the_server_sees(client):
    assert client.get("/health").json()["you"] == "testclient"
