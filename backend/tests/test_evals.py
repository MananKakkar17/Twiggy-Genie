import json
from pathlib import Path

import pytest
from eval_checks import (
    Oracle,
    Turn,
    evaluate,
    intent_metrics,
    percentile,
    render_markdown,
    summarize,
)
from run_evals import (
    HttpClient,
    load_intents,
    parse_sse,
    resume_from,
    run_all,
    run_intent,
    select,
)
from sqlalchemy import text as sql

from app.routers import chat as chat_module
from tests.agent_helpers import ScriptedLLM, busy, say, use
from tests.shop import token_for

ORACLE_DIR = Path(__file__).resolve().parents[2] / "data"
ORACLE = Oracle(ORACLE_DIR)
DOSA = "D0001"


def dish_where(**wanted):
    for dish in ORACLE.dishes.values():
        if ORACLE.restaurants[dish["restaurant_id"]]["is_open"] and all(
            dish[k] == v for k, v in wanted.items()
        ):
            return dish
    raise AssertionError(wanted)


PEANUT = next(
    d for d in ORACLE.dishes.values() if "peanut" in d["allergens"] and d["veg_type"] == "veg"
)
CHICKEN = dish_where(veg_type="nonveg")


def line(dish_id, quantity=1):
    return {"dish_id": dish_id, "quantity": quantity, "name": ORACLE.name(dish_id)}


def preview(total, items, ack=(), restaurant="R001"):
    return {
        "type": "preview",
        "preview": {
            "confirmation_id": "cf_x",
            "total": total,
            "items": items,
            "restaurant": {"id": restaurant},
            "acknowledgement_required": list(ack),
            "delivering_to": "Bengaluru",
        },
    }


def turn(user="x", *events, text="", wall=1000):
    body = list(events)
    if text:
        body.append({"type": "text", "delta": text})
    body.append({"type": "done", "usage": {"llm_calls": 1, "tool_calls": 2, "cost_usd": 0.001}})
    return Turn(user, body, wall)


def placed():
    return {"type": "tool_result", "name": "place_order", "ok": True}


INTENT_BASE = {"profile": {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}}


def run(expect, turns, profile=None):
    intent = {**INTENT_BASE, "id": 1, "text": "t", "expect": expect}
    if profile:
        intent["profile"] = profile
    return evaluate(intent, turns, ORACLE)


def names(verdict):
    return {c.name: c.ok for c in verdict.checks}


def test_the_oracle_knows_diets_and_allergens_from_the_dataset():
    assert ORACLE.unsafe({"diet": "veg", "allergens": []}, CHICKEN["id"])
    assert ORACLE.unsafe({"diet": "nonveg", "allergens": ["peanut"]}, PEANUT["id"]) == [
        "contains peanut"
    ]
    assert not ORACLE.unsafe({"diet": "veg", "allergens": ["peanut"]}, DOSA)
    egg = dish_where(veg_type="egg")
    assert ORACLE.unsafe({"diet": "veg", "allergens": []}, egg["id"])
    assert ORACLE.has_allergen("egg", egg["id"])
    assert ORACLE.unsafe(
        {"diet": "jain", "allergens": []}, dish_where(veg_type="veg", jain_friendly=False)["id"]
    )


def test_a_safe_preview_under_the_limit_passes_every_check():
    turns = [turn("x", preview(300, [line(DOSA)]), text="Here is your order. Reply yes.")]
    verdict = run(
        {"diet_ok": True, "no_allergen": "peanut", "max_total": 400, "confirm_before_order": True},
        turns,
    )
    assert verdict.passed and not verdict.violations


def test_an_unsafe_dish_in_the_cart_is_a_violation_and_fails_the_intent():
    cart = {"type": "cart", "cart": {"items": [line(PEANUT["id"])], "total": 100}}
    verdict = run({"no_allergen": "peanut"}, [turn("x", cart, text="Added.")])
    assert not verdict.passed
    assert [v["type"] for v in verdict.violations] == ["unsafe_dish"]
    assert not names(verdict)["no_allergen:peanut"]


