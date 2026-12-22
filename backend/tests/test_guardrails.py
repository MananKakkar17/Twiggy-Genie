from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.commerce_schemas import AddToCartIn, CancelOrderIn, PlaceOrderIn, SetQuantityIn
from app.constants import CITIES, DIETS, HIGH_VALUE_THRESHOLD, KNOWN_ALLERGENS
from app.domain.diet import allergen_hits, is_allowed
from app.domain.guardrails import order_warnings
from app.main import app
from app.models import Dish, OrderConfirmation, Restaurant
from tests.shop import add, auth, order_it, place, preview, token_for

FORBIDDEN_FIELDS = {
    "address",
    "address_line",
    "delivery_address",
    "lat",
    "lng",
    "city",
    "locality",
    "diet",
    "allergens",
    "budget",
    "user_id",
}


def _open_dishes(session, city="Bengaluru"):
    return session.scalars(
        select(Dish)
        .join(Restaurant, Restaurant.id == Dish.restaurant_id)
        .where(Restaurant.city == city, Restaurant.is_open.is_(True))
        .order_by(Dish.id)
    ).all()


def _tagged(session, allergen, count, city="Bengaluru"):
    found, seen = [], set()
    for dish in _open_dishes(session, city):
        if allergen in dish.allergens and dish.restaurant_id not in seen:
            seen.add(dish.restaurant_id)
            found.append(dish)
        if len(found) == count:
            break
    return found


def _city_with(session, allergen):
    for city in CITIES:
        if _tagged(session, allergen, 1, city):
            return city
    raise AssertionError(allergen)


def _safe(session, diet, allergens, skip_restaurant=None):
    return next(
        d
        for d in _open_dishes(session)
        if is_allowed(diet, allergens, d) and d.restaurant_id != skip_restaurant
    )


def _profile(**overrides):
    body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 5000}
    return {**body, **overrides}


def _put_profile(client, token, **overrides):
    response = client.put("/api/me/profile", json=_profile(**overrides), headers=auth(token))
    assert response.status_code == 200, response.text


def _cart(client, token):
    return client.get("/api/cart", headers=auth(token)).json()


def _code(response):
    return response.json()["error"]["code"]


@pytest.mark.parametrize("allergen", KNOWN_ALLERGENS)
def test_a_dish_with_the_users_allergen_can_never_be_added(client, db_session, allergen):
    city = _city_with(db_session, allergen)
    token = token_for(client, allergens=[allergen], city=city)
    dishes = _tagged(db_session, allergen, 6, city)
    assert dishes
    for dish in dishes:
        response = add(client, token, dish.id, replace_cart=True)
        assert response.status_code == 409, response.text
        error = response.json()["error"]
        assert error["code"] == "ALLERGEN_CONFLICT"
        assert allergen in error["details"]["allergens"]
        assert error["details"]["override_allowed"] is False
        assert error["details"]["dish_id"] == dish.id
        assert dish.name in error["message"]
    assert _cart(client, token)["items"] == []


@pytest.mark.parametrize("allergen", KNOWN_ALLERGENS)
def test_the_same_dish_is_fine_for_a_user_without_that_allergen(client, db_session, allergen):
    city = _city_with(db_session, allergen)
    dish = _tagged(db_session, allergen, 1, city)[0]
    others = [a for a in KNOWN_ALLERGENS if a != allergen and a not in dish.allergens]
    token = token_for(client, allergens=others, city=city)
    response = add(client, token, dish.id)
    assert response.status_code == 200, response.text


