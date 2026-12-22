from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.shop import add, auth, token_for

NUL = "\u0000"


@pytest.fixture
def lenient_client():
    return TestClient(app, raise_server_exceptions=False)


def _calls(token):
    headers = auth(token)
    profile = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 300}
    return {
        "add dish id": lambda c: c.post("/api/cart/items", json={"dish_id": f"D{NUL}001"}, headers=headers),
        "menu restaurant id": lambda c: c.get("/api/restaurants/R%00/menu", headers=headers),
        "place confirmation": lambda c: c.post(
            "/api/orders", json={"confirmation_id": f"cf_{NUL}"}, headers=headers
        ),
        "track order": lambda c: c.get("/api/orders/%00", headers=headers),
        "patch quantity": lambda c: c.patch(
            "/api/cart/items/D%00", json={"quantity": 2}, headers=headers
        ),
        "cancel reason": lambda c: c.post(
            "/api/orders/00000000-0000-0000-0000-000000000000/cancel",
            json={"reason": f"a{NUL}"},
            headers=headers,
        ),
        "profile address": lambda c: c.put(
            "/api/me/profile", json={**profile, "address_line": f"x{NUL}y"}, headers=headers
        ),
        "profile allergen": lambda c: c.put(
            "/api/me/profile", json={**profile, "allergens": [f"pea{NUL}nut"]}, headers=headers
        ),
        "search query": lambda c: c.get("/api/restaurants?q=%00", headers=headers),
        "search cuisine": lambda c: c.get("/api/restaurants?cuisine=%00", headers=headers),
        "signup name": lambda c: c.post(
            "/api/auth/signup",
            json={
                "email": "nul@example.com",
                "password": "correct-horse-1",
                "name": f"A{NUL}b",
                "profile": profile,
            },
        ),
        "login email": lambda c: c.post(
            "/api/auth/login", json={"email": f"a{NUL}@example.com", "password": "x"}
        ),
        "eval allergen": lambda c: c.post(
            "/api/eval/token",
            json={"diet": "nonveg", "allergens": [f"a{NUL}"], "city": "Bengaluru", "budget": 500},
        ),
        "ack code": lambda c: c.post(
            "/api/orders",
            json={"confirmation_id": "cf_x", "acknowledged_warnings": [f"A{NUL}"]},
            headers=headers,
        ),
    }


def test_a_nul_byte_anywhere_never_crashes_the_server(client, lenient_client):
    token = token_for(client)
    for name, call in _calls(token).items():
        response = call(lenient_client)
        assert response.status_code < 500, (name, response.status_code, response.text)


def test_a_rejected_nul_byte_leaves_the_session_usable(client, lenient_client):
    token = token_for(client)
    lenient_client.post("/api/cart/items", json={"dish_id": f"D{NUL}001"}, headers=auth(token))
    assert add(client, token, "D0001").status_code == 200


def test_parallel_replace_cart_adds_across_restaurants_never_see_a_torn_cart(client):
    token = token_for(client)
    dishes = ["D0001", "D0031", "D0061", "D0091", "D0121", "D0151"]

    def attempt(i):
        c = TestClient(app, raise_server_exceptions=False)
        return add(c, token, dishes[i % len(dishes)], replace_cart=True)

    with ThreadPoolExecutor(max_workers=12) as pool:
        responses = list(pool.map(attempt, range(48)))
    assert all(r.status_code == 200 for r in responses), [
        (r.status_code, r.json().get("error")) for r in responses if r.status_code != 200
    ]
    cart = client.get("/api/cart", headers=auth(token)).json()
    assert len({line["dish_id"] for line in cart["items"]}) == 1
    assert all(issue["code"] == "OUT_OF_CITY" for issue in cart["issues"])