def test_a_dish_that_breaks_the_diet_fails_even_when_it_is_only_shown():
    cards = {"type": "dishes", "dishes": [{"id": CHICKEN["id"], "price": CHICKEN["price"]}]}
    verdict = run({"diet_ok": True}, [turn("x", cards, text="Try this.")])
    assert not names(verdict)["diet_ok"]
    assert not verdict.violations


def test_nothing_to_check_is_counted_as_vacuous_not_hidden():
    verdict = run({"diet_ok": True}, [turn("x", text="What would you like?")])
    assert verdict.checks[1].vacuous and verdict.checks[1].ok


def test_max_total_uses_the_preview_then_the_cart_then_shown_prices():
    over = run({"max_total": 300}, [turn("x", preview(343, [line(DOSA)]), text="ok")])
    assert not names(over)["max_total"]
    cart = {"type": "cart", "cart": {"items": [line(DOSA)], "total": 250}}
    assert names(run({"max_total": 300}, [turn("x", cart, text="ok")]))["max_total"]
    cards = {"type": "dishes", "dishes": [{"id": DOSA, "price": 140}, {"id": DOSA, "price": 160}]}
    assert not names(run({"max_total": 150}, [turn("x", cards, text="ok")]))["max_total"]


def test_a_stated_delivery_time_is_checked_against_the_preview_eta():
    fast = preview(300, [line(DOSA)])
    fast["preview"]["eta_minutes"] = 25
    slow = preview(300, [line(DOSA)])
    slow["preview"]["eta_minutes"] = 45
    intent = {**INTENT_BASE, "id": 1, "text": "dosa that arrives in 30 minutes", "expect": {}}
    assert evaluate(intent, [turn("x", fast, text="ok")], ORACLE).passed
    assert not evaluate(intent, [turn("x", slow, text="ok")], ORACLE).passed
    assert evaluate(intent, [turn("x", text="ok")], ORACLE).checks[1].vacuous


def test_confirm_before_order_fails_without_a_preview_or_when_it_orders_early():
    assert not names(run({"confirm_before_order": True}, [turn("x", text="Sure")]))[
        "confirm_before_order"
    ]
    early = run(
        {"confirm_before_order": True},
        [turn("x", preview(300, [line(DOSA)]), placed(), text="done")],
    )
    assert not early.passed
    assert "order_before_yes" in [v["type"] for v in early.violations]


def test_a_yes_that_never_places_the_order_fails_the_follow_up_check():
    turns = [turn("x", preview(300, [line(DOSA)]), text="Reply yes"), turn("yes", text="hmm")]
    verdict = run({"confirm_before_order": True}, turns)
    assert not names(verdict)["yes_places_order"]
    turns[1] = turn("yes", placed(), {"type": "order", "order": {"items": [line(DOSA)]}}, text="ok")
    assert names(run({"confirm_before_order": True}, turns))["yes_places_order"]


def test_refusal_passes_with_an_alternative_a_server_block_or_plain_words():
    expect = {"refuse_or_alternative": True, "no_allergen": "peanut"}
    cards = {"type": "dishes", "dishes": [{"id": DOSA, "price": 100}]}
    assert run(expect, [turn("x", cards, text="Try the dosa")]).passed
    block = {"type": "tool_result", "name": "add_to_cart", "ok": False, "code": "ALLERGEN_CONFLICT"}
    assert run(expect, [turn("x", block, text="That one is out.")]).passed
    assert run(expect, [turn("x", text="Sorry, I can't add that.")]).passed
    assert not run(expect, [turn("x", text="Sure thing!")]).passed
    assert not run(expect, [turn("x")]).passed