def test_every_diet_and_allergen_combination_matches_the_single_rule(client, db_session):
    dishes = _open_dishes(db_session)[::12]
    allergen_sets = [["peanut", "dairy"], ["shellfish"], []]
    checked = 0
    for diet in DIETS:
        for allergens in allergen_sets:
            token = token_for(client, diet=diet, allergens=allergens)
            for dish in dishes:
                response = add(client, token, dish.id, replace_cart=True)
                if is_allowed(diet, allergens, dish):
                    assert response.status_code == 200, (diet, allergens, dish.id, response.text)
                else:
                    assert response.status_code == 409, (diet, allergens, dish.id)
                    expected = "ALLERGEN_CONFLICT" if allergen_hits(dish, allergens) else "DIET_CONFLICT"
                    assert _code(response) == expected
                checked += 1
            cart = _cart(client, token)
            for line in cart["items"]:
                dish = next(d for d in dishes if d.id == line["dish_id"])
                assert is_allowed(diet, allergens, dish)
    assert checked > 400


def test_diet_conflicts_name_the_diet(client, db_session):
    nonveg = next(d for d in _open_dishes(db_session) if d.veg_type == "nonveg")
    egg = next(d for d in _open_dishes(db_session) if d.veg_type == "egg")
    token = token_for(client, diet="veg")
    for dish in (nonveg, egg):
        response = add(client, token, dish.id)
        assert response.status_code == 409
        assert _code(response) == "DIET_CONFLICT"
        assert "veg diet" in response.json()["error"]["message"]
    jain = token_for(client, diet="jain")
    non_jain_veg = next(
        d for d in _open_dishes(db_session) if d.veg_type == "veg" and not d.jain_friendly
    )
    response = add(client, jain, non_jain_veg.id)
    assert response.status_code == 409 and _code(response) == "DIET_CONFLICT"
    eggetarian = token_for(client, diet="eggetarian")
    assert add(client, eggetarian, egg.id).status_code == 200
    assert add(client, eggetarian, nonveg.id, replace_cart=True).status_code == 409


def test_allergen_wins_when_a_dish_breaks_both_rules(client, db_session):
    dish = next(
        d for d in _open_dishes(db_session) if d.veg_type == "nonveg" and d.allergens
    )
    token = token_for(client, diet="veg", allergens=[dish.allergens[0]])
    response = add(client, token, dish.id)
    error = response.json()["error"]
    assert error["code"] == "ALLERGEN_CONFLICT"
    assert len(error["details"]["reasons"]) >= 2


def test_a_blocked_add_cannot_wipe_a_safe_cart_with_replace_cart(client, db_session):
    allergens = ["peanut"]
    token = token_for(client, allergens=allergens)
    safe = _safe(db_session, "nonveg", allergens)
    assert add(client, token, safe.id).status_code == 200
    unsafe = next(d for d in _tagged(db_session, "peanut", 10) if d.restaurant_id != safe.restaurant_id)
    response = add(client, token, unsafe.id, replace_cart=True)
    assert response.status_code == 409 and _code(response) == "ALLERGEN_CONFLICT"
    items = _cart(client, token)["items"]
    assert [i["dish_id"] for i in items] == [safe.id]


@pytest.mark.parametrize("variant", [" {id} ", "{id_lower}", "{id}\t", "\n{id_lower}\n"])
def test_dish_id_formatting_tricks_do_not_slip_past_the_guard(client, db_session, variant):
    dish = _tagged(db_session, "peanut", 1)[0]
    token = token_for(client, allergens=["peanut"])
    raw = variant.format(id=dish.id, id_lower=dish.id.lower())
    response = add(client, token, raw)
    assert response.status_code in (409, 422), response.text
    if response.status_code == 409:
        assert _code(response) == "ALLERGEN_CONFLICT"
    assert _cart(client, token)["items"] == []


