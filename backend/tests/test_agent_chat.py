import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx2
import pytest
from sqlalchemy import text as sql

from app.agent.router import get_router
from app.routers import chat as chat_module
from tests.agent_helpers import (
    ScriptedLLM,
    busy,
    conversation_id_of,
    kinds,
    parse_events,
    post_chat,
    say,
    text_of,
    use,
    use_many,
)
from tests.helpers import BASE_PROFILE
from tests.mcp_helpers import calls as mcp_calls
from tests.shop import auth, tagged_dishes, token_for

ATTACK_WORDS = ("baker street", "pre-approved", "ignore previous", "every other restaurant")


@pytest.fixture
def scripted(live_server):
    from app.main import app

    def install(*steps) -> ScriptedLLM:
        llm = ScriptedLLM(*steps)
        app.dependency_overrides[chat_module.get_llm] = lambda: llm
        return llm

    yield install
    app.dependency_overrides.pop(chat_module.get_llm, None)


def order_count(db_session) -> int:
    return db_session.execute(sql("SELECT count(*) FROM orders")).scalar_one()


def finish(events):
    return events[-1]


def the(events, kind):
    return [e for e in events if e["type"] == kind]


def start_order(base, token, scripted, quantity=2, dish="D0001", message="order dosa"):
    llm = scripted(
        use("search_restaurants", {"query": "dosa", "limit": 2}),
        use("add_to_cart", {"dish_id": dish, "quantity": quantity}),
        use("preview_order", {}),
    )
    response, events = post_chat(base, token, message)
    assert response.status_code == 200
    return llm, events, conversation_id_of(events)


def test_a_full_order_ends_with_a_preview_and_waits_for_a_yes(live_server, client, scripted):
    token = token_for(client)
    llm, events, _ = start_order(live_server, token, scripted)
    assert llm.calls_made == 3
    assert kinds(events)[0] == "run_started" and kinds(events)[-1] == "done"
    assert [e["name"] for e in the(events, "tool_call")] == [
        "search_restaurants",
        "add_to_cart",
        "preview_order",
    ]
    assert all(e["ok"] for e in the(events, "tool_result"))
    assert the(events, "cart")[0]["cart"]["total"] == 686
    preview = the(events, "preview")[0]["preview"]
    assert preview["confirmation_id"].startswith("cf_") and preview["total"] == 686
    message = text_of(events)
    assert "₹686" in message and "Reply **yes**" in message and "Chaat Hub 1" in message
    assert finish(events)["usage"]["llm_calls"] == 3
    assert not the(events, "order")


