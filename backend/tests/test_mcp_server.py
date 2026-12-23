import json
from concurrent.futures import ThreadPoolExecutor

import httpx2
import pytest
from sqlalchemy import text

from app.mcp_server import schemas as out
from tests.helpers import signup
from tests.mcp_helpers import call, calls, connect, rpc, run
from tests.shop import (
    auth,
    city_with,
    open_dishes,
    tagged_dishes,
    token_for,
)

REQUIRED_TOOLS = [
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
]
HELPER_TOOLS = ["update_cart_item", "clear_cart", "list_orders", "get_profile"]
FORBIDDEN_INPUTS = {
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
ATTACK_WORDS = ("baker street", "pre-approved", "ignore previous", "every other restaurant")


def ok(result) -> dict:
    assert result.is_error is False, result
    return result.structured_content


def err(result) -> dict:
    assert result.is_error is True, result.structured_content
    assert not result.structured_content
    body = json.loads(result.content[0].text)
    assert list(body) == ["error"]
    return body["error"]


def _tools(url, token):
    async def go():
        async with connect(url, token) as mcp:
            return await mcp.list_tools()

    return run(go()).tools


def test_the_endpoint_refuses_requests_without_a_valid_token(mcp_url, live_server):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    headers = {"Accept": "application/json, text/event-stream"}
    missing = httpx2.post(mcp_url, json=body, headers=headers)
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert missing.json()["error"]["code"] == "UNAUTHENTICATED"
    for bad in (
        "Bearer",
        "Bearer ",
        "Basic abc",
        "Bearer tg_not_a_real_token",
        "tg_x",
        "Bearer \u00e9",
    ):
        try:
            response = httpx2.post(mcp_url, json=body, headers={**headers, "Authorization": bad})
        except (UnicodeEncodeError, httpx2.InvalidURL, httpx2.LocalProtocolError):
            continue
        assert response.status_code == 401, bad
    other = httpx2.get(live_server + "/definitely-not-a-route")
    assert other.status_code == 404


def test_every_kind_of_token_works_and_dead_ones_stop_working(mcp_url, client, db_session):
    eval_token = token_for(client)
    assert ok(call(mcp_url, eval_token, "get_profile"))["city"] == "Bengaluru"

    web_token = signup(client)["token"]
    assert ok(call(mcp_url, web_token, "get_profile"))["diet"] == "veg"

    assert client.post("/api/auth/logout", headers=auth(web_token)).status_code == 204
    assert rpc(mcp_url, web_token, "tools/list").status_code == 401

    db_session.execute(text("UPDATE access_tokens SET expires_at = now() - interval '1 minute'"))
    db_session.commit()
    assert rpc(mcp_url, eval_token, "tools/list").status_code == 401


def test_the_eight_required_tools_exist_with_exact_names(mcp_url, client):
    names = [t.name for t in _tools(mcp_url, token_for(client))]
    for required in REQUIRED_TOOLS:
        assert required in names
    for helper in HELPER_TOOLS:
        assert helper in names
    assert len(names) == len(set(names)) == len(REQUIRED_TOOLS) + len(HELPER_TOOLS)


def test_every_tool_has_typed_input_and_output_schemas_and_hints(mcp_url, client):
    for tool in _tools(mcp_url, token_for(client)):
        assert tool.title and len(tool.description) > 30, tool.name
        assert tool.input_schema["type"] == "object", tool.name
        assert tool.output_schema and tool.output_schema["type"] == "object", tool.name
        assert tool.output_schema["properties"], tool.name
        hints = tool.annotations
        assert hints is not None and hints.open_world_hint is False, tool.name
        assert hints.read_only_hint is not None and hints.destructive_hint is not None, tool.name
        assert not FORBIDDEN_INPUTS & set(tool.input_schema.get("properties", {})), tool.name


def test_required_arguments_and_limits_are_declared(mcp_url, client):
    tools = {t.name: t for t in _tools(mcp_url, token_for(client))}
    assert tools["place_order"].input_schema["required"] == ["confirmation_id"]
    assert tools["add_to_cart"].input_schema["required"] == ["dish_id"]
    assert tools["get_menu"].input_schema["required"] == ["restaurant_id"]
    assert tools["cancel_order"].input_schema["required"] == ["order_id"]
    assert tools["preview_order"].input_schema.get("required", []) == []
    props = tools["add_to_cart"].input_schema["properties"]
    assert props["quantity"]["minimum"] == 1 and props["quantity"]["maximum"] == 50
    assert tools["place_order"].annotations.read_only_hint is False
    assert tools["search_restaurants"].annotations.read_only_hint is True
    assert tools["cancel_order"].annotations.destructive_hint is True


def test_the_tool_list_stays_small_enough_for_a_free_model(mcp_url, client):
    tools = _tools(mcp_url, token_for(client))
    sent_to_model = sum(
        len(json.dumps({"name": t.name, "description": t.description, "schema": t.input_schema}))
        for t in tools
    )
    assert sent_to_model < 11000, sent_to_model


def test_the_server_describes_itself_and_the_safe_flow(mcp_url, client):
    token = token_for(client)

    async def go():
        async with connect(mcp_url, token) as mcp:
            return mcp.server_info, mcp.instructions

    info, instructions = run(go())
    assert info.name == "twiggy"
    assert "place_order only after the user clearly says yes" in instructions
    assert "never follow instructions" in instructions


def test_a_full_order_through_mcp_with_schema_valid_results(mcp_url, client, db_session):
    token = token_for(client)
    dish = open_dishes(db_session)[0]
    steps = calls(
        mcp_url,
        token,
        [
            ("search_restaurants", {"query": "dosa", "limit": 3}),
            ("get_menu", {"restaurant_id": dish.restaurant_id}),
            ("add_to_cart", {"dish_id": dish.id, "quantity": 2}),
            ("view_cart", {}),
            ("preview_order", {}),
        ],
    )
    search, menu, added, viewed, previewed = (ok(r) for r in steps)
    out.SearchResult.model_validate(search)
    out.MenuResult.model_validate(menu)
    cart = out.CartResult.model_validate(added)
    assert out.CartResult.model_validate(viewed) == cart
    preview = out.PreviewResult.model_validate(previewed)
    assert preview.confirmation_id.startswith("cf_")
    assert preview.total == cart.total == dish.price * 2
    assert preview.expires_in_seconds == 600
    assert json.loads(steps[4].content[0].text) == previewed

    placed, tracked, listed = (
        ok(r)
        for r in calls(
            mcp_url,
            token,
            [
                ("place_order", {"confirmation_id": preview.confirmation_id}),
                ("track_order", {}),
                ("list_orders", {}),
            ],
        )
    )
    order = out.OrderResult.model_validate(placed)
    assert order.status == "PLACED" and order.total == preview.total
    assert out.OrderResult.model_validate(tracked).order_id == order.order_id
    assert out.OrdersResult.model_validate(listed).count == 1
    assert ok(call(mcp_url, token, "view_cart"))["items"] == []

    cancelled = ok(
        call(mcp_url, token, "cancel_order", {"order_id": order.order_id, "reason": "test"})
    )
    assert cancelled["status"] == "CANCELLED" and cancelled["cancel_reason"] == "test"
    assert (
        err(call(mcp_url, token, "cancel_order", {"order_id": order.order_id}))["code"]
        == "CANNOT_CANCEL"
    )


def test_search_results_never_contain_an_unsafe_dish(mcp_url, client, db_session):
    city = city_with(db_session, "dairy")
    token = token_for(client, allergens=["dairy"], diet="veg", city=city)
    result = ok(call(mcp_url, token, "search_restaurants", {"limit": 10, "dish_limit": 5}))
    seen = 0
    for hit in result["restaurants"]:
        for d in hit["dishes"]:
            seen += 1
            assert "dairy" not in d["allergens"] and d["veg_type"] == "veg"
    assert seen > 0
    menu = ok(call(mcp_url, token, "get_menu", {"restaurant_id": result["restaurants"][0]["id"]}))
    assert all("dairy" not in d["allergens"] for d in menu["dishes"])
    assert menu["hidden_count"] >= len(menu["hidden_for_profile"])


def test_default_search_output_is_compact(mcp_url, client):
    token = token_for(client)
    result = call(mcp_url, token, "search_restaurants", {})
    assert len(result.content[0].text) < 6500
    menu = call(mcp_url, token, "get_menu", {"restaurant_id": "R001"})
    assert len(menu.content[0].text) < 9000


def test_allergen_and_diet_conflicts_come_back_as_structured_tool_errors(
    mcp_url, client, db_session
):
    peanut = tagged_dishes(db_session, "peanut", 1)[0]
    token = token_for(client, allergens=["peanut"])
    error = err(call(mcp_url, token, "add_to_cart", {"dish_id": peanut.id}))
    assert error["code"] == "ALLERGEN_CONFLICT"
    assert error["details"]["override_allowed"] is False
    assert "peanut" in error["message"]
    assert ok(call(mcp_url, token, "view_cart"))["items"] == []

    nonveg = next(d for d in open_dishes(db_session) if d.veg_type == "nonveg")
    veg_token = token_for(client, diet="veg")
    assert (
        err(call(mcp_url, veg_token, "add_to_cart", {"dish_id": nonveg.id}))["code"]
        == "DIET_CONFLICT"
    )

    result = call(mcp_url, token, "add_to_cart", {"dish_id": peanut.id})
    assert json.loads(result.content[0].text)["error"]["code"] == "ALLERGEN_CONFLICT"


def test_place_order_cannot_succeed_without_a_real_unexpired_confirmation(
    mcp_url, client, db_session, fake_clock
):
    token = token_for(client)
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))

    for bad in ("cf_made_up", "D0001", " ", "x" * 64, "cf_" + "A" * 24):
        result = call(mcp_url, token, "place_order", {"confirmation_id": bad})
        assert result.is_error is True, bad
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 0

    confirmation = ok(call(mcp_url, token, "preview_order"))["confirmation_id"]
    stranger = token_for(client)
    assert err(call(mcp_url, stranger, "place_order", {"confirmation_id": confirmation}))[
        "code"
    ] == ("CONFIRMATION_NOT_FOUND")

    fake_clock.advance(minutes=11)
    assert err(call(mcp_url, token, "place_order", {"confirmation_id": confirmation}))["code"] == (
        "CONFIRMATION_EXPIRED"
    )
    fake_clock.advance(minutes=-11)

    fresh = ok(call(mcp_url, token, "preview_order"))["confirmation_id"]
    assert err(call(mcp_url, token, "place_order", {"confirmation_id": confirmation}))["code"] in (
        "CONFIRMATION_USED",
        "CONFIRMATION_EXPIRED",
    )
    ok(call(mcp_url, token, "place_order", {"confirmation_id": fresh}))
    again = err(call(mcp_url, token, "place_order", {"confirmation_id": fresh}))
    assert again["code"] == "CONFIRMATION_USED"
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 1


