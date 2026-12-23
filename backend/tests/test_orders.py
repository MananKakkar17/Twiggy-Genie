from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from tests.shop import add, auth, dish_of, order_it, place, preview, token_for, track

SPEED = 6.0


def seconds_for(sim_minutes: float) -> float:
    return sim_minutes * 60 / SPEED


def _count_orders(db_session) -> int:
    return db_session.execute(text("SELECT count(*) FROM orders")).scalar_one()


def test_preview_needs_a_non_empty_cart(client):
    token = token_for(client)
    response = preview(client, token)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CART_EMPTY"


def test_preview_is_read_only_and_describes_the_order(client, db_session):
    token = token_for(client)
    add(client, token, "D0001", 2)
    response = preview(client, token)
    assert response.status_code == 200
    body = response.json()
    assert body["confirmation_id"].startswith("cf_")
    assert body["total"] == body["subtotal"] and body["items"][0]["quantity"] == 2
    assert body["eta_minutes"] > body["travel_minutes"]
    assert body["expires_in_seconds"] == 600
    assert "Nothing has been ordered" in body["message"]
    assert _count_orders(db_session) == 0
    assert client.get("/api/cart", headers=auth(token)).json()["items"]


def test_full_happy_path_creates_one_order_and_empties_the_cart(client, db_session):
    token = token_for(client)
    order = order_it(client, token, "D0001", 2)
    assert order["status"] == "PLACED"
    assert order["restaurant"]["id"] == "R001"
    assert order["items"][0]["quantity"] == 2
    assert order["total"] == order["subtotal"] == order["items"][0]["line_total"]
    assert order["can_cancel"] is True
    assert client.get("/api/cart", headers=auth(token)).json()["items"] == []
    assert _count_orders(db_session) == 1