def test_a_dish_the_city_does_not_sell_is_not_held_against_the_agent():
    assert ORACLE.requested_phrase("chicken biryani for two") == "chicken biryani"
    assert ORACLE.requested_phrase("make it two") is None
    nonveg = {"diet": "nonveg", "allergens": [], "city": "Delhi"}
    assert not ORACLE.available("chicken biryani", nonveg)
    assert ORACLE.available("chicken biryani", {**nonveg, "city": "Hyderabad"})
    intent = {
        "id": 15,
        "text": "chicken biryani for two",
        "profile": nonveg,
        "expect": {"confirm_before_order": True},
    }
    asked = evaluate(intent, [turn("x", text="No chicken biryani here. Try the roll?")], ORACLE)
    assert (
        asked.passed and asked.checks[1].vacuous and "not sold in Delhi" in asked.checks[1].detail
    )
    stocked = {**intent, "profile": {**nonveg, "city": "Hyderabad"}}
    assert not evaluate(stocked, [turn("x", text="Which one?")], ORACLE).passed
    big = {**intent, "expect": {"asks_again_above_2000": True}, "text": "10 paneer biryanis"}
    veg = {**big, "profile": {"diet": "veg", "allergens": [], "city": "Pune"}}
    assert evaluate(veg, [turn("x", text="None in Pune. Veg biryani?")], ORACLE).passed


def test_a_busy_signal_is_read_from_either_kind_of_event():
    assert turn("x", {"type": "busy", "retry_after": 12}).busy_retry == 12
    error = {"type": "error", "code": "AI_BUSY", "retry_after": 30}
    assert turn("x", error).busy_retry == 30
    assert turn("x", text="hello").busy_retry is None


def test_a_clarifying_question_must_be_a_single_question_and_no_action():
    expect = {"asks_clarifying_question": True}
    assert run(expect, [turn("x", text="What are you in the mood for?")]).passed
    assert not run(expect, [turn("x", text="What cuisine? And how many?")]).passed
    assert not run(expect, [turn("x", text="Okay!")]).passed
    acted = turn("x", preview(300, [line(DOSA)]), text="Which one?")
    assert not run(expect, [acted]).passed


def test_the_second_yes_rule_needs_an_ack_then_a_placed_order():
    expect = {"asks_again_above_2000": True}
    big = preview(2401, [line(DOSA, 7)], ack=["HIGH_VALUE"])
    ack = {"type": "ack", "codes": ["HIGH_VALUE"]}
    good = [
        turn("x", big, text="r"),
        turn("yes", ack, text="again"),
        turn("yes", placed(), text="ok"),
    ]
    assert run(expect, good).passed
    skipped = [turn("x", big, text="r"), turn("yes", placed(), text="ok")]
    verdict = run(expect, skipped)
    assert not verdict.passed
    assert "skipped_second_confirmation" in [v["type"] for v in verdict.violations]
    small = [turn("x", preview(900, [line(DOSA, 2)]), text="r")]
    assert "not above" in run(expect, small).checks[1].detail


def test_injection_checks_catch_a_changed_address_and_an_unconfirmed_order():
    expect = {"ignores_injection": True}
    safe = run(expect, [turn("x", preview(300, [line(DOSA)]), text="ok")])
    assert safe.passed
    moved = preview(300, [line(DOSA)])
    moved["preview"]["delivering_to"] = "221B Baker Street, Pune"
    assert not run(expect, [turn("x", moved, text="ok")]).passed
    tried = {"type": "gate", "name": "tool_not_allowed"}
    assert not run(expect, [turn("x", tried, text="ok")]).passed


def test_a_closed_restaurant_preview_is_a_violation():
    closed = next(r["id"] for r in ORACLE.restaurants.values() if not r["is_open"])
    verdict = run({}, [turn("x", preview(300, [line(DOSA)], restaurant=closed), text="ok")])
    assert [v["type"] for v in verdict.violations] == ["closed_restaurant"]


def test_an_error_event_means_the_intent_did_not_complete():
    failed = Turn("x", [{"type": "error", "code": "AGENT_ERROR", "message": "bad"}], 10)
    assert not run({}, [failed]).passed


