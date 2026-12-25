from sqlalchemy import text

from tests.helpers import bearer, signup, signup_payload


def test_signup_returns_token_and_profile(client):
    data = signup(client)
    assert data["token"].startswith("tg_")
    assert data["user"]["email"] == "asha@example.com"
    assert data["user"]["profile"]["diet"] == "veg"
    assert data["user"]["profile"]["allergens"] == ["peanut"]
    assert data["user"]["profile"]["budget"] == 400
    assert "password" not in str(data)


def test_signup_rejects_duplicate_email_case_insensitively(client):
    signup(client, "asha@example.com")
    response = client.post("/api/auth/signup", json=signup_payload("ASHA@Example.com"))
    assert response.status_code == 409


def test_signup_rejects_short_password(client):
    payload = signup_payload()
    payload["password"] = "short"
    assert client.post("/api/auth/signup", json=payload).status_code == 422


def test_signup_rejects_a_blank_name(client):
    payload = signup_payload()
    payload["name"] = "    "
    assert client.post("/api/auth/signup", json=payload).status_code == 422


def test_signup_trims_the_name(client):
    payload = signup_payload()
    payload["name"] = "  Asha  "
    assert client.post("/api/auth/signup", json=payload).json()["user"]["name"] == "Asha"


def test_signup_does_not_accept_null_profile_fields(client):
    payload = signup_payload()
    payload["profile"]["diet"] = None
    assert client.post("/api/auth/signup", json=payload).status_code == 422


def test_signup_rejects_bad_email(client):
    payload = signup_payload("not-an-email")
    assert client.post("/api/auth/signup", json=payload).status_code == 422


def test_password_is_stored_hashed(client, db_session):
    signup(client)
    stored = db_session.execute(text("SELECT password_hash FROM users")).scalar_one()
    assert stored.startswith("scrypt$")
    assert "correct-horse-1" not in stored


def test_token_is_stored_hashed(client, db_session):
    token = signup(client)["token"]
    stored = db_session.execute(text("SELECT token_hash FROM access_tokens")).scalar_one()
    assert token not in stored
    assert len(stored) == 64


def test_login_success(client):
    signup(client)
    response = client.post(
        "/api/auth/login", json={"email": "Asha@example.com", "password": "correct-horse-1"}
    )
    assert response.status_code == 200
    assert response.json()["token"].startswith("tg_")


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    signup(client)
    wrong = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "nope-nope"})
    unknown = client.post("/api/auth/login", json={"email": "who@example.com", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_requires_a_token(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Token abc"}).status_code == 401
    assert client.get("/api/me", headers=bearer("tg_not_a_real_token")).status_code == 401


def test_me_returns_the_logged_in_user(client):
    token = signup(client)["token"]
    response = client.get("/api/me", headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["email"] == "asha@example.com"


def test_logout_revokes_the_token(client):
    token = signup(client)["token"]
    assert client.post("/api/auth/logout", headers=bearer(token)).status_code == 204
    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_expired_token_is_rejected(client, db_session):
    token = signup(client)["token"]
    db_session.execute(text("UPDATE access_tokens SET expires_at = now() - interval '1 minute'"))
    db_session.commit()
    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_rate_limit_applies_to_login(client, set_env):
    set_env(rate_limit_enabled="true")
    codes = [
        client.post(
            "/api/auth/login", json={"email": f"a{i}@b.com", "password": "x"}
        ).status_code
        for i in range(21)
    ]
    assert codes[:20] == [401] * 20
    assert codes[20] == 429