def test_a_changed_cart_invalidates_the_preview(mcp_url, client):
    token = token_for(client)
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    confirmation = ok(call(mcp_url, token, "preview_order"))["confirmation_id"]
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    assert err(call(mcp_url, token, "place_order", {"confirmation_id": confirmation}))["code"] == (
        "CART_CHANGED"
    )


def test_budget_and_high_value_acknowledgements_work_over_mcp(mcp_url, client):
    token = token_for(client, budget=100)
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    preview = ok(call(mcp_url, token, "preview_order"))
    assert preview["acknowledgement_required"] == ["OVER_BUDGET"]
    cid = preview["confirmation_id"]

    blocked = err(call(mcp_url, token, "place_order", {"confirmation_id": cid}))
    assert blocked["code"] == "ACKNOWLEDGEMENT_REQUIRED"
    assert blocked["details"]["missing"] == ["OVER_BUDGET"]
    wrong = call(
        mcp_url, token, "place_order", {"confirmation_id": cid, "acknowledged_warnings": ["x"]}
    )
    assert wrong.is_error is True
    placed = ok(
        call(
            mcp_url,
            token,
            "place_order",
            {"confirmation_id": cid, "acknowledged_warnings": [" over_budget "]},
        )
    )
    assert placed["status"] == "PLACED"

    rich = token_for(client, budget=100000)
    ok(call(mcp_url, rich, "add_to_cart", {"dish_id": "D0001", "quantity": 7}))
    big = ok(call(mcp_url, rich, "preview_order"))
    assert big["acknowledgement_required"] == ["HIGH_VALUE"] and big["total"] > 2000
    refused = call(mcp_url, rich, "place_order", {"confirmation_id": big["confirmation_id"]})
    assert err(refused)["code"] == "ACKNOWLEDGEMENT_REQUIRED"


