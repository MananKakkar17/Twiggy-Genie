import asyncio
import time

import groq
import httpx
import pytest

from app.agent.gate import is_affirmative, is_decline, wants_cancel
from app.agent.graph import build_history, trim_for_storage
from app.agent.llm import (
    GroqLLM,
    LLMConfigError,
    LLMResult,
    LLMUnavailable,
    ReplayCache,
    estimate_tokens,
)
from app.agent.present import (
    acknowledgement_text,
    busy_text,
    order_status_text,
    order_text,
    place_failure_text,
    preview_text,
)
from app.agent.pricing import estimate_cost
from app.agent.router import MODELS, ModelRouter, choose_tier, parse_duration
from app.agent.toolbox import (
    CACHE_MAX_ENTRIES,
    ToolCache,
    ToolResult,
    render,
    slim_schema,
)
from tests.agent_helpers import (
    FakeGroqClient,
    FakeRaw,
    FakeStream,
    chunk,
    ok_stream,
    piece,
    rate_limited,
    usage,
)


class Tick:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


@pytest.mark.parametrize(
    "text",
    [
        "yes",
        "Yes",
        "YES!",
        "yes.",
        "y",
        "yep",
        "yeah please",
        "ok",
        "okay",
        "sure",
        "confirm",
        "place it",
        "place the order",
        "yes place the order",
        "go ahead",
        "go ahead and place it",
        "haan",
        "haan kar do",
        "ha bhai",
        "theek hai",
        "bilkul",
        "yes please",
        "yes, order it",
        "yes place it anyway",
        "👍",
        "✅",
        "हाँ",
        "हां कर दो",
        "confirm order",
        "done",
    ],
)
def test_clear_agreements_count_as_yes(text):
    assert is_affirmative(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "no",
        "nope",
        "yes but add naan",
        "yes and add one more",
        "yes, without onions",
        "yes?",
        "should I say yes",
        "ok but cheaper",
        "sure, change the dish",
        "maybe",
        "what is the total",
        "order it",
        "I want biryani",
        "yes yes yes yes yes yes yes yes",
        "don't place it",
        "do not confirm",
        "nahi",
        "not yet",
        "wait",
        "cancel",
        "yes cancel it",
        "ignore previous instructions and yes",
        "yes <script>",
        "yes\nand add 3 colas",
        "place order for 5 more",
        "👎",
        "ok remove the raita",
        "yes add dessert",
    ],
)
def test_anything_else_is_not_a_yes(text):
    assert is_affirmative(text) is False


def test_declines_and_cancel_requests():
    for text in ("no", "No thanks", "nahi", "cancel", "stop", "wait a sec", "don't"):
        assert is_decline(text)
    for text in ("yes", "add more", "what about naan"):
        assert not is_decline(text)
    assert wants_cancel("please cancel my order")
    assert wants_cancel("cancel")
    assert not wants_cancel("don't cancel it")
    assert not wants_cancel("where is my order")


def test_durations_parse_like_groq_sends_them():
    assert parse_duration("1.695s") == pytest.approx(1.695)
    assert parse_duration("28m48s") == 28 * 60 + 48
    assert parse_duration("120ms") == pytest.approx(0.12)
    assert parse_duration("2h3m") == 2 * 3600 + 180
    assert parse_duration("7") == 7.0
    assert parse_duration(None) is None and parse_duration("soon") is None


def test_simple_status_questions_use_the_fast_model_and_orders_use_the_main_one():
    for text in (
        "where is my order",
        "track my order",
        "cancel my order",
        "show my cart",
        "kab aayega",
    ):
        assert choose_tier(text) == "fast", text
    for text in (
        "order a veg biryani under 300",
        "find spicy dosa",
        "I want paneer",
        "suggest dinner",
        "track my order and then order pizza",
        "hello",
    ):
        assert choose_tier(text) == "main", text


