from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.domain.eta import delivery_estimate
from app.main import app
from tests.shop import add, auth, dish_of, token_for


def _cart(client, token):
    response = client.get("/api/cart", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def test_cart_requires_a_token(client):
    assert client.get("/api/cart").status_code == 401
    assert client.post("/api/cart/items", json={"dish_id": "D0001"}).status_code == 401


def test_a_new_cart_is_empty_and_cannot_be_checked_out(client):
    cart = _cart(client, token_for(client))
    assert cart["items"] == [] and cart["total"] == 0 and cart["restaurant"] is None
    assert cart["can_checkout"] is False and cart["eta_minutes"] is None


def test_adding_a_dish_prices_the_cart(client):
    token = token_for(client)
    response = add(client, token, "D0001", 2)
    assert response.status_code == 200
    cart = response.json()
    assert cart["restaurant"]["id"] == "R001"
    assert cart["items"][0]["dish_id"] == "D0001"
    assert cart["items"][0]["quantity"] == 2
    assert cart["items"][0]["line_total"] == 2 * cart["items"][0]["unit_price"]
    assert cart["subtotal"] == cart["total"] == cart["items"][0]["line_total"]
    assert cart["delivery_fee"] == 0
    assert cart["item_count"] == 2
    assert cart["can_checkout"] is True and cart["issues"] == []


def test_adding_the_same_dish_again_increases_the_quantity(client):
    token = token_for(client)
    add(client, token, "D0001", 1)
    cart = add(client, token, "D0001", 2).json()
    assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 3


def test_eta_is_slowest_item_plus_travel(client, db_session):
    token = token_for(client)
    ids = [dish_of(db_session, "R001", i) for i in range(4)]
    cart = None
    for dish_id in ids:
        cart = add(client, token, dish_id).json()
    assert cart is not None
    _, travel = delivery_estimate(
        cart["delivery_address"]["lat"], cart["delivery_address"]["lng"], 13.04221, 77.61355
    )
    assert cart["travel_minutes"] == travel
    assert cart["eta_minutes"] == max(i["prep_minutes"] for i in cart["items"]) + travel


def test_set_quantity_remove_and_clear(client):
    token = token_for(client)
    add(client, token, "D0001", 1)
    add(client, token, "D0002", 1)
    changed = client.patch("/api/cart/items/D0001", json={"quantity": 4}, headers=auth(token)).json()
    assert {i["dish_id"]: i["quantity"] for i in changed["items"]} == {"D0001": 4, "D0002": 1}
    removed = client.delete("/api/cart/items/D0002", headers=auth(token)).json()
    assert [i["dish_id"] for i in removed["items"]] == ["D0001"]
    zeroed = client.patch("/api/cart/items/D0001", json={"quantity": 0}, headers=auth(token)).json()
    assert zeroed["items"] == [] and zeroed["restaurant"] is None
    add(client, token, "D0001")
    assert client.delete("/api/cart", headers=auth(token)).json()["items"] == []


def test_changing_an_item_that_is_not_in_the_cart_is_a_clear_404(client):
    token = token_for(client)
    response = client.patch("/api/cart/items/D0001", json={"quantity": 2}, headers=auth(token))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ITEM_NOT_IN_CART"
    assert client.delete("/api/cart/items/D0001", headers=auth(token)).status_code == 404


def test_unknown_dish_is_a_clear_404(client):
    token = token_for(client)
    response = add(client, token, "D9999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "DISH_NOT_FOUND"


def test_dish_ids_are_case_insensitive(client):
    token = token_for(client)
    assert add(client, token, "d0001").json()["items"][0]["dish_id"] == "D0001"


def test_quantity_limits(client):
    token = token_for(client)
    assert add(client, token, "D0001", 0).status_code == 422
    assert add(client, token, "D0001", 51).status_code == 422
    assert add(client, token, "D0001", 50).status_code == 200
    over = add(client, token, "D0001", 1)
    assert over.status_code == 422 and over.json()["error"]["code"] == "QUANTITY_LIMIT"
    assert client.patch("/api/cart/items/D0001", json={"quantity": 51}, headers=auth(token)).status_code == 422
    assert client.patch("/api/cart/items/D0001", json={"quantity": -1}, headers=auth(token)).status_code == 422


def test_a_cart_holds_one_restaurant_at_a_time(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    other = dish_of(db_session, "R019")
    refused = add(client, token, other)
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "DIFFERENT_RESTAURANT"
    assert [i["dish_id"] for i in _cart(client, token)["items"]] == ["D0001"]
    replaced = add(client, token, other, replace_cart=True).json()
    assert [i["dish_id"] for i in replaced["items"]] == [other]
    assert replaced["restaurant"]["id"] == "R019"


def test_cart_restaurant_always_matches_its_items_after_any_sequence_of_edits(client, db_session):
    token = token_for(client)
    first, second = dish_of(db_session, "R001"), dish_of(db_session, "R019")
    steps = [
        lambda: add(client, token, first),
        lambda: add(client, token, second, replace_cart=True),
        lambda: client.delete(f"/api/cart/items/{second}", headers=auth(token)),
        lambda: add(client, token, first, 2),
        lambda: add(client, token, second, replace_cart=True),
        lambda: client.delete("/api/cart", headers=auth(token)),
        lambda: add(client, token, second),
    ]
    expected_restaurant = [
        "R001", "R019", None, "R001", "R019", None, "R019"
    ]
    for step, restaurant in zip(steps, expected_restaurant, strict=True):
        cart = step().json()
        assert (cart["restaurant"] or {}).get("id") == restaurant
        for item in cart["items"]:
            assert db_session.execute(
                text("SELECT restaurant_id FROM dishes WHERE id = :d"), {"d": item["dish_id"]}
            ).scalar_one() == restaurant


def test_closed_restaurants_refuse_items(client, db_session):
    token = token_for(client)
    response = add(client, token, dish_of(db_session, "R013"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESTAURANT_CLOSED"
    assert _cart(client, token)["items"] == []


def test_a_restaurant_in_another_city_is_flagged_not_silently_accepted(client, db_session):
    token = token_for(client, city="Bengaluru")
    cart = add(client, token, dish_of(db_session, "R002")).json()
    assert cart["can_checkout"] is False
    assert [i["code"] for i in cart["issues"]] == ["OUT_OF_CITY"]


def test_two_users_never_share_a_cart(client):
    first = token_for(client)
    second = token_for(client)
    add(client, first, "D0001", 3)
    assert _cart(client, second)["items"] == []
    add(client, second, "D0002", 1)
    assert [i["dish_id"] for i in _cart(client, first)["items"]] == ["D0001"]
    assert [i["dish_id"] for i in _cart(client, second)["items"]] == ["D0002"]
    client.delete("/api/cart", headers=auth(first))
    assert [i["dish_id"] for i in _cart(client, second)["items"]] == ["D0002"]


def test_parallel_adds_of_one_dish_never_lose_an_update(client):
    token = token_for(client)

    def attempt(_):
        return add(TestClient(app), token, "D0001", 1).status_code

    with ThreadPoolExecutor(max_workers=12) as pool:
        codes = list(pool.map(attempt, range(24)))
    assert set(codes) == {200}
    assert _cart(client, token)["items"][0]["quantity"] == 24


def test_parallel_adds_of_different_dishes_all_land_in_one_cart(client):
    token = token_for(client)
    dishes = ["D0001", "D0002", "D0003", "D0004", "D0005", "D0006"]

    def attempt(i):
        return add(TestClient(app), token, dishes[i % 6], 1).status_code

    with ThreadPoolExecutor(max_workers=12) as pool:
        codes = list(pool.map(attempt, range(24)))
    assert set(codes) == {200}
    cart = _cart(client, token)
    assert cart["item_count"] == 24 and len(cart["items"]) == 6


def test_malformed_bodies_are_422_not_500(client):
    token = token_for(client)
    for body in ({}, {"dish_id": ""}, {"dish_id": 5}, {"dish_id": "D0001", "quantity": "many"}, []):
        assert client.post("/api/cart/items", json=body, headers=auth(token)).status_code == 422