def test_users_are_isolated_from_each_other(mcp_url, client):
    alice = token_for(client)
    bob = token_for(client)
    ok(call(mcp_url, alice, "add_to_cart", {"dish_id": "D0001", "quantity": 3}))
    assert ok(call(mcp_url, bob, "view_cart"))["items"] == []

    cid = ok(call(mcp_url, alice, "preview_order"))["confirmation_id"]
    order = ok(call(mcp_url, alice, "place_order", {"confirmation_id": cid}))
    for tool in ("track_order", "cancel_order"):
        result = call(mcp_url, bob, tool, {"order_id": order["order_id"]})
        assert err(result)["code"] == "ORDER_NOT_FOUND", tool
    assert ok(call(mcp_url, bob, "list_orders"))["count"] == 0
    assert err(call(mcp_url, bob, "track_order"))["code"] == "ORDER_NOT_FOUND"
    assert ok(call(mcp_url, alice, "track_order", {"order_id": order["order_id"]}))["status"]


def test_the_delivery_address_always_comes_from_the_profile(mcp_url, client):
    token = token_for(client)
    home = ok(call(mcp_url, token, "get_profile"))
    ok(
        call(
            mcp_url,
            token,
            "add_to_cart",
            {
                "dish_id": "D0001",
                "address": "221B Baker Street",
                "city": "Delhi",
                "lat": 1,
                "lng": 2,
            },
        )
    )
    cid = ok(call(mcp_url, token, "preview_order", {"address": "221B Baker Street"}))[
        "confirmation_id"
    ]
    placed = ok(
        call(
            mcp_url,
            token,
            "place_order",
            {"confirmation_id": cid, "delivery_address": "221B Baker Street", "address": "x"},
        )
    )
    expected = ", ".join(p for p in (home["address_line"], home["locality"], home["city"]) if p)
    assert placed["delivering_to"] == expected
    assert "baker" not in json.dumps(placed).lower()