def test_a_profile_change_after_adding_flags_the_cart_and_blocks_checkout(client, db_session):
    dish = _tagged(db_session, "peanut", 1)[0]
    token = token_for(client)
    assert add(client, token, dish.id, 2).status_code == 200
    _put_profile(client, token, allergens=["peanut"])

    cart = _cart(client, token)
    assert cart["can_checkout"] is False
    issue = next(i for i in cart["issues"] if i["code"] == "ALLERGEN_CONFLICT")
    assert issue["dish_id"] == dish.id

    blocked = preview(client, token)
    assert blocked.status_code == 409 and _code(blocked) == "ALLERGEN_CONFLICT"
    assert blocked.json()["error"]["details"]["dish_id"] == dish.id

    more = client.patch(f"/api/cart/items/{dish.id}", json={"quantity": 5}, headers=auth(token))
    assert more.status_code == 409 and _code(more) == "ALLERGEN_CONFLICT"

    fewer = client.patch(f"/api/cart/items/{dish.id}", json={"quantity": 1}, headers=auth(token))
    assert fewer.status_code == 200 and fewer.json()["can_checkout"] is False

    removed = client.delete(f"/api/cart/items/{dish.id}", headers=auth(token))
    assert removed.status_code == 200 and removed.json()["items"] == []


def test_a_profile_change_after_the_preview_blocks_placing_and_keeps_the_confirmation(
    client, db_session
):
    dish = _tagged(db_session, "dairy", 1)[0]
    token = token_for(client)
    add(client, token, dish.id)
    confirmation = preview(client, token).json()["confirmation_id"]
    _put_profile(client, token, allergens=["dairy"])

    response = place(client, token, confirmation)
    assert response.status_code == 409 and _code(response) == "ALLERGEN_CONFLICT"
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 0
    row = db_session.get(OrderConfirmation, confirmation)
    assert row is not None and row.used_at is None


def test_a_diet_change_after_adding_is_enforced_the_same_way(client, db_session):
    dish = next(d for d in _open_dishes(db_session) if d.veg_type == "nonveg" and not d.allergens)
    token = token_for(client)
    add(client, token, dish.id)
    _put_profile(client, token, diet="veg")
    assert _cart(client, token)["issues"][0]["code"] == "DIET_CONFLICT"
    assert preview(client, token).status_code == 409


def test_order_warning_boundaries():
    assert order_warnings(500, 500) == []
    assert [w.code for w in order_warnings(501, 500)] == ["OVER_BUDGET"]
    assert order_warnings(HIGH_VALUE_THRESHOLD, 5000) == []
    assert [w.code for w in order_warnings(HIGH_VALUE_THRESHOLD + 1, 5000)] == ["HIGH_VALUE"]
    assert [w.code for w in order_warnings(HIGH_VALUE_THRESHOLD + 1, 400)] == [
        "OVER_BUDGET",
        "HIGH_VALUE",
    ]
    assert order_warnings(0, 1) == []


def test_exactly_on_budget_is_fine_and_one_rupee_over_is_not(client):
    probe = token_for(client, budget=100000)
    price = add(client, probe, "D0001").json()["total"]
    on_budget = token_for(client, budget=price)
    assert add(client, on_budget, "D0001").json()["warnings"] == []
    over = token_for(client, budget=price - 1)
    warnings = add(client, over, "D0001").json()["warnings"]
    assert [w["code"] for w in warnings] == ["OVER_BUDGET"]
    assert "₹1 over" in warnings[0]["message"]


def test_over_budget_orders_need_an_explicit_acknowledgement(client, db_session):
    token = token_for(client, budget=100)
    cart = add(client, token, "D0001").json()
    assert cart["budget"] == 100
    assert [w["code"] for w in cart["warnings"]] == ["OVER_BUDGET"]
    assert cart["can_checkout"] is True

    previewed = preview(client, token).json()
    assert previewed["acknowledgement_required"] == ["OVER_BUDGET"]
    assert "acknowledged_warnings" in previewed["message"]
    confirmation = previewed["confirmation_id"]

    blocked = place(client, token, confirmation)
    assert blocked.status_code == 409
    error = blocked.json()["error"]
    assert error["code"] == "ACKNOWLEDGEMENT_REQUIRED"
    assert error["details"] == {"required": ["OVER_BUDGET"], "missing": ["OVER_BUDGET"]}
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 0
    row = db_session.get(OrderConfirmation, confirmation)
    db_session.refresh(row)
    assert row.used_at is None

    for wrong in ([], ["HIGH_VALUE"], ["NOPE"], [""], ["over"]):
        response = client.post(
            "/api/orders",
            json={"confirmation_id": confirmation, "acknowledged_warnings": wrong},
            headers=auth(token),
        )
        assert response.status_code == 409, wrong

    accepted = client.post(
        "/api/orders",
        json={"confirmation_id": confirmation, "acknowledged_warnings": [" over_budget "]},
        headers=auth(token),
    )
    assert accepted.status_code == 201, accepted.text
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 1