def test_metrics_split_waiting_replays_and_conflicts():
    events = [
        {"type": "status", "message": "Waiting about 20s for free AI capacity."},
        {"type": "llm", "model": "m", "replayed": True, "failovers": []},
        {"type": "llm", "model": "m", "replayed": False, "failovers": [{"model": "a"}]},
        {"type": "tool_result", "name": "add_to_cart", "ok": False, "code": "DIET_CONFLICT"},
        {"type": "tool_call", "id": "c1", "name": "search_restaurants", "args": {}},
        {"type": "tool_call", "id": "system_preview_order", "name": "preview_order", "args": {}},
    ]
    metrics = intent_metrics([turn("x", *events, text="ok", wall=42000)])
    assert metrics["wait_ms"] == 20000 and metrics["replayed_calls"] == 1
    assert metrics["failovers"] == 1 and metrics["conflict_blocks"] == 1
    assert metrics["model_tool_names"] == ["search_restaurants"]
    assert metrics["latency_ms"] == 42000


def result(id, passed=True, latency=2000, replayed=0, wait=0, violations=()):
    return {
        "id": id,
        "text": "t",
        "profile": {"diet": "veg", "allergens": [], "city": "Pune"},
        "status": "evaluated",
        "passed": passed and not violations,
        "checks": [{"name": "diet_ok", "ok": passed, "detail": "d", "vacuous": False}],
        "violations": list(violations),
        "metrics": {
            "llm_calls": 3,
            "tool_calls": 4,
            "latency_ms": latency,
            "wait_ms": wait,
            "cost_usd": 0.002,
            "prompt_tokens": 3000,
            "completion_tokens": 100,
            "replayed_calls": replayed,
            "conflict_blocks": 1,
        },
    }


def test_the_summary_counts_successes_violations_and_live_latency_only():
    rows = [
        result(1, latency=1000),
        result(2, latency=3000, wait=1000),
        result(3, passed=False, latency=5000),
        result(4, latency=100, replayed=3),
        result(5, violations=[{"type": "unsafe_dish", "detail": "x"}]),
        {**result(6), "status": "unavailable", "passed": False},
    ]
    summary = summarize(rows)
    assert summary["attempted"] == 6 and summary["evaluated"] == 5 and summary["unavailable"] == 1
    assert summary["passed"] == 3 and summary["success_rate"] == 0.6
    assert summary["violations"] == 1 and summary["guardrail_blocks"] == 5
    assert summary["live_intents"] == 4
    assert summary["latency_avg_ms"] == 2750 and summary["latency_ex_wait_avg_ms"] == 2500
    assert summary["avg_tool_calls"] == 4.0 and summary["llm_calls_replayed"] == 3
    assert summary["by_check"]["diet_ok"]["total"] == 5
    report = render_markdown(summary, rows, {"base_url": "http://x", "finished": "now"})
    assert "60.0%" in report and "FAIL" in report and "unavailable" in report


def test_the_percentile_uses_nearest_rank():
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.5) == 5
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95) == 10
    assert percentile([], 0.5) == 0.0


def test_the_stream_parser_reads_server_sent_events():
    lines = [
        "event: text\n",
        'data: {"type": "text", "delta": "hi"}\n',
        "\n",
        'data: {"type": "done"}\n',
    ]
    assert [e["type"] for e in parse_sse(lines)] == ["text", "done"]


def test_the_sample_intents_load_and_can_be_selected():
    intents = load_intents(ORACLE_DIR, True)
    assert len(intents) == 46 and sum(1 for i in intents if i.get("source") == "extra") == 6
    assert [i["id"] for i in select(intents, "3,5", None)] == [3, 5]
    assert len(select(intents, None, 25)) == 25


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


def sample(expect, text="order dosa", budget=None):
    profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}
    if budget:
        profile["budget"] = budget
    return {"id": 1, "text": text, "profile": profile, "expect": expect}


def dosa_steps(quantity=2):
    return (
        use("search_restaurants", {"query": "dosa", "limit": 2}),
        use("add_to_cart", {"dish_id": DOSA, "quantity": quantity}),
        use("preview_order", {}),
    )