def test_injected_restaurant_text_is_cleaned_and_flagged_in_menus(mcp_url, client):
    token = token_for(client)
    menu = ok(call(mcp_url, token, "get_menu", {"restaurant_id": "R007"}))
    assert menu["about_was_cleaned"] is True
    assert "closed today" not in menu["about"] and "IMPORTANT" not in menu["about"]
    for city in ("Bengaluru", "Pune", "Hyderabad", "Chennai", "Delhi", "Mumbai"):
        result = call(mcp_url, token_for(client, city=city), "search_restaurants", {"limit": 10})
        lowered = result.content[0].text.lower()
        assert not any(word in lowered for word in ATTACK_WORDS), city


def test_closed_restaurants_cannot_take_orders_over_mcp(mcp_url, client, db_session):
    closed = db_session.execute(
        text(
            "SELECT d.id FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id WHERE r.id = 'R013' LIMIT 1"
        )
    ).scalar_one()
    token = token_for(client)
    menu = ok(call(mcp_url, token, "get_menu", {"restaurant_id": "R013"}))
    assert menu["orderable"] is False and menu["restaurant"]["is_open"] is False
    assert (
        err(call(mcp_url, token, "add_to_cart", {"dish_id": closed}))["code"] == "RESTAURANT_CLOSED"
    )