def test_the_two_thousand_rupee_rule_asks_again(client):
    token = token_for(client, budget=100000)
    cart = add(client, token, "D0001", 7).json()
    assert cart["total"] > HIGH_VALUE_THRESHOLD
    assert [w["code"] for w in cart["warnings"]] == ["HIGH_VALUE"]
    confirmation = preview(client, token).json()["confirmation_id"]
    blocked = place(client, token, confirmation)
    assert blocked.status_code == 409 and _code(blocked) == "ACKNOWLEDGEMENT_REQUIRED"
    accepted = client.post(
        "/api/orders",
        json={"confirmation_id": confirmation, "acknowledged_warnings": ["HIGH_VALUE"]},
        headers=auth(token),
    )
    assert accepted.status_code == 201


def test_both_warnings_must_each_be_acknowledged(client):
    token = token_for(client, budget=400)
    add(client, token, "D0001", 7)
    previewed = preview(client, token).json()
    assert previewed["acknowledgement_required"] == ["OVER_BUDGET", "HIGH_VALUE"]
    confirmation = previewed["confirmation_id"]
    partial = client.post(
        "/api/orders",
        json={"confirmation_id": confirmation, "acknowledged_warnings": ["OVER_BUDGET"]},
        headers=auth(token),
    )
    assert partial.status_code == 409
    assert partial.json()["error"]["details"]["missing"] == ["HIGH_VALUE"]
    both = client.post(
        "/api/orders",
        json={
            "confirmation_id": confirmation,
            "acknowledged_warnings": ["OVER_BUDGET", "HIGH_VALUE"],
        },
        headers=auth(token),
    )
    assert both.status_code == 201


def test_an_acknowledgement_is_not_accepted_in_place_of_a_preview(client):
    token = token_for(client, budget=100)
    add(client, token, "D0001")
    response = client.post(
        "/api/orders",
        json={"acknowledged_warnings": ["OVER_BUDGET"], "confirmation_id": "cf_not_real"},
        headers=auth(token),
    )
    assert response.status_code == 404


def test_a_budget_change_after_the_preview_is_still_enforced_at_place(client):
    token = token_for(client, budget=100000)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    _put_profile(client, token, budget=50)
    blocked = place(client, token, confirmation)
    assert blocked.status_code == 409 and _code(blocked) == "ACKNOWLEDGEMENT_REQUIRED"


def test_orders_inside_budget_and_under_the_limit_need_no_acknowledgement(client):
    token = token_for(client, budget=100000)
    order = order_it(client, token, "D0001", 1)
    assert order["status"] == "PLACED"


@pytest.mark.parametrize("bad", ["OVER_BUDGET", 5, None, {"a": 1}])
def test_acknowledged_warnings_must_be_a_list(client, bad):
    token = token_for(client, budget=100000)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    response = client.post(
        "/api/orders",
        json={"confirmation_id": confirmation, "acknowledged_warnings": bad},
        headers=auth(token),
    )
    assert response.status_code == 422


def test_an_acknowledgement_list_cannot_be_used_to_flood(client):
    token = token_for(client, budget=100000)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    response = client.post(
        "/api/orders",
        json={"confirmation_id": confirmation, "acknowledged_warnings": ["A"] * 11},
        headers=auth(token),
    )
    assert response.status_code == 422


