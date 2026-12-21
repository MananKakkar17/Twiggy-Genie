import pytest
from sqlalchemy import text

from app.services.auth import authenticate
from tests.helpers import bearer


def _token(client, **body):
    response = client.post("/api/eval/token", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_response_is_exactly_a_token(client):
    data = _token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    assert list(data) == ["token"]
    assert data["token"].startswith("tg_")


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_token_carries_the_requested_profile(client, diet):
    token = _token(client, diet=diet, allergens=["gluten", "soy"], city="Delhi", budget=350)["token"]
    me = client.get("/api/me", headers=bearer(token)).json()
    assert me["is_eval"] is True
    assert me["profile"]["diet"] == diet
    assert me["profile"]["allergens"] == ["gluten", "soy"]
    assert me["profile"]["city"] == "Delhi"
    assert me["profile"]["budget"] == 350


def test_each_call_creates_a_fresh_user(client):
    first = _token(client, diet="veg", city="Pune")["token"]
    second = _token(client, diet="veg", city="Pune")["token"]
    assert first != second
    id_one = client.get("/api/me", headers=bearer(first)).json()["id"]
    id_two = client.get("/api/me", headers=bearer(second)).json()["id"]
    assert id_one != id_two


def test_empty_body_uses_safe_defaults(client):
    token = client.post("/api/eval/token").json()["token"]
    profile = client.get("/api/me", headers=bearer(token)).json()["profile"]
    assert profile["diet"] == "veg"
    assert profile["city"] == "Bengaluru"
    assert profile["allergens"] == []


def test_alternative_spellings_are_accepted(client):
    token = _token(client, diet="Non-Veg", allergens=["Shellfish", "tree nut"], city="Chennai")["token"]
    profile = client.get("/api/me", headers=bearer(token)).json()["profile"]
    assert profile["diet"] == "nonveg"
    assert profile["allergens"] == ["shellfish", "tree_nut"]


@pytest.mark.parametrize(
    ("allergens", "expected"),
    [
        (None, []),
        ("peanut", ["peanut"]),
        ("peanut, Soy ,", ["peanut", "soy"]),
        ([], []),
    ],
)
def test_allergens_can_be_null_a_string_or_a_list(client, allergens, expected):
    token = _token(client, diet="veg", city="Pune", allergens=allergens)["token"]
    profile = client.get("/api/me", headers=bearer(token)).json()["profile"]
    assert profile["allergens"] == expected


@pytest.mark.parametrize(
    ("budget", "expected"),
    [(500, 500), ("500", 500), (500.0, 500), (499.5, 500), (None, 500)],
)
def test_budget_is_forgiving_about_type(client, budget, expected):
    token = _token(client, diet="veg", city="Pune", budget=budget)["token"]
    profile = client.get("/api/me", headers=bearer(token)).json()["profile"]
    assert profile["budget"] == expected


def test_null_diet_and_city_fall_back_to_defaults(client):
    token = _token(client, diet=None, city=None)["token"]
    profile = client.get("/api/me", headers=bearer(token)).json()["profile"]
    assert (profile["diet"], profile["city"]) == ("veg", "Bengaluru")


def test_too_many_allergens_are_rejected(client):
    response = client.post(
        "/api/eval/token", json={"city": "Pune", "allergens": [f"a{i}" for i in range(31)]}
    )
    assert response.status_code == 422


def test_an_absurdly_long_allergen_name_is_rejected(client):
    response = client.post("/api/eval/token", json={"city": "Pune", "allergens": ["x" * 51]})
    assert response.status_code == 422


def test_budget_zero_or_negative_is_still_rejected(client):
    for budget in (0, -5):
        assert client.post("/api/eval/token", json={"budget": budget}).status_code == 422


def test_unknown_city_is_a_clear_422(client):
    response = client.post("/api/eval/token", json={"diet": "veg", "city": "Atlantis"})
    assert response.status_code == 422


def test_eval_users_have_no_password_so_cannot_log_in(client, db_session):
    token = _token(client, diet="veg", city="Pune")["token"]
    email = client.get("/api/me", headers=bearer(token)).json()["email"]
    assert db_session.execute(
        text("SELECT password_hash FROM users WHERE email = :e"), {"e": email}
    ).scalar_one() is None
    assert authenticate(db_session, email, "anything-at-all") is None
    response = client.post("/api/auth/login", json={"email": email, "password": "anything-at-all"})
    assert response.status_code in (401, 422)


def test_eval_endpoint_is_rate_limited(client, set_env):
    set_env(rate_limit_enabled="true")
    codes = [client.post("/api/eval/token", json={}).status_code for _ in range(121)]
    assert codes[:120] == [200] * 120
    assert codes[120] == 429