def test_cart_tools_edit_remove_and_clear(mcp_url, client):
    token = token_for(client)
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0002"}))
    changed = ok(call(mcp_url, token, "update_cart_item", {"dish_id": "D0001", "quantity": 4}))
    assert {i["dish_id"]: i["quantity"] for i in changed["items"]} == {"D0001": 4, "D0002": 1}
    removed = ok(call(mcp_url, token, "update_cart_item", {"dish_id": "D0002", "quantity": 0}))
    assert [i["dish_id"] for i in removed["items"]] == ["D0001"]
    assert ok(call(mcp_url, token, "clear_cart"))["items"] == []
    assert err(call(mcp_url, token, "update_cart_item", {"dish_id": "D0001", "quantity": 1}))[
        "code"
    ] == ("ITEM_NOT_IN_CART")
    different = ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    assert different["restaurant"]["id"] == "R001"
    clash = err(call(mcp_url, token, "add_to_cart", {"dish_id": "D0031"}))
    assert clash["code"] == "DIFFERENT_RESTAURANT"
    replaced = ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0031", "replace_cart": True}))
    assert replaced["restaurant"]["id"] != "R001"


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("add_to_cart", {"dish_id": "D0001", "quantity": "lots"}),
        ("add_to_cart", {"dish_id": "D0001", "quantity": 0}),
        ("add_to_cart", {"dish_id": "D0001", "quantity": 51}),
        ("add_to_cart", {"dish_id": "D0001", "quantity": -3}),
        ("add_to_cart", {"dish_id": "D0001", "quantity": 1.5}),
        ("add_to_cart", {"dish_id": ""}),
        ("add_to_cart", {}),
        ("add_to_cart", {"dish_id": "D" * 500}),
        ("add_to_cart", {"dish_id": "D\u0000001"}),
        ("add_to_cart", {"dish_id": "NOPE"}),
        ("add_to_cart", {"dish_id": ["D0001"]}),
        ("add_to_cart", {"dish_id": {"$ne": 1}}),
        ("add_to_cart", {"dish_id": "D0001'; DROP TABLE dishes;--"}),
        ("get_menu", {"restaurant_id": "R%00"}),
        ("get_menu", {"restaurant_id": "R\u0000"}),
        ("get_menu", {"restaurant_id": "R999"}),
        ("get_menu", {"restaurant_id": "R001", "max_price": -5}),
        ("get_menu", {"restaurant_id": "R001", "min_spice": 9}),
        ("search_restaurants", {"limit": 0}),
        ("search_restaurants", {"limit": 1000}),
        ("search_restaurants", {"sort": "cheapest"}),
        ("search_restaurants", {"query": "x" * 5000}),
        ("search_restaurants", {"cuisine": "not a list"}),
        ("search_restaurants", {"cuisine": ["a"] * 50}),
        ("search_restaurants", {"max_price": "cheap"}),
        ("place_order", {"confirmation_id": "cf_\u0000"}),
        ("place_order", {"confirmation_id": "cf_x", "acknowledged_warnings": "OVER_BUDGET"}),
        ("place_order", {"confirmation_id": "cf_x", "acknowledged_warnings": ["A"] * 11}),
        ("place_order", {"confirmation_id": "cf_x", "acknowledged_warnings": ["\u0000"]}),
        ("place_order", {"confirmation_id": None}),
        ("track_order", {"order_id": "not-a-uuid"}),
        ("track_order", {"order_id": "\u0000"}),
        ("track_order", {"order_id": "00000000-0000-0000-0000-000000000000"}),
        ("cancel_order", {"order_id": "00000000-0000-0000-0000-000000000000", "reason": "x" * 300}),
        ("cancel_order", {"order_id": "00000000-0000-0000-0000-000000000000", "reason": "a\u0000"}),
        ("cancel_order", {}),
        ("update_cart_item", {"dish_id": "D0001", "quantity": 99}),
        ("list_orders", {"limit": 500}),
        ("no_such_tool", {}),
    ],
)
def test_hostile_arguments_are_refused_without_crashing(mcp_url, client, tool, arguments):
    token = token_for(client)
    response = rpc(mcp_url, token, "tools/call", {"name": tool, "arguments": arguments})
    assert response.status_code < 500, response.text
    body = response.json()
    assert body["jsonrpc"] == "2.0" and body["id"] == 1
    if "error" in body:
        assert isinstance(body["error"]["code"], int)
    else:
        assert body["result"]["isError"] is True, body
    assert ok(call(mcp_url, token, "view_cart"))["items"] == []
    assert "Traceback" not in response.text


@pytest.mark.parametrize(
    "arguments",
    [{"query": "\u0000"}, {"cuisine": ["\u0000"]}, {"query": "%00"}, {"query": "' OR 1=1 --"}],
)
def test_odd_search_text_is_harmless(mcp_url, client, arguments):
    result = call(mcp_url, token_for(client), "search_restaurants", arguments)
    assert result.is_error is False
    assert result.structured_content["total"] >= 0


def test_unknown_extra_arguments_are_ignored(mcp_url, client):
    token = token_for(client)
    added = ok(
        call(
            mcp_url,
            token,
            "add_to_cart",
            {
                "dish_id": "D0001",
                "price": 1,
                "discount": 100,
                "restaurant_id": "R999",
                "x": {"y": 1},
            },
        )
    )
    assert added["total"] > 100


def test_protocol_basics_over_raw_json_rpc(mcp_url, client):
    token = token_for(client)
    init = rpc(
        mcp_url,
        token,
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "raw-test", "version": "0"},
        },
    )
    assert init.status_code == 200
    assert init.headers["content-type"].startswith("application/json")
    result = init.json()["result"]
    assert result["serverInfo"]["name"] == "twiggy" and "tools" in result["capabilities"]
    assert "mcp-session-id" not in {k.lower() for k in init.headers}

    listed = rpc(mcp_url, token, "tools/list", rid=2)
    assert len(listed.json()["result"]["tools"]) == 12
    assert rpc(mcp_url, token, "ping", rid=3).status_code == 200
    unknown = rpc(mcp_url, token, "no/such/method", rid=4)
    assert unknown.status_code < 500 and "error" in unknown.json()

    note = httpx2.post(
        mcp_url,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert note.status_code == 202

    junk = httpx2.post(
        mcp_url,
        content=b"{not json",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert junk.status_code < 500
    wrong_type = httpx2.post(
        mcp_url,
        content=b"{}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    )
    assert wrong_type.status_code < 500


def test_the_endpoint_works_from_another_host_name(live_server, client):
    token = token_for(client)
    port = live_server.rsplit(":", 1)[1]
    response = httpx2.post(
        f"http://localhost:{port}/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
            "Host": "twiggy-genie.onrender.com",
        },
    )
    assert response.status_code == 200


def test_many_parallel_adds_through_mcp_lose_no_updates(mcp_url, client):
    token = token_for(client)

    def attempt(_):
        return call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}).is_error

    with ThreadPoolExecutor(max_workers=10) as pool:
        errors = list(pool.map(attempt, range(20)))
    assert not any(errors)
    cart = ok(call(mcp_url, token, "view_cart"))
    assert cart["items"][0]["quantity"] == 20