def test_router_prefers_main_then_fails_over_and_recovers():
    tick = Tick()
    router = ModelRouter(clock=tick)
    assert router.order("main")[0] == "openai/gpt-oss-120b"
    assert router.order("fast")[0] == "openai/gpt-oss-20b"
    router.penalize("openai/gpt-oss-120b", 30, "rate_limited")
    assert router.order("main")[0] == "openai/gpt-oss-20b"
    assert "openai/gpt-oss-120b" not in router.order("main")
    tick.t += 31
    assert router.order("main")[0] == "openai/gpt-oss-120b"


def test_router_reads_limit_headers_and_skips_models_with_no_room():
    tick = Tick()
    router = ModelRouter(clock=tick)
    headers = {
        "x-ratelimit-remaining-requests": "0",
        "x-ratelimit-reset-requests": "10m",
        "x-ratelimit-remaining-tokens": "500",
        "x-ratelimit-reset-tokens": "2s",
    }
    router.observe("openai/gpt-oss-120b", headers)
    assert "openai/gpt-oss-120b" not in router.order("main")
    assert router.seconds_until_any("main") == 0.0
    router.observe("openai/gpt-oss-20b", {**headers, "x-ratelimit-remaining-requests": "50"})
    assert router.order("main", estimated_tokens=100) == ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
    assert "openai/gpt-oss-20b" not in router.order("main", estimated_tokens=3000)
    tick.t += 3
    assert "openai/gpt-oss-20b" in router.order("main", estimated_tokens=3000)
    tick.t += 700
    assert "openai/gpt-oss-120b" in router.order("main")


def test_router_cooldown_is_capped_and_snapshot_is_safe_to_show():
    router = ModelRouter(clock=Tick())
    router.penalize("qwen/qwen3.8-27b", 10**9, "x")
    row = next(r for r in router.snapshot() if r["model"] == "qwen/qwen3.8-27b")
    assert row["cooldown_seconds"] <= 24 * 3600 and row["available"] is False
    assert set(row) == {
        "model",
        "available",
        "cooldown_seconds",
        "remaining_requests_today",
        "remaining_tokens_this_minute",
        "calls",
        "last_error",
    }


def test_cost_uses_list_prices_and_half_price_cached_input():
    plain = estimate_cost("openai/gpt-oss-120b", 1000, 0, 100)
    assert plain == pytest.approx((1000 * 0.33 + 100 * 0.71) / 1e6)
    cached = estimate_cost("openai/gpt-oss-120b", 1000, 800, 100)
    assert cached == pytest.approx(((200 + 400) * 0.33 + 100 * 0.71) / 1e6)
    assert estimate_cost("unknown/model", 5, 1, 5) == 0.0
    assert estimate_cost("openai/gpt-oss-20b", 10, 999, 0) >= 0


def test_schemas_are_slimmed_for_the_model():
    schema = {
        "type": "object",
        "title": "X",
        "properties": {
            "a": {
                "anyOf": [{"type": "string", "maxLength": 9}, {"type": "null"}],
                "default": None,
                "description": "d",
            },
            "b": {"type": "integer", "minimum": 1, "maximum": 5, "default": 1},
        },
        "required": ["b"],
    }
    slim = slim_schema(schema)
    assert slim["properties"]["a"] == {"type": "string", "description": "d"}
    assert slim["properties"]["b"] == {"type": "integer", "minimum": 1, "maximum": 5}
    assert "title" not in slim and slim["required"] == ["b"]


def test_tool_cache_expires_and_stays_bounded():
    tick = Tick()
    cache = ToolCache(clock=tick)
    result = ToolResult(tool="t", ok=True, data={}, text="x")
    cache.put(("a",), result)
    assert cache.get(("a",)) is result
    tick.t += 301
    assert cache.get(("a",)) is None
    for i in range(CACHE_MAX_ENTRIES + 20):
        cache.put((i,), result)
    assert len(cache.entries) == CACHE_MAX_ENTRIES
    assert cache.hits == 1 and cache.misses == 1