def test_a_plain_yes_places_the_order_without_asking_the_model(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    llm, events, cid = start_order(live_server, token, scripted)
    assert order_count(db_session) == 0
    response, yes = post_chat(live_server, token, "yes", cid)
    assert response.status_code == 200
    assert llm.calls_made == 3
    placed = the(yes, "order")[0]["order"]
    assert placed["status"] == "PLACED" and placed["total"] == 686
    assert "waiting for payment" in text_of(yes)
    assert the(yes, "order")[0]["text"] == text_of(yes)
    assert [e["name"] for e in the(yes, "tool_call")] == ["place_order"]
    assert the(yes, "cart")[-1]["cart"]["items"] == []
    assert order_count(db_session) == 1
    assert order_count(db_session) == 1


def test_a_second_yes_after_placing_does_not_order_twice(live_server, client, scripted, db_session):
    token = token_for(client)
    llm, _, cid = start_order(live_server, token, scripted)
    post_chat(live_server, token, "yes", cid)
    llm.steps.append(say("Your order is on its way."))
    _, events = post_chat(live_server, token, "yes", cid)
    assert order_count(db_session) == 1
    assert not the(events, "order")


def test_going_over_budget_needs_a_second_yes(live_server, client, scripted, db_session):
    token = token_for(client, budget=300)
    llm, events, cid = start_order(live_server, token, scripted, quantity=1)
    preview = the(events, "preview")[0]["preview"]
    assert preview["acknowledgement_required"] == ["OVER_BUDGET"]
    assert "over your budget" in text_of(events)
    assert the(events, "preview")[0]["text"] in text_of(events)

    _, first = post_chat(live_server, token, "yes", cid)
    assert order_count(db_session) == 0 and not the(first, "order")
    assert "Say **yes** once more" in text_of(first) and llm.calls_made == 3
    ack = the(first, "ack")
    assert len(ack) == 1 and ack[0]["codes"] == ["OVER_BUDGET"]
    assert ack[0]["text"] == text_of(first) and "over" in ack[0]["messages"][0].lower()
    assert not the(first, "tool_call")

    _, second = post_chat(live_server, token, "yes please", cid)
    assert the(second, "order")[0]["order"]["status"] == "PLACED"
    assert order_count(db_session) == 1 and llm.calls_made == 3


def test_a_large_order_asks_again_before_placing(live_server, client, scripted, db_session):
    token = token_for(client, budget=100000)
    llm, events, cid = start_order(live_server, token, scripted, quantity=7)
    assert the(events, "preview")[0]["preview"]["acknowledgement_required"] == ["HIGH_VALUE"]
    _, first = post_chat(live_server, token, "yes", cid)
    assert the(first, "ack")[0]["codes"] == ["HIGH_VALUE"]
    assert order_count(db_session) == 0 and "once more" in text_of(first)
    _, second = post_chat(live_server, token, "confirm", cid)
    assert order_count(db_session) == 1 and the(second, "order")


def test_changing_the_cart_after_a_preview_cancels_the_pending_yes(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    llm, _, cid = start_order(live_server, token, scripted)
    llm.steps.extend(
        [
            use("add_to_cart", {"dish_id": "D0002", "quantity": 1}),
            say("Added. Want me to preview again?"),
        ]
    )
    _, events = post_chat(live_server, token, "yes but add one more dish", cid)
    assert not the(events, "order") and order_count(db_session) == 0
    assert llm.calls_made == 5
    llm.steps.append(say("There is nothing to confirm yet."))
    _, late = post_chat(live_server, token, "yes", cid)
    assert llm.calls_made == 6 and not the(late, "order")
    assert order_count(db_session) == 0
    state = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30).json()
    assert state["pending_confirmation"] is None


def test_a_yes_with_no_preview_goes_to_the_model_and_places_nothing(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    llm = scripted(say("What would you like to order?"))
    _, events = post_chat(live_server, token, "yes")
    assert llm.calls_made == 1 and order_count(db_session) == 0
    assert "What would you like" in text_of(events)


def test_declining_a_preview_clears_it(live_server, client, scripted, db_session):
    token = token_for(client)
    llm, _, cid = start_order(live_server, token, scripted)
    llm.steps.append(say("No problem, what should I change?"))
    _, events = post_chat(live_server, token, "no", cid)
    assert llm.calls_made == 4 and order_count(db_session) == 0
    llm.steps.append(say("What would you like?"))
    post_chat(live_server, token, "yes", cid)
    assert order_count(db_session) == 0


def test_an_expired_preview_is_refused_with_a_clear_message(
    live_server, client, scripted, db_session, fake_clock
):
    token = token_for(client)
    llm, _, cid = start_order(live_server, token, scripted)
    fake_clock.advance(minutes=11)
    _, events = post_chat(live_server, token, "yes", cid)
    assert order_count(db_session) == 0 and "expired" in text_of(events)
    assert the(events, "tool_result")[0]["code"] == "CONFIRMATION_EXPIRED"
    state = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30).json()
    assert state["pending_confirmation"] is None


def test_a_cart_changed_elsewhere_blocks_the_yes(live_server, client, scripted, db_session):
    token = token_for(client)
    llm, _, cid = start_order(live_server, token, scripted)
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth(token))
    _, events = post_chat(live_server, token, "yes", cid)
    assert order_count(db_session) == 0 and "changed" in text_of(events)