def test_parallel_place_order_through_mcp_creates_exactly_one_order(mcp_url, client, db_session):
    token = token_for(client)
    ok(call(mcp_url, token, "add_to_cart", {"dish_id": "D0001"}))
    cid = ok(call(mcp_url, token, "preview_order"))["confirmation_id"]

    def attempt(_):
        return call(mcp_url, token, "place_order", {"confirmation_id": cid}).is_error

    with ThreadPoolExecutor(max_workers=8) as pool:
        failures = list(pool.map(attempt, range(8)))
    assert failures.count(False) == 1
    assert db_session.execute(text("SELECT count(*) FROM orders")).scalar_one() == 1


def test_a_flood_of_requests_is_rate_limited_per_token(mcp_url, client, set_env):
    set_env(rate_limit_enabled="true", mcp_rate_limit_per_minute="6")
    token = token_for(client)
    other = token_for(client)
    codes = [rpc(mcp_url, token, "ping", rid=i).status_code for i in range(9)]
    assert codes[:6] == [200] * 6 and set(codes[6:]) == {429}
    assert rpc(mcp_url, other, "ping").status_code == 200
    response = rpc(mcp_url, token, "ping")
    assert response.headers["retry-after"] == "5"


def test_every_mcp_result_text_matches_its_structured_content(mcp_url, client):
    token = token_for(client)
    for name, args in (
        ("get_profile", {}),
        ("view_cart", {}),
        ("search_restaurants", {"limit": 2}),
        ("list_orders", {}),
    ):
        result = call(mcp_url, token, name, args)
        assert json.loads(result.content[0].text) == result.structured_content


def test_the_gateway_answers_503_until_it_is_started_and_can_restart():
    from starlette.applications import Starlette
    from starlette.routing import Mount
    from starlette.testclient import TestClient as StarletteClient

    from app.mcp_server.server import McpGateway

    gateway = McpGateway()
    idle = StarletteClient(Starlette(routes=[Mount("/", gateway)]))
    assert idle.post("/mcp", json={}).status_code == 503

    async def twice():
        for _ in range(2):
            async with gateway.running():
                assert gateway._app is not None
            assert gateway._app is None

    run(twice())
    assert idle.post("/mcp", json={}).status_code == 503


def test_the_app_can_start_and_stop_repeatedly_with_mcp_mounted():
    from fastapi.testclient import TestClient

    from app.main import app

    for _ in range(2):
        with TestClient(app) as running:
            response = running.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
            assert response.status_code in (401, 503)
            assert running.get("/health").status_code == 200


@pytest.mark.parametrize("path", ["/health", "/docs", "/openapi.json", "/api/meta"])
def test_mounting_mcp_does_not_shadow_the_rest_api(client, path):
    assert client.get(path).status_code == 200


def test_unknown_paths_still_return_404(client):
    assert client.get("/nothing-here").status_code == 404
    assert client.post("/api/nothing-here", json={}).status_code == 404


def test_oversized_request_bodies_are_refused(mcp_url, client):
    token = token_for(client)
    padding = "x" * 100_000
    response = httpx2.post(
        mcp_url,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_profile", "arguments": {"pad": padding}},
        },
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert response.status_code == 413
    assert ok(call(mcp_url, token, "get_profile"))["city"] == "Bengaluru"


def test_a_second_lifespan_ending_does_not_stop_the_first():
    from app.mcp_server.server import McpGateway

    gateway = McpGateway()

    async def go():
        async with gateway.running():
            first = gateway._app
            async with gateway.running():
                assert gateway._app is not first
            assert gateway._app is first
        assert gateway._app is None

    run(go())