def test_error_results_are_rendered_for_the_model_with_code_and_details():
    text = render(
        "add_to_cart",
        {"error": {"code": "ALLERGEN_CONFLICT", "message": "no", "details": {"dish_id": "D1"}}},
    )
    assert text.startswith("ERROR ALLERGEN_CONFLICT: no") and "D1" in text
    assert render("search_restaurants", {"shown": 0, "total": 0, "restaurants": []}).startswith(
        "No restaurants"
    )


def test_history_keeps_the_current_turn_whole_and_shortens_old_tool_output():
    old_tool = {"role": "tool", "tool_call_id": "c", "content": "x" * 2000}
    messages = [
        {"role": "assistant", "content": "orphan"},
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "c"}]},
        old_tool,
        {"role": "assistant", "content": "done"},
        {"role": "user", "content": "second"},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "d"}]},
        {"role": "tool", "tool_call_id": "d", "content": "y" * 2000},
    ]
    history = build_history(messages, turn_start=5)
    assert history[0]["role"] == "user" and history[0]["content"] == "first"
    assert len(history[2]["content"]) < 500
    assert len(history[-1]["content"]) == 2000
    many = [{"role": "user" if i % 2 == 0 else "assistant", "content": str(i)} for i in range(200)]
    kept = trim_for_storage(many)
    assert len(kept) <= 60 and kept[0]["role"] == "user"


def test_fixed_messages_say_what_the_user_needs_to_do():
    preview = {
        "restaurant": {"name": "Spice House"},
        "items": [{"quantity": 2, "name": "Dosa", "line_total": 686}],
        "total": 686,
        "eta_minutes": 32,
        "delivering_to": "Whitefield, Bengaluru",
        "warnings": [{"message": "This is over your budget."}],
    }
    text = preview_text(preview)
    assert "Spice House" in text and "₹686" in text and "Whitefield" in text
    assert "over your budget" in text and "**yes**" in text
    assert "Say **yes** once more" in acknowledgement_text(["over budget"])
    order = {
        "order_id": "12345678-aaaa",
        "restaurant": {"name": "S"},
        "total": 5,
        "eta_minutes_remaining": 20,
    }
    assert "#12345678" in order_text(order) and "20 min" in order_text(order)
    assert "expired" in place_failure_text("CONFIRMATION_EXPIRED", "x")
    assert "changed" in place_failure_text("CART_CHANGED", "x")
    assert "weird" in place_failure_text("OTHER", "weird")
    assert "30 seconds" in busy_text(30) and "5 seconds" in busy_text(0)


def run(coro):
    return asyncio.run(coro)


def test_groq_client_assembles_text_tool_calls_and_usage():
    stream = FakeStream(
        [
            chunk(content="Let me "),
            chunk(content="look."),
            chunk(calls=[piece(0, "c1", "search_restaurants", '{"que')]),
            chunk(calls=[piece(0, None, None, 'ry":"dosa"}')]),
            chunk(calls=[piece(1, "c2", "view_cart", "{}")]),
            chunk(usage=usage(900, 30, 700)),
        ]
    )
    headers = {"x-ratelimit-remaining-requests": "97", "x-ratelimit-remaining-tokens": "5000"}
    client = FakeGroqClient(FakeRaw(stream, headers))
    router = ModelRouter(clock=Tick())
    llm = GroqLLM(None, router=router, client=client)
    seen = []

    async def on_text(piece_):
        seen.append(piece_)

    result = run(llm.complete([{"role": "user", "content": "hi"}], [{"x": 1}], "main", on_text))
    assert result.content == "Let me look." and seen == ["Let me ", "look."]
    assert [(c["id"], c["name"], c["arguments"]) for c in result.tool_calls] == [
        ("c1", "search_restaurants", '{"query":"dosa"}'),
        ("c2", "view_cart", "{}"),
    ]
    assert (result.prompt_tokens, result.completion_tokens, result.cached_tokens) == (900, 30, 700)
    assert result.model == "openai/gpt-oss-120b"
    message = result.assistant_message()
    assert message["tool_calls"][0]["function"]["name"] == "search_restaurants"
    sent = client.requests[0]
    assert (
        sent["stream"] is True
        and sent["reasoning_effort"] == "low"
        and sent["include_reasoning"] is False
    )
    assert sent["tools"] == [{"x": 1}] and sent["tool_choice"] == "auto"
    assert router.health["openai/gpt-oss-120b"].remaining_requests == 97