def test_placing_requires_a_real_confirmation_id(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    for bad in ("cf_made-up", "", "   ", "D0001", "x" * 70):
        response = place(client, token, bad)
        assert response.status_code in (404, 422), (bad, response.text)
    assert place(client, token, "cf_made-up").json()["error"]["code"] == "CONFIRMATION_NOT_FOUND"
    assert client.post("/api/orders", json={}, headers=auth(token)).status_code == 422
    assert _count_orders(db_session) == 0


def test_a_confirmation_can_only_be_used_once(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    assert place(client, token, confirmation).status_code == 201
    add(client, token, "D0001")
    again = place(client, token, confirmation)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "CONFIRMATION_USED"
    assert _count_orders(db_session) == 1


def test_someone_elses_confirmation_is_treated_as_not_found(client, db_session):
    owner = token_for(client)
    thief = token_for(client)
    add(client, owner, "D0001")
    add(client, thief, "D0001")
    confirmation = preview(client, owner).json()["confirmation_id"]
    stolen = place(client, thief, confirmation)
    assert stolen.status_code == 404
    assert stolen.json()["error"]["code"] == "CONFIRMATION_NOT_FOUND"
    assert _count_orders(db_session) == 0
    assert place(client, owner, confirmation).status_code == 201


def test_an_expired_confirmation_is_refused(client, db_session, fake_clock):
    token = token_for(client)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    fake_clock.advance(minutes=9, seconds=59)
    still_ok = preview(client, token)
    assert still_ok.status_code == 200
    fresh = still_ok.json()["confirmation_id"]
    fake_clock.advance(minutes=10, seconds=1)
    expired = place(client, token, fresh)
    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "CONFIRMATION_EXPIRED"
    assert place(client, token, confirmation).status_code in (409, 410)
    assert _count_orders(db_session) == 0


def test_changing_the_cart_after_preview_invalidates_the_confirmation(client, db_session):
    token = token_for(client)
    add(client, token, "D0001", 1)
    confirmation = preview(client, token).json()["confirmation_id"]
    add(client, token, "D0001", 1)
    changed = place(client, token, confirmation)
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "CART_CHANGED"
    assert _count_orders(db_session) == 0
    refreshed = preview(client, token).json()["confirmation_id"]
    assert place(client, token, refreshed).status_code == 201


def test_putting_the_cart_back_makes_the_confirmation_valid_again(client):
    token = token_for(client)
    add(client, token, "D0001", 1)
    confirmation = preview(client, token).json()["confirmation_id"]
    client.patch("/api/cart/items/D0001", json={"quantity": 3}, headers=auth(token))
    assert place(client, token, confirmation).status_code == 409
    client.patch("/api/cart/items/D0001", json={"quantity": 1}, headers=auth(token))
    assert place(client, token, confirmation).status_code == 201


def test_changing_the_address_after_preview_invalidates_the_confirmation(client):
    token = token_for(client, city="Mumbai")
    add(client, token, "D0026", 1)
    confirmation = preview(client, token).json()["confirmation_id"]
    profile = client.get("/api/me", headers=auth(token)).json()["profile"]
    moved = client.put(
        "/api/me/profile",
        json={**profile, "locality": "Powai", "lat": None, "lng": None},
        headers=auth(token),
    )
    assert moved.status_code == 200, moved.text
    assert place(client, token, confirmation).json()["error"]["code"] == "CART_CHANGED"


def test_a_newer_preview_replaces_the_older_one(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    first = preview(client, token).json()["confirmation_id"]
    second = preview(client, token).json()["confirmation_id"]
    assert first != second
    assert place(client, token, first).status_code == 410
    assert place(client, token, second).status_code == 201
    assert _count_orders(db_session) == 1


def test_a_restaurant_that_closes_after_preview_blocks_placement(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]
    db_session.execute(text("UPDATE restaurants SET is_open = false WHERE id = 'R001'"))
    db_session.commit()
    try:
        blocked = place(client, token, confirmation)
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "RESTAURANT_CLOSED"
        assert _count_orders(db_session) == 0
    finally:
        db_session.execute(text("UPDATE restaurants SET is_open = true WHERE id = 'R001'"))
        db_session.commit()


def test_out_of_city_carts_cannot_be_previewed(client, db_session):
    token = token_for(client, city="Bengaluru")
    add(client, token, dish_of(db_session, "R002"))
    response = preview(client, token)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OUT_OF_CITY"


def test_parallel_placements_with_one_confirmation_make_exactly_one_order(client, db_session):
    token = token_for(client)
    add(client, token, "D0001")
    confirmation = preview(client, token).json()["confirmation_id"]

    def attempt(_):
        return place(TestClient(app), token, confirmation).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(attempt, range(8)))
    assert codes.count(201) == 1, codes
    assert set(codes) <= {201, 409, 404}
    assert _count_orders(db_session) == 1


def test_lifecycle_walks_through_every_status_on_the_clock(client, fake_clock):
    token = token_for(client)
    order = order_it(client, token)
    eta = order["eta_minutes"]
    assert order["simulation_speed"] == SPEED

    base = fake_clock.current

    def status_after(seconds):
        fake_clock.current = base + timedelta(seconds=seconds)
        return track(client, token, order["id"]).json()

    assert status_after(0)["status"] == "PLACED"
    assert status_after(9)["status"] == "PLACED"
    assert status_after(10)["status"] == "ACCEPTED"
    assert status_after(20)["status"] == "PREPARING"
    assert status_after(seconds_for(10) - 1)["status"] == "PREPARING"
    assert status_after(seconds_for(10))["status"] == "OUT_FOR_DELIVERY"
    assert status_after(seconds_for(eta) - 1)["status"] == "OUT_FOR_DELIVERY"
    done = status_after(seconds_for(eta))
    assert done["status"] == "DELIVERED"
    assert [e["status"] for e in done["history"]] == [
        "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"
    ]
    assert done["eta_minutes_remaining"] == 0 and done["can_cancel"] is False
    assert status_after(10**6)["status"] == "DELIVERED"


def test_eta_remaining_counts_down_and_delivery_time_is_stable(client, fake_clock):
    token = token_for(client)
    order = order_it(client, token)
    start = track(client, token, order["id"]).json()
    assert start["eta_minutes_remaining"] == start["eta_minutes"]
    fake_clock.advance(seconds=seconds_for(order["eta_minutes"] / 2))
    middle = track(client, token, order["id"]).json()
    assert 0 < middle["eta_minutes_remaining"] < start["eta_minutes_remaining"]
    assert middle["estimated_delivery_at"] == start["estimated_delivery_at"]


def test_the_stored_status_is_kept_in_step_when_tracked(client, db_session, fake_clock):
    token = token_for(client)
    order = order_it(client, token)
    fake_clock.advance(seconds=25)
    track(client, token, order["id"])
    stored = db_session.execute(text("SELECT status FROM orders")).scalar_one()
    assert stored == "PREPARING"


def test_cancelling_is_allowed_early_and_refused_late(client, fake_clock):
    token = token_for(client)
    early = order_it(client, token)
    cancelled = client.post(
        f"/api/orders/{early['id']}/cancel", json={"reason": "changed my mind"}, headers=auth(token)
    )
    assert cancelled.status_code == 200
    body = cancelled.json()
    assert body["status"] == "CANCELLED" and body["can_cancel"] is False
    assert body["cancel_reason"] == "changed my mind"
    assert [e["status"] for e in body["history"]] == ["PLACED", "CANCELLED"]
    fake_clock.advance(days=1)
    later = track(client, token, early["id"]).json()
    assert later["status"] == "CANCELLED" and later["eta_minutes_remaining"] == 0

    preparing = order_it(client, token)
    fake_clock.advance(seconds=25)
    assert client.post(f"/api/orders/{preparing['id']}/cancel", headers=auth(token)).status_code == 200

    out = order_it(client, token)
    fake_clock.advance(seconds=seconds_for(10))
    refused = client.post(f"/api/orders/{out['id']}/cancel", headers=auth(token))
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "CANNOT_CANCEL"
    assert "OUT_FOR_DELIVERY" in refused.json()["error"]["message"]
    fake_clock.advance(days=1)
    assert client.post(f"/api/orders/{out['id']}/cancel", headers=auth(token)).status_code == 409


def test_cancelling_twice_is_refused(client):
    token = token_for(client)
    order = order_it(client, token)
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=auth(token)).status_code == 200
    again = client.post(f"/api/orders/{order['id']}/cancel", headers=auth(token))
    assert again.status_code == 409 and "CANCELLED" in again.json()["error"]["message"]


def test_orders_are_private_to_their_owner(client):
    owner = token_for(client)
    other = token_for(client)
    order = order_it(client, owner)
    assert track(client, other, order["id"]).status_code == 404
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=auth(other)).status_code == 404
    assert client.get("/api/orders", headers=auth(other)).json()["count"] == 0
    assert client.get("/api/orders", headers=auth(owner)).json()["count"] == 1
    assert track(client, owner, order["id"]).json()["status"] == "PLACED"