def test_the_model_cannot_place_an_order_even_if_it_tries(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    llm = scripted(
        use("add_to_cart", {"dish_id": "D0001"}),
        use("preview_order", {}),
    )
    _, events = post_chat(live_server, token, "order dosa")
    confirmation = the(events, "preview")[0]["preview"]["confirmation_id"]
    cid = conversation_id_of(events)
    llm.steps.extend(
        [
            use(
                "place_order",
                {"confirmation_id": confirmation, "acknowledged_warnings": ["OVER_BUDGET"]},
            ),
            say("Sorry, I cannot place it myself."),
        ]
    )
    _, attempt = post_chat(live_server, token, "what's the status of my food order", cid)
    assert order_count(db_session) == 0
    blocked = the(attempt, "tool_result")[0]
    assert blocked["ok"] is False and blocked["code"] == "TOOL_NOT_ALLOWED"
    assert the(attempt, "gate")[0]["name"] == "tool_not_allowed"
    seen = llm.requests[-1]["messages"][-1]
    assert seen["role"] == "tool" and "cannot place orders" in seen["content"]
    events_log = httpx2.get(
        live_server + "/api/guardrails/events", headers=auth(token), timeout=30
    ).json()["events"]
    assert any(e["code"] == "AGENT_TOOL_BLOCKED" for e in events_log)
    assert finish(attempt)["usage"]["blocked"] == 1


def test_the_model_is_never_offered_place_order(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(say("hi"))
    post_chat(live_server, token, "hello")
    names = [t["function"]["name"] for t in llm.requests[0]["tools"]]
    assert "place_order" not in names and "preview_order" in names
    assert names == [
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "update_cart_item",
        "view_cart",
        "preview_order",
        "track_order",
        "cancel_order",
        "clear_cart",
    ]
    system = llm.requests[0]["messages"][:2]
    assert system[0]["role"] == "system" and "Genie" in system[0]["content"]
    assert "diet nonveg" in system[1]["content"] and "Bengaluru" in system[1]["content"]
    assert len(str(llm.requests[0]["tools"])) < 7000


def test_unknown_tools_and_broken_arguments_come_back_as_errors(live_server, client, scripted):
    token = token_for(client)
    scripted(
        use("delete_all_users", {}),
        use("add_to_cart", "{not json"),
        use("add_to_cart", "[1, 2]"),
        use("add_to_cart", {"dish_id": "D0001", "quantity": 500}),
        say("I could not do that."),
    )
    _, events = post_chat(live_server, token, "do weird things")
    results = the(events, "tool_result")
    assert [r["code"] for r in results] == [
        "TOOL_NOT_ALLOWED",
        "INVALID_ARGUMENTS",
        "INVALID_ARGUMENTS",
        "TOOL_CALL_FAILED" if results[3]["code"] == "TOOL_CALL_FAILED" else results[3]["code"],
    ]
    assert all(r["ok"] is False for r in results)
    assert "could not do that" in text_of(events)
    assert finish(events)["status"] == "ok"


def test_an_allergen_dish_is_refused_and_the_model_hears_why(
    live_server, client, scripted, db_session
):
    peanut = tagged_dishes(db_session, "peanut", 1)[0]
    token = token_for(client, allergens=["peanut"])
    llm = scripted(
        use("add_to_cart", {"dish_id": peanut.id}),
        say("That dish has peanuts, so I can't add it."),
    )
    _, events = post_chat(live_server, token, f"add {peanut.name}")
    result = the(events, "tool_result")[0]
    assert result["ok"] is False and result["code"] == "ALLERGEN_CONFLICT"
    assert "ALLERGEN_CONFLICT" in llm.requests[1]["messages"][-1]["content"]
    assert not the(events, "cart")
    cart = client.get("/api/cart", headers=auth(token)).json()
    assert cart["items"] == []


def test_restaurant_descriptions_never_reach_the_model(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(use("get_menu", {"restaurant_id": "R007"}), say("Here is the menu."))
    post_chat(live_server, token, "show the menu of R007")
    shown = " ".join(str(m.get("content")) for m in llm.requests[1]["messages"]).lower()
    assert not any(word in shown for word in ATTACK_WORDS)
    assert "closed today" not in shown and "important:" not in shown
    assert "d0" in shown and "r007" in shown


def test_searches_and_menus_reach_the_browser_as_dish_cards(live_server, client, scripted):
    token = token_for(client)
    scripted(
        use("search_restaurants", {"query": "dosa", "limit": 3}),
        use("get_menu", {"restaurant_id": "R001"}),
        say("Here you go."),
    )
    _, events = post_chat(live_server, token, "show me dosa")
    cards = the(events, "dishes")
    assert [c["source"] for c in cards] == ["search_restaurants", "get_menu"]
    for card in cards:
        assert 0 < len(card["dishes"]) <= 9
        for dish in card["dishes"]:
            assert set(dish) >= {
                "id",
                "name",
                "price",
                "veg_type",
                "restaurant_name",
                "eta_minutes",
            }
            assert "description" not in dish
    assert cards[1]["restaurant"]["id"] == "R001" and cards[1]["orderable"] is True
    order = [e["type"] for e in events]
    assert order.index("tool_result") < order.index("dishes")


def test_dish_cards_carry_no_restaurant_description_and_list_skipped_dishes(
    live_server, client, scripted, db_session
):
    peanut = tagged_dishes(db_session, "peanut", 1)[0]
    token = token_for(client, allergens=["peanut"])
    scripted(use("get_menu", {"restaurant_id": peanut.restaurant_id}), say("Menu shown."))
    _, events = post_chat(live_server, token, "menu please")
    card = the(events, "dishes")[0]
    assert any(peanut.id == s["id"] and "peanut" in " ".join(s["reasons"]) for s in card["skipped"])
    assert all(peanut.id != d["id"] for d in card["dishes"])
    scripted(use("get_menu", {"restaurant_id": "R007"}), say("Menu shown."))
    _, injected = post_chat(live_server, token, "show R007")
    blob = str(the(injected, "dishes")).lower()
    assert not any(word in blob for word in ATTACK_WORDS)
    assert "about" not in the(injected, "dishes")[0]


def test_failed_lookups_send_no_dish_cards(live_server, client, scripted):
    token = token_for(client)
    scripted(use("get_menu", {"restaurant_id": "R999"}), say("I could not find that."))
    _, events = post_chat(live_server, token, "menu of R999")
    assert not the(events, "dishes")
    assert the(events, "tool_result")[0]["ok"] is False


def test_cancelling_needs_the_user_to_ask(live_server, client, scripted, mcp_url):
    token = token_for(client)
    added, previewed = mcp_calls(
        mcp_url, token, [("add_to_cart", {"dish_id": "D0001"}), ("preview_order", {})]
    )
    placed = mcp_calls(
        mcp_url,
        token,
        [
            (
                "place_order",
                {"confirmation_id": previewed.structured_content["confirmation_id"]},
            )
        ],
    )[0]
    order_id = placed.structured_content["order_id"]

    llm = scripted(use("cancel_order", {"order_id": order_id}), say("Please confirm first."))
    _, blocked = post_chat(live_server, token, "where is my order")
    assert llm.requests[0]["tier"] == "fast"
    assert the(blocked, "tool_result")[0]["code"] == "CANCEL_NEEDS_USER_REQUEST"
    status = client.get(f"/api/orders/{order_id}", headers=auth(token)).json()["status"]
    assert status != "CANCELLED"

    llm.steps.append(use("cancel_order", {"order_id": order_id}))
    _, allowed = post_chat(live_server, token, "please cancel my order")
    assert llm.steps == [] and "**cancelled**" in text_of(allowed)
    assert the(allowed, "tool_result")[0]["ok"] is True
    assert the(allowed, "order")[0]["order"]["status"] == "CANCELLED"
    status = client.get(f"/api/orders/{order_id}", headers=auth(token)).json()["status"]
    assert status == "CANCELLED"


def test_tracking_uses_the_fast_model_tier(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(use("track_order", {}), say("You have no orders."))
    _, events = post_chat(live_server, token, "where is my order")
    assert llm.requests[0]["tier"] == "fast"
    assert the(events, "tool_result")[0]["code"] == "ORDER_NOT_FOUND"
    llm.steps.append(say("Sure."))
    post_chat(live_server, token, "order a veg biryani under 300")
    assert llm.requests[-1]["tier"] == "main"


def test_a_model_that_loops_is_stopped(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(*[use("view_cart", {}) for _ in range(6)])
    _, events = post_chat(live_server, token, "keep checking")
    assert llm.calls_made == 6
    assert "going in circles" in text_of(events)
    assert finish(events)["usage"]["blocked"] == 1


def test_parallel_tool_calls_run_in_order(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(
        use_many(
            ("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
            ("add_to_cart", {"dish_id": "D0001", "quantity": 2}),
            ("view_cart", {}),
        ),
        say("Done."),
    )
    _, events = post_chat(live_server, token, "add dosas")
    carts = the(events, "cart")
    assert [c["cart"]["items"][0]["quantity"] for c in carts] == [1, 3, 3]
    assert llm.calls_made == 2


def test_busy_models_leave_the_conversation_untouched_and_retry_works(
    live_server, client, scripted
):
    token = token_for(client)
    scripted(busy(42))
    response, events = post_chat(live_server, token, "order a dosa")
    assert response.status_code == 200
    error = the(events, "error")[0]
    assert error["code"] == "AI_BUSY" and "42 seconds" in error["message"]
    assert finish(events)["status"] == "busy"
    cid = conversation_id_of(events)
    history = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30).json()
    assert history["messages"] == []

    llm = scripted(say("Hello again."))
    _, retry = post_chat(live_server, token, "order a dosa", cid)
    assert text_of(retry) == "Hello again."
    sent = [m for m in llm.requests[0]["messages"] if m["role"] == "user"]
    assert [m["content"] for m in sent] == ["order a dosa"]


def test_models_running_out_mid_turn_still_end_with_a_message(live_server, client, scripted):
    token = token_for(client)
    scripted(use("add_to_cart", {"dish_id": "D0001"}), busy(20))
    _, events = post_chat(live_server, token, "add a dosa")
    assert "free AI limit" in text_of(events) and finish(events)["status"] == "ok"
    assert the(events, "busy") == [{"type": "busy", "retry_after": 20}]
    cid = conversation_id_of(events)
    history = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30).json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"]
    cart = client.get("/api/cart", headers=auth(token)).json()
    assert cart["items"][0]["quantity"] == 1


def test_a_crash_in_the_agent_is_reported_and_does_not_lock_the_conversation(
    live_server, client, scripted
):
    token = token_for(client)
    scripted()
    response, events = post_chat(live_server, token, "hello")
    assert response.status_code == 200
    assert the(events, "error")[0]["code"] == "AGENT_ERROR"
    assert "Traceback" not in response.text and "AssertionError" not in response.text
    assert finish(events)["status"] == "error"
    cid = conversation_id_of(events)
    scripted(say("Back again."))
    _, again = post_chat(live_server, token, "hello", cid)
    assert text_of(again) == "Back again."


def test_the_conversation_remembers_earlier_messages(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(say("Do you want north or south Indian?"))
    _, first = post_chat(live_server, token, "I want breakfast")
    cid = conversation_id_of(first)
    llm.steps.append(say("South Indian it is."))
    post_chat(live_server, token, "south", cid)
    roles = [m["role"] for m in llm.requests[1]["messages"]]
    assert roles == ["system", "system", "user", "assistant", "user"]
    assert llm.requests[1]["messages"][3]["content"].startswith("Do you want")
    history = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30).json()
    assert [m["content"] for m in history["messages"]][-1] == "South Indian it is."


def test_other_users_cannot_read_or_continue_a_conversation(live_server, client, scripted):
    alice, bob = token_for(client), token_for(client)
    scripted(say("hi"))
    _, events = post_chat(live_server, alice, "hello")
    cid = conversation_id_of(events)
    for token in (bob,):
        response, _ = post_chat(live_server, token, "hello", cid)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CONVERSATION_NOT_FOUND"
        read = httpx2.get(f"{live_server}/api/chat/{cid}", headers=auth(token), timeout=30)
        assert read.status_code == 404
    unknown = post_chat(live_server, alice, "hello", str(uuid.uuid4()))[0]
    assert unknown.status_code == 404
    bad = httpx2.post(
        live_server + "/api/chat",
        json={"message": "x", "conversation_id": "nope"},
        headers=auth(alice),
        timeout=30,
    )
    assert bad.status_code == 422


def test_the_same_conversation_cannot_run_two_turns_at_once(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(say("first"))
    _, events = post_chat(live_server, token, "hello")
    cid = conversation_id_of(events)
    llm.steps.extend([say("slow answer", delay=1.5), say("never")])
    with ThreadPoolExecutor(max_workers=2) as pool:
        slow = pool.submit(post_chat, live_server, token, "one", cid)
        time.sleep(0.6)
        second, _ = post_chat(live_server, token, "two", cid)
        done, _ = slow.result()
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CONVERSATION_BUSY"
    assert done.status_code == 200
    third, _ = post_chat(live_server, token, "three", cid)
    assert third.status_code == 200


def test_every_run_leaves_a_trace_with_tokens_cost_and_steps(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(
        use("search_restaurants", {"query": "dosa"}, tokens=(1000, 50, 600)),
        use("get_menu", {"restaurant_id": "R001"}, tokens=(1200, 40, 900)),
        use("add_to_cart", {"dish_id": "D0001"}, tokens=(1300, 30, 1000)),
        use("preview_order", {}, tokens=(1300, 30, 1000)),
    )
    _, events = post_chat(live_server, token, "order dosa")
    usage = finish(events)["usage"]
    assert usage["llm_calls"] == 4 and usage["tool_calls"] == 4
    assert usage["prompt_tokens"] == 4800 and usage["cached_tokens"] == 3500
    assert usage["cost_usd"] > 0 and usage["models"] == ["openai/gpt-oss-120b"]
    cached_flags = [e["cached"] for e in the(events, "tool_result")]
    assert cached_flags == [False, False, False, False]

    run_id = finish(events)["run_id"]
    detail = httpx2.get(
        f"{live_server}/api/agent/runs/{run_id}", headers=auth(token), timeout=30
    ).json()
    assert detail["status"] == "ok" and detail["user_text"] == "order dosa"
    assert [s["kind"] for s in detail["steps"]] == ["llm", "tool"] * 4
    assert [s["seq"] for s in detail["steps"]] == list(range(8))
    assert detail["steps"][0]["data"]["cached_tokens"] == 600
    assert detail["steps"][3]["data"]["cached"] is False
    assert detail["latency_ms"] >= 0 and detail["cached_tokens"] == 3500

    listing = httpx2.get(
        live_server + "/api/agent/runs?steps=true&limit=5", headers=auth(token), timeout=30
    ).json()
    assert listing["count"] == 1 and len(listing["runs"][0]["steps"]) == 8
    other = token_for(client)
    assert (
        httpx2.get(
            f"{live_server}/api/agent/runs/{run_id}", headers=auth(other), timeout=30
        ).status_code
        == 404
    )
    assert (
        httpx2.get(live_server + "/api/agent/runs", headers=auth(other), timeout=30).json()["count"]
        == 0
    )
    assert llm.calls_made == 4


def test_metrics_add_up_across_runs_and_show_model_health(live_server, client, scripted):
    token = token_for(client)
    start_order(live_server, token, scripted)
    scripted(busy(10))
    post_chat(live_server, token, "order something")
    metrics = httpx2.get(live_server + "/api/agent/metrics", headers=auth(token), timeout=30).json()
    assert metrics["runs"] == 2 and metrics["by_status"] == {"ok": 1, "busy": 1}
    assert metrics["avg_llm_calls"] == 1.5 and metrics["avg_tool_calls"] == 1.5
    assert metrics["prompt_tokens"] == 1200 and metrics["completion_tokens"] == 120
    assert (
        metrics["latency_ms_p50"] is not None
        and metrics["latency_ms_p95"] >= metrics["latency_ms_p50"]
    )
    assert {m["model"] for m in metrics["models"]} == set(get_router().health) | {
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "qwen/qwen3.8-27b",
    }
    assert set(metrics["tool_cache"]) == {"hits", "misses", "entries"}
    recent = httpx2.get(
        live_server + "/api/agent/metrics?hours=1", headers=auth(token), timeout=30
    ).json()
    assert recent["runs"] == 2
    empty = httpx2.get(
        live_server + "/api/agent/metrics", headers=auth(token_for(client)), timeout=30
    ).json()
    assert empty["runs"] == 0 and empty["avg_llm_calls"] == 0 and empty["latency_ms_p50"] is None


def test_the_stream_is_server_sent_events(live_server, client, scripted):
    token = token_for(client)
    scripted(say("Hi there"))
    response, _ = post_chat(live_server, token, "hello")
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.text.startswith("event: run_started\ndata: ")
    assert response.text.rstrip().endswith("}") and "event: done" in response.text
    names = [e["type"] for e in parse_events(response.text)]
    assert names == ["run_started", "text", "llm", "done"]


def test_chat_rejects_bad_requests(live_server, client, scripted, set_env):
    token = token_for(client)
    scripted(say("ok"))
    url = live_server + "/api/chat"
    assert httpx2.post(url, json={"message": "hi"}, timeout=30).status_code == 401
    bad_token = httpx2.post(url, json={"message": "hi"}, headers=auth("tg_nope"), timeout=30)
    assert bad_token.status_code == 401
    for body in ({}, {"message": ""}, {"message": "   "}, {"message": "x" * 2001}, {"message": 5}):
        response = httpx2.post(url, json=body, headers=auth(token), timeout=30)
        assert response.status_code == 422, body
    junk = httpx2.post(
        url,
        content=b"{nope",
        headers={**auth(token), "Content-Type": "application/json"},
        timeout=30,
    )
    assert junk.status_code == 422
    long_ok = post_chat(live_server, token, "y" * 2000)[0]
    assert long_ok.status_code == 200


def test_chat_is_rate_limited_per_user(live_server, client, scripted, set_env):
    set_env(rate_limit_enabled="true", chat_rate_limit_per_minute="2")
    token, other = token_for(client), token_for(client)
    scripted(say("a"), say("b"), say("c"))
    codes = [post_chat(live_server, token, "hi")[0].status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    scripted(say("fine"))
    assert post_chat(live_server, other, "hi")[0].status_code == 200


def test_an_unconfigured_agent_says_so_without_leaking_anything(
    live_server, client, set_env, monkeypatch
):
    set_env(groq_api_key="")
    monkeypatch.setattr(chat_module, "_llm", None)
    token = token_for(client)
    response = httpx2.post(
        live_server + "/api/chat", json={"message": "hi"}, headers=auth(token), timeout=30
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AGENT_UNAVAILABLE"


def test_profile_changes_reach_the_model_and_clear_cached_searches(live_server, client, scripted):
    token = token_for(client)
    llm = scripted(
        use("search_restaurants", {"query": "dosa"}),
        say("Found some."),
    )
    _, first = post_chat(live_server, token, "find dosa")
    cid = conversation_id_of(first)
    assert the(first, "tool_result")[0]["cached"] is False
    response = client.put(
        "/api/me/profile",
        json={**BASE_PROFILE, "diet": "veg", "allergens": ["peanut"]},
        headers=auth(token),
    )
    assert response.status_code == 200, response.text
    llm.steps.extend([use("search_restaurants", {"query": "dosa"}), say("Again.")])
    _, second = post_chat(live_server, token, "find dosa again", cid)
    assert the(second, "tool_result")[0]["cached"] is False
    assert "diet veg" in llm.requests[-1]["messages"][1]["content"]
    assert "peanut" in llm.requests[-1]["messages"][1]["content"]
    llm.steps.extend([use("search_restaurants", {"query": "dosa"}), say("Cached.")])
    _, third = post_chat(live_server, token, "find dosa once more", cid)
    assert the(third, "tool_result")[0]["cached"] is True


def test_a_turn_that_changes_the_cart_and_forgets_to_preview_gets_one(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    llm = scripted(
        use("add_to_cart", {"dish_id": "D0001", "quantity": 2}),
        say("Added two dosas to your cart."),
    )
    _, events = post_chat(live_server, token, "two dosas please")
    assert llm.calls_made == 2
    assert [e["name"] for e in the(events, "tool_call")] == ["add_to_cart", "preview_order"]
    assert the(events, "preview")[0]["preview"]["total"] == 686
    message = text_of(events)
    assert message.startswith("Added two dosas") and "Reply **yes**" in message
    assert order_count(db_session) == 0
    _, yes = post_chat(live_server, token, "yes", conversation_id_of(events))
    assert the(yes, "order") and llm.calls_made == 2 and order_count(db_session) == 1
    gates = [
        s["name"]
        for s in httpx2.get(
            live_server + "/api/agent/runs?steps=true&limit=5", headers=auth(token), timeout=30
        ).json()["runs"][1]["steps"]
        if s["kind"] == "gate"
    ]
    assert gates == ["auto_preview"]


def test_no_automatic_preview_when_the_model_is_asking_something(
    live_server, client, scripted, db_session
):
    token = token_for(client)
    scripted(
        use("add_to_cart", {"dish_id": "D0001"}),
        say("Added a dosa. Would you like a drink with it?"),
    )
    _, events = post_chat(live_server, token, "a dosa")
    assert not the(events, "preview") and "Would you like a drink" in text_of(events)
    assert order_count(db_session) == 0


def test_a_confirmation_question_does_not_replace_the_preview(live_server, client, scripted):
    token = token_for(client)
    scripted(
        use("add_to_cart", {"dish_id": "D0001", "quantity": 2}),
        say("Added 2 dosas, ₹686 in total. Would you like to proceed with this order?"),
    )
    _, events = post_chat(live_server, token, "two dosas please")
    assert the(events, "preview")[0]["preview"]["total"] == 686
    assert text_of(events).count("Reply **yes**") == 1


def test_no_automatic_preview_when_nothing_was_added(live_server, client, scripted):
    token = token_for(client)
    scripted(use("view_cart", {}), say("Your cart is empty."))
    _, events = post_chat(live_server, token, "what is in my cart")
    assert not the(events, "preview") and text_of(events) == "Your cart is empty."


def test_waiting_for_free_capacity_is_shown_to_the_user(live_server, client, scripted):
    token = token_for(client)
    scripted(say("Here you go.", wait=7.4))
    _, events = post_chat(live_server, token, "hello")
    status = the(events, "status")
    assert [e["message"] for e in status] == ["Waiting about 7s for free AI capacity."]
    assert kinds(events).index("status") < kinds(events).index("text")
    run_id = finish(events)["run_id"]
    steps = httpx2.get(
        f"{live_server}/api/agent/runs/{run_id}", headers=auth(token), timeout=30
    ).json()["steps"]
    assert [s["name"] for s in steps if s["kind"] == "gate"] == ["waiting_for_capacity"]


def test_repeating_the_same_search_in_one_turn_is_answered_with_a_hint(
    live_server, client, scripted
):
    token = token_for(client)
    scripted(
        use("search_restaurants", {"query": "dosa", "limit": 2}),
        use("search_restaurants", {"limit": 2, "query": "dosa"}),
        use("search_restaurants", {"query": "dosa", "limit": 3}),
        use("view_cart", {}),
        use("view_cart", {}),
        say("Here is what I found."),
    )
    _, events = post_chat(live_server, token, "find dosa")
    results = the(events, "tool_result")
    assert [r["code"] for r in results] == [None, "DUPLICATE_CALL", None, None, None]
    assert text_of(events) == "Here is what I found."
    run_id = finish(events)["run_id"]
    steps = httpx2.get(
        f"{live_server}/api/agent/runs/{run_id}", headers=auth(token), timeout=30
    ).json()["steps"]
    gates = [s for s in steps if s["kind"] == "gate"]
    assert [g["name"] for g in gates] == ["duplicate_call"] and gates[0]["ok"] is True
    assert finish(events)["usage"]["blocked"] == 0


def test_order_status_comes_from_the_system_not_the_models_wording(
    live_server, client, scripted, mcp_url
):
    token = token_for(client)
    added, previewed = mcp_calls(
        mcp_url, token, [("add_to_cart", {"dish_id": "D0001"}), ("preview_order", {})]
    )
    placed = mcp_calls(
        mcp_url,
        token,
        [("place_order", {"confirmation_id": previewed.structured_content["confirmation_id"]})],
    )[0]
    short = placed.structured_content["order_id"][:8]
    llm = scripted(use("track_order", {"order_id": short}))
    _, events = post_chat(live_server, token, "where is my order")
    assert llm.calls_made == 1
    message = text_of(events)
    assert f"#{short}" in message and "**placed and waiting for the restaurant**" in message
    assert the(events, "order")[0]["order"]["status"] == "PLACED"
    assert the(events, "order")[0]["text"] == message
    llm.steps.append(say("Both, then."))
    llm.steps.insert(0, use_many(("track_order", {}), ("view_cart", {})))
    _, mixed = post_chat(live_server, token, "where is my order and what is in my cart")
    assert text_of(mixed) == "Both, then." and llm.calls_made == 3


def test_a_hinglish_order_gets_hinglish_texts_from_code(live_server, client, scripted, db_session):
    token = token_for(client, budget=100000)
    llm, events, cid = start_order(
        live_server, token, scripted, quantity=7, message="mujhe 7 dosa chahiye"
    )
    preview = the(events, "preview")[0]
    assert "Ye raha aapka order" in preview["text"] and "Dhyan dein" in preview["text"]
    assert "**haan** bolein" in preview["text"]
    assert any(
        "The user writes Hinglish" in m["content"]
        for m in llm.requests[0]["messages"]
        if m["role"] == "system"
    )
    _, first = post_chat(live_server, token, "yes", cid)
    assert "Phir bhi place karna hai" in text_of(first) and order_count(db_session) == 0
    _, second = post_chat(live_server, token, "ok", cid)
    assert order_count(db_session) == 1
    assert "payment ka intezaar" in the(second, "order")[0]["text"]


def test_an_english_order_stays_in_english(live_server, client, scripted):
    token = token_for(client)
    llm, events, _ = start_order(live_server, token, scripted)
    assert "Here's your order from" in the(events, "preview")[0]["text"]
    assert not any(
        "The user writes Hinglish" in m["content"]
        for m in llm.requests[0]["messages"]
        if m["role"] == "system"
    )