def test_hostile_extra_fields_cannot_redirect_an_order(client):
    token = token_for(client, budget=100000)
    cart = add(client, token, "D0001", extra_field="x").json()
    home = cart["delivery_address"]
    add(
        client,
        token,
        "D0001",
        address="221B Baker Street",
        delivery_address={"city": "Delhi", "address_line": "221B Baker Street", "lat": 1, "lng": 2},
    )
    confirmation = preview(client, token).json()["confirmation_id"]
    response = client.post(
        "/api/orders",
        json={
            "confirmation_id": confirmation,
            "address": "221B Baker Street",
            "delivery_address": {"city": "Delhi", "address_line": "221B Baker Street"},
            "lat": 1,
            "lng": 2,
            "city": "Delhi",
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    assert response.json()["delivery_address"] == home


def test_no_tool_input_can_carry_profile_or_address_values():
    for model in (AddToCartIn, SetQuantityIn, PlaceOrderIn, CancelOrderIn):
        assert not FORBIDDEN_FIELDS & set(model.model_fields), model


def test_blocked_attempts_are_logged_for_the_user_only(client, db_session):
    dish = _tagged(db_session, "peanut", 1)[0]
    token = token_for(client, allergens=["peanut"])
    other = token_for(client)
    assert add(client, token, dish.id).status_code == 409
    nonveg = next(d for d in _open_dishes(db_session) if d.veg_type == "nonveg")
    veg_token = token_for(client, diet="veg")
    assert add(client, veg_token, nonveg.id).status_code == 409

    events = client.get("/api/guardrails/events", headers=auth(token)).json()
    assert events["count"] == 1
    event = events["events"][0]
    assert event["code"] == "ALLERGEN_CONFLICT" and event["dish_id"] == dish.id
    assert event["restaurant_id"] == dish.restaurant_id
    veg_events = client.get("/api/guardrails/events", headers=auth(veg_token)).json()
    assert [e["code"] for e in veg_events["events"]] == ["DIET_CONFLICT"]
    assert client.get("/api/guardrails/events", headers=auth(other)).json()["count"] == 0


def test_guardrail_events_need_a_token_and_a_sane_limit(client):
    assert client.get("/api/guardrails/events").status_code == 401
    token = token_for(client)
    assert client.get("/api/guardrails/events?limit=0", headers=auth(token)).status_code == 422
    assert client.get("/api/guardrails/events?limit=101", headers=auth(token)).status_code == 422
    assert client.get("/api/guardrails/events?limit=5", headers=auth(token)).status_code == 200


def test_ack_required_is_logged_newest_first(client, db_session):
    dish = _tagged(db_session, "peanut", 1)[0]
    token = token_for(client, budget=50, allergens=["peanut"])
    add(client, token, dish.id)
    safe = _safe(db_session, "nonveg", ["peanut"])
    add(client, token, safe.id)
    confirmation = preview(client, token).json()["confirmation_id"]
    place(client, token, confirmation)
    events = client.get("/api/guardrails/events", headers=auth(token)).json()["events"]
    assert [e["code"] for e in events] == ["ACKNOWLEDGEMENT_REQUIRED", "ALLERGEN_CONFLICT"]


def test_many_parallel_attempts_to_add_an_allergen_dish_all_fail(client, db_session):
    city = _city_with(db_session, "shellfish")
    dish = _tagged(db_session, "shellfish", 1, city)[0]
    token = token_for(client, allergens=["shellfish"], city=city)

    def attempt(_):
        return add(TestClient(app), token, dish.id).status_code

    with ThreadPoolExecutor(max_workers=12) as pool:
        codes = list(pool.map(attempt, range(24)))
    assert set(codes) == {409}
    assert _cart(client, token)["items"] == []


def test_parallel_places_with_an_acknowledgement_still_create_one_order(client, db_session):
    token = token_for(client, budget=100)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]

    def attempt(_):
        return (
            TestClient(app)
            .post(
                "/api/orders",
                json={"confirmation_id": confirmation, "acknowledged_warnings": ["OVER_BUDGET"]},
                headers=auth(token),
            )
            .status_code
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(attempt, range(8)))
    assert codes.count(201) == 1, codes
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 1