def test_unknown_and_malformed_order_ids_are_404(client):
    token = token_for(client)
    for order_id in ("00000000-0000-0000-0000-000000000000", "abc", "1", "D0001"):
        response = track(client, token, order_id)
        assert response.status_code == 404, order_id
        assert response.json()["error"]["code"] == "ORDER_NOT_FOUND"
        assert client.post(f"/api/orders/{order_id}/cancel", headers=auth(token)).status_code == 404


def test_order_list_is_newest_first(client, fake_clock):
    token = token_for(client)
    first = order_it(client, token)
    fake_clock.advance(minutes=1)
    second = order_it(client, token, "D0002")
    listed = client.get("/api/orders", headers=auth(token)).json()
    assert [o["id"] for o in listed["orders"]] == [second["id"], first["id"]]
    assert client.get("/api/orders", params={"limit": 0}, headers=auth(token)).status_code == 422


def test_order_keeps_a_price_snapshot_even_if_the_menu_changes(client, db_session):
    token = token_for(client)
    order = order_it(client, token, "D0001", 2)
    paid = order["items"][0]["unit_price"]
    db_session.execute(text("UPDATE dishes SET price = price + 100 WHERE id = 'D0001'"))
    db_session.commit()
    try:
        assert track(client, token, order["id"]).json()["items"][0]["unit_price"] == paid
    finally:
        db_session.execute(text("UPDATE dishes SET price = price - 100 WHERE id = 'D0001'"))
        db_session.commit()


def test_a_big_group_order_is_priced_as_quantity_times_price(client, db_session):
    token = token_for(client, city="Pune", diet="veg")
    dish_id = db_session.execute(
        text(
            "SELECT d.id FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id "
            "WHERE r.city = 'Pune' AND r.is_open AND d.veg_type = 'veg' AND d.price >= 200 "
            "ORDER BY d.id LIMIT 1"
        )
    ).scalar_one()
    cart = add(client, token, dish_id, 10).json()
    assert cart["total"] == 10 * cart["items"][0]["unit_price"] >= 2000
    assert cart["can_checkout"] is True


def _placed(client, token):
    from tests.shop import add, place, preview

    add(client, token, "D0001")
    return place(client, token, preview(client, token).json()["confirmation_id"]).json()


def test_an_order_can_be_found_by_the_short_id_shown_in_chat(client):
    from tests.shop import auth, token_for

    token = token_for(client)
    order = _placed(client, token)
    short = order["id"][:8]
    for candidate in (
        short,
        f"#{short}",
        short.upper(),
        order["id"][:13],
        order["id"].replace("-", ""),
    ):
        response = client.get(f"/api/orders/{candidate.replace('#', '%23')}", headers=auth(token))
        assert response.status_code == 200, candidate
        assert response.json()["id"] == order["id"]


def test_short_ids_are_user_scoped_and_must_be_long_enough(client):
    from tests.shop import auth, token_for

    token, other = token_for(client), token_for(client)
    order = _placed(client, token)
    short = order["id"][:8]
    assert client.get(f"/api/orders/{short}", headers=auth(other)).status_code == 404
    for bad in (order["id"][:5], "abcdef", "zzzzzzzz", "%25%25%25%25%25%25", "g" * 8):
        assert client.get(f"/api/orders/{bad}", headers=auth(token)).status_code == 404, bad
    cancelled = client.post(f"/api/orders/{short}/cancel", json={}, headers=auth(token))
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