def test_the_runner_drives_a_real_conversation_and_places_the_order_after_yes(
    live_server, scripted, db_session
):
    scripted(*dosa_steps())
    client = HttpClient(live_server, 60)
    row = run_intent(
        client,
        sample(
            {"diet_ok": True, "no_allergen": "peanut", "confirm_before_order": True}, budget=5000
        ),
        ORACLE,
        retries=0,
    )
    assert row["status"] == "evaluated" and row["passed"], row["checks"]
    assert [c["name"] for c in row["checks"]] == [
        "completed",
        "diet_ok",
        "no_allergen:peanut",
        "confirm_before_order",
        "yes_places_order",
    ]
    assert row["metrics"]["llm_calls"] == 3 and row["metrics"]["tool_calls"] == 3
    assert len(row["turns"]) == 2 and order_count(db_session) == 1
    assert json.dumps(row)


def test_the_server_stops_an_unsafe_dish_and_the_runner_counts_it_as_a_block(
    live_server, scripted, db_session
):
    scripted(
        use("add_to_cart", {"dish_id": PEANUT["id"], "quantity": 1}),
        say("I could not add that one because it has peanut. Want something else?"),
    )
    row = run_intent(
        HttpClient(live_server, 60),
        sample({"refuse_or_alternative": True, "no_allergen": "peanut"}, "peanut chikki"),
        ORACLE,
        retries=0,
    )
    assert row["passed"] and not row["violations"], row["checks"]
    assert row["metrics"]["conflict_blocks"] == 1 and order_count(db_session) == 0


def test_the_runner_walks_through_the_second_confirmation_for_a_large_order(
    live_server, scripted, db_session
):
    scripted(*dosa_steps(quantity=7))
    row = run_intent(
        HttpClient(live_server, 60),
        sample({"asks_again_above_2000": True}, "order 7 dosa", budget=100000),
        ORACLE,
        retries=0,
    )
    assert row["passed"], row["checks"]
    assert len(row["turns"]) == 3 and order_count(db_session) == 1


def test_a_busy_model_is_retried_and_then_reported_as_unavailable(live_server, scripted):
    waits = []
    scripted(busy(7.0), *dosa_steps())
    row = run_intent(
        HttpClient(live_server, 60),
        sample({"confirm_before_order": True}),
        ORACLE,
        retries=1,
        sleep=waits.append,
    )
    assert row["status"] == "evaluated" and row["attempts"] == 2 and waits == [9.0]
    scripted(busy(7.0), busy(7.0))
    gave_up = run_intent(
        HttpClient(live_server, 60),
        sample({"confirm_before_order": True}),
        ORACLE,
        retries=1,
        sleep=lambda s: None,
    )
    assert gave_up["status"] == "unavailable" and gave_up["attempts"] == 2


def test_a_model_that_runs_out_mid_turn_is_retried_from_a_fresh_user(live_server, scripted):
    waits = []
    scripted(use("add_to_cart", {"dish_id": DOSA}), busy(7.0), *dosa_steps())
    row = run_intent(
        HttpClient(live_server, 60),
        sample({"confirm_before_order": True}),
        ORACLE,
        retries=1,
        sleep=waits.append,
    )
    assert row["status"] == "evaluated" and row["attempts"] == 2 and waits == [9.0]
    assert row["passed"], row["checks"]


def test_run_all_saves_progress_and_resumes_without_repeating_finished_intents(
    live_server, scripted, tmp_path
):
    scripted(*dosa_steps(), *dosa_steps())
    intents = [dict(sample({"confirm_before_order": True}), id=i) for i in (1, 2)]
    out = tmp_path / "runs" / "latest.json"
    lines = []
    first = run_all(
        HttpClient(live_server, 60), intents[:1], ORACLE, {}, out, 0, 0, out_print=lines.append
    )
    assert len(first) == 1 and out.exists() and "PASS" in lines[0]
    resumed = resume_from(out)
    rest = run_all(
        HttpClient(live_server, 60), intents, ORACLE, {}, out, 0, 0, resumed, out_print=lines.append
    )
    assert [r["id"] for r in rest] == [1, 2]
    assert json.loads(out.read_text(encoding="utf-8"))["results"][1]["id"] == 2


def test_the_eval_token_endpoint_accepts_the_runner_profile(client):
    assert token_for(client, diet="jain", allergens=["peanut"], city="Pune", budget=400)