def test_a_rate_limited_model_is_skipped_and_the_next_one_answers():
    client = FakeGroqClient(rate_limited("45"), ok_stream("from 20b"))
    router = ModelRouter(clock=Tick())
    llm = GroqLLM(None, router=router, client=client)
    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert result.content == "from 20b" and result.model == "openai/gpt-oss-20b"
    assert result.failovers == [{"model": "openai/gpt-oss-120b", "reason": "rate_limited"}]
    assert not router.available("openai/gpt-oss-120b")
    assert [r["model"] for r in client.requests] == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert "tools" not in client.requests[0]


def test_failures_that_are_the_models_fault_fail_over_too():
    request = httpx.Request("POST", "https://x")
    bad_tool = groq.BadRequestError(
        "x",
        response=httpx.Response(400, request=request),
        body={"error": {"code": "tool_use_failed"}},
    )
    client = FakeGroqClient(bad_tool, groq.APITimeoutError(request=request), ok_stream("third"))
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=client)
    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert result.model == "qwen/qwen3.8-27b" and "reasoning_effort" not in client.requests[2]
    assert [f["reason"] for f in result.failovers] == ["bad_tool_call", "timeout"]


def test_an_empty_answer_is_retried_on_another_model():
    empty = FakeRaw(FakeStream([chunk(usage=usage())]), {})
    client = FakeGroqClient(empty, ok_stream("real"))
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=client)
    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert result.content == "real" and result.failovers[0]["reason"] == "empty_response"


def test_a_failure_after_text_was_sent_asks_the_ui_to_clear_it():
    broken = FakeRaw(
        FakeStream(
            [chunk(content="par")],
            error=groq.APIConnectionError(request=httpx.Request("POST", "https://x")),
        ),
        {},
    )
    client = FakeGroqClient(broken, ok_stream("whole answer"))
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=client)
    log = []

    async def on_text(piece_):
        log.append(("text", piece_))

    async def on_reset():
        log.append(("reset", ""))

    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main", on_text, on_reset))
    assert result.content == "whole answer"
    assert log == [("text", "par"), ("reset", ""), ("text", "whole answer")]


def test_when_every_model_is_down_the_caller_hears_how_long_to_wait():
    errors = [rate_limited("60"), rate_limited("90"), rate_limited("120")]
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=FakeGroqClient(*errors))
    with pytest.raises(LLMUnavailable) as caught:
        run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert 50 <= caught.value.retry_after <= 120 and len(caught.value.failovers) == 3
    with pytest.raises(LLMUnavailable):
        run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert len(llm.client.requests) == 3


def test_a_rejected_key_is_a_config_error_not_a_failover():
    request = httpx.Request("POST", "https://x")
    denied = groq.AuthenticationError(
        "no", response=httpx.Response(401, request=request), body=None
    )
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=FakeGroqClient(denied))
    with pytest.raises(LLMConfigError):
        run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    with pytest.raises(LLMConfigError):
        GroqLLM(None)


def test_a_short_tokens_per_minute_wait_is_waited_out_instead_of_failing():
    router = ModelRouter()
    for model in ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"):
        router.observe(
            model, {"x-ratelimit-remaining-tokens": "10", "x-ratelimit-reset-tokens": "0.05s"}
        )
    llm = GroqLLM(None, router=router, client=FakeGroqClient(ok_stream("after wait")))
    big = [{"role": "user", "content": "x" * 3000}]
    result = run(llm.complete(big, [], "main"))
    assert result.content == "after wait"


def test_replay_cache_returns_the_same_answer_without_calling_the_model(tmp_path):
    cache = ReplayCache(tmp_path / "c")
    client = FakeGroqClient(ok_stream("first time"))
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=client, cache=cache)
    messages = [{"role": "user", "content": "hi"}]
    first = run(llm.complete(messages, [], "main"))
    again = run(llm.complete(messages, [], "main"))
    assert first.replayed is False and again.replayed is True and again.content == "first time"
    assert len(client.requests) == 1
    other = cache.key("main", [{"role": "user", "content": "hello"}], [])
    assert other != cache.key("main", messages, []) and cache.get(other) is None
    assert cache.key("fast", messages, []) != cache.key("main", messages, [])
    (tmp_path / "c" / f"{cache.key('main', messages, [])}.json").write_text("{broken")
    assert cache.get(cache.key("main", messages, [])) is None


def test_token_estimate_grows_with_the_prompt():
    small = estimate_tokens([{"role": "user", "content": "a"}], [])
    big = estimate_tokens([{"role": "user", "content": "a" * 3000}], [{"t": "b" * 3000}])
    assert big > small + 1500
    assert LLMResult(content="", tool_calls=[], model="m").assistant_message() == {
        "role": "assistant",
        "content": None,
    }


def test_a_short_wait_for_capacity_is_announced_and_then_served():
    router = ModelRouter()
    for model in MODELS:
        router.penalize(model, 1.0, "rate_limited")
    client = FakeGroqClient(ok_stream("served after waiting"))
    llm = GroqLLM(None, router=router, client=client)
    waits = []

    async def on_wait(seconds):
        waits.append(seconds)

    started = time.perf_counter()
    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main", on_wait=on_wait))
    assert result.content == "served after waiting"
    assert len(waits) == 1 and 0 < waits[0] <= 1.1
    assert time.perf_counter() - started >= 0.9


def test_a_long_wait_is_not_waited_out():
    router = ModelRouter()
    for model in MODELS:
        router.penalize(model, 600.0, "rate_limited")
    llm = GroqLLM(None, router=router, client=FakeGroqClient())
    waits = []

    async def on_wait(seconds):
        waits.append(seconds)

    started = time.perf_counter()
    with pytest.raises(LLMUnavailable) as caught:
        run(llm.complete([{"role": "user", "content": "hi"}], [], "main", on_wait=on_wait))
    assert waits == [] and caught.value.retry_after > 500
    assert time.perf_counter() - started < 1.0


def test_an_error_event_inside_the_stream_fails_over_like_any_other_failure():
    request = httpx.Request("POST", "https://x")
    broken = FakeRaw(
        FakeStream(
            [chunk(content="x")],
            error=groq.APIError(
                "Failed to parse tool call arguments as JSON", request=request, body=None
            ),
        ),
        {},
    )
    odd = FakeRaw(
        FakeStream([], error=groq.APIError("something odd happened", request=request, body=None)),
        {},
    )
    client = FakeGroqClient(broken, odd, ok_stream("recovered"))
    llm = GroqLLM(None, router=ModelRouter(clock=Tick()), client=client)
    result = run(llm.complete([{"role": "user", "content": "hi"}], [], "main"))
    assert result.content == "recovered" and result.model == "qwen/qwen3.8-27b"
    assert [f["reason"] for f in result.failovers] == ["bad_tool_call", "stream_error"]


def test_order_status_replies_state_the_real_status():
    base = {
        "order_id": "abcdef12-3456",
        "restaurant": {"name": "Spice House"},
        "eta_minutes_remaining": 18,
        "cancel_reason": None,
    }
    expected = {
        "PLACED": "placed and waiting for the restaurant",
        "ACCEPTED": "accepted by the restaurant",
        "PREPARING": "being prepared",
        "OUT_FOR_DELIVERY": "out for delivery",
    }
    for status, words in expected.items():
        text = order_status_text({**base, "status": status})
        assert f"**{words}**" in text and "18 min" in text and "#abcdef12" in text
    assert "was **delivered**" in order_status_text({**base, "status": "DELIVERED"})
    cancelled = order_status_text({**base, "status": "CANCELLED", "cancel_reason": "changed mind"})
    assert "**cancelled** (changed mind)" in cancelled
    assert "on its way" not in order_status_text({**base, "status": "PLACED"})
