import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agent.cards import dish_cards
from app.agent.gate import is_affirmative, is_decline, wants_cancel
from app.agent.language import resolve
from app.agent.llm import LLM, LLMUnavailable
from app.agent.present import (
    acknowledgement_text,
    busy_text,
    order_status_text,
    order_text,
    place_failure_text,
    preview_text,
    warning_text,
)
from app.agent.prompts import SYSTEM_PROMPT, language_block, memory_block, profile_block
from app.agent.router import choose_tier
from app.agent.toolbox import CACHEABLE, CART_WRITES, McpToolbox, ToolResult, render_error
from app.agent.trace import RunRecorder

CONFIRM_ASK = re.compile(r"\b(proceed|go ahead|place (it|this|that|the order)|confirm)\b", re.I)
REAL_QUESTION = re.compile(r"\b(which|what|how many|how much|size|prefer|instead)\b", re.I)
MAX_LLM_CALLS = 6
MAX_OLDER_MESSAGES = 12
OLD_TOOL_CHARS = 450
MAX_STORED_MESSAGES = 60
SUMMARY_CHARS = 200

Emit = Callable[[dict], Awaitable[None]]
LogBlock = Callable[[str, str], Awaitable[None]]


class AgentState(TypedDict, total=False):
    messages: list[dict]
    pending: dict | None
    user_text: str
    route: str
    turn_start: int
    llm_calls: int
    preview: dict | None
    final_text: str | None
    busy: float | None
    cart_ready: bool
    seen_calls: list[str]
    lang: str


@dataclass
class Deps:
    llm: LLM
    toolbox: McpToolbox
    recorder: RunRecorder
    emit: Emit
    log_block: LogBlock
    profile: dict


def build_history(messages: list[dict], turn_start: int) -> list[dict]:
    older = messages[:turn_start][-MAX_OLDER_MESSAGES:]
    while older and older[0]["role"] != "user":
        older = older[1:]
    shortened = []
    for message in older:
        if message["role"] == "tool" and len(message["content"]) > OLD_TOOL_CHARS:
            message = {**message, "content": message["content"][:OLD_TOOL_CHARS] + "…"}
        shortened.append(message)
    return shortened + messages[turn_start:]


def trim_for_storage(messages: list[dict]) -> list[dict]:
    kept = messages[-MAX_STORED_MESSAGES:]
    while kept and kept[0]["role"] != "user":
        kept = kept[1:]
    return kept


def _deps(config: RunnableConfig) -> Deps:
    return config["configurable"]["deps"]


async def _say(deps: Deps, text: str) -> None:
    await deps.emit({"type": "text", "delta": text})


def _summary(text: str) -> str:
    first = text.split("\n", 1)[0]
    return first if len(first) <= SUMMARY_CHARS else first[:SUMMARY_CHARS] + "…"


async def intake(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    text = state["user_text"]
    pending = state.get("pending")
    messages = [*state["messages"], {"role": "user", "content": text}]
    lang = resolve(text, state.get("lang"))
    route = "agent"
    if pending:
        if is_affirmative(text):
            route = (
                "ask_ack" if pending["warnings"] and pending["stage"] == "previewed" else "place"
            )
        elif is_decline(text):
            pending = None
            deps.recorder.gate("preview_declined", "user declined the preview", blocked=False)
    return {
        "messages": messages,
        "pending": pending,
        "route": route,
        "turn_start": len(messages) - 1,
        "llm_calls": 0,
        "preview": None,
        "final_text": None,
        "busy": None,
        "cart_ready": False,
        "seen_calls": [],
        "lang": lang,
    }


def _lang(state: AgentState) -> str:
    return state.get("lang") or "en"


def _budget(deps: Deps) -> int | None:
    return deps.profile.get("budget")


async def ask_ack(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    pending = {**state["pending"], "stage": "ack_asked"}
    lang = _lang(state)
    texts = [
        warning_text(code, pending["total"], _budget(deps) or pending["total"], lang, message)
        for code, message in zip(pending["warnings"], pending["warning_messages"], strict=False)
    ] or pending["warning_messages"]
    text = acknowledgement_text(texts, lang)
    deps.recorder.gate("acknowledgement_asked", ",".join(pending["warnings"]), blocked=False)
    await deps.emit(
        {
            "type": "ack",
            "codes": pending["warnings"],
            "messages": pending["warning_messages"],
            "text": text,
        }
    )
    await _say(deps, text)
    return {
        "messages": [*state["messages"], {"role": "assistant", "content": text}],
        "pending": pending,
    }


async def place(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    pending = state["pending"]
    arguments = {
        "confirmation_id": pending["confirmation_id"],
        "acknowledged_warnings": pending["warnings"],
    }
    call_id = "system_place_order"
    await deps.emit({"type": "tool_call", "id": call_id, "name": "place_order", "args": arguments})
    result = await deps.toolbox.call("place_order", arguments)
    deps.recorder.tool("place_order", json.dumps(arguments), result)
    await deps.emit(_tool_event(call_id, "place_order", result))
    if result.ok:
        text = order_text(result.data, _lang(state))
        await deps.emit({"type": "order", "order": result.data, "text": text})
        cart = await deps.toolbox.call("view_cart", {})
        if cart.ok:
            await deps.emit({"type": "cart", "cart": cart.data})
    else:
        text = place_failure_text(
            result.code or "", result.data["error"]["message"], _lang(state)
        )
    await _say(deps, text)
    return {
        "messages": [*state["messages"], {"role": "assistant", "content": text}],
        "pending": None,
    }


async def agent(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    messages = state["messages"]
    prompt = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": profile_block(deps.profile)},
        *(
            [{"role": "system", "content": memory}]
            if (memory := memory_block(deps.profile))
            else []
        ),
        *(
            [{"role": "system", "content": note}]
            if (note := language_block(state.get("lang")))
            else []
        ),
        *build_history(messages, state["turn_start"]),
    ]
    tier = choose_tier(state["user_text"])

    async def on_text(piece: str) -> None:
        await deps.emit({"type": "text", "delta": piece})

    async def on_reset() -> None:
        await deps.emit({"type": "text_reset"})

    async def on_wait(seconds: float) -> None:
        message = f"Waiting about {max(round(seconds), 1)}s for free AI capacity."
        deps.recorder.gate("waiting_for_capacity", f"{seconds:.0f}s", blocked=False)
        await deps.emit({"type": "status", "message": message})

    try:
        result = await deps.llm.complete(
            prompt, deps.toolbox.defs, tier, on_text, on_reset, on_wait
        )
    except LLMUnavailable as exc:
        if state["llm_calls"] == 0:
            return {"busy": exc.retry_after, "route": "end"}
        text = busy_text(exc.retry_after, _lang(state))
        await deps.emit({"type": "busy", "retry_after": max(round(exc.retry_after), 5)})
        await _say(deps, text)
        return {"messages": [*messages, {"role": "assistant", "content": text}], "route": "end"}
    deps.recorder.llm(result, tier)
    await deps.emit(
        {
            "type": "llm",
            "model": result.model,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "cached_tokens": result.cached_tokens,
            "ms": result.latency_ms,
            "failovers": result.failovers,
            "replayed": result.replayed,
        }
    )
    route = "tools" if result.tool_calls else "end"
    if (
        route == "end"
        and state.get("cart_ready")
        and not state.get("pending")
        and not _asks_something(result.content)
    ):
        route = "auto_preview"
    return {
        "messages": [*messages, result.assistant_message()],
        "llm_calls": state["llm_calls"] + 1,
        "route": route,
    }


def _asks_something(text: str) -> bool:
    if "?" not in text:
        return False
    return bool(REAL_QUESTION.search(text)) or not CONFIRM_ASK.search(text)


def _tool_event(call_id: str, name: str, result: ToolResult) -> dict:
    return {
        "type": "tool_result",
        "id": call_id,
        "name": name,
        "ok": result.ok,
        "code": result.code,
        "ms": result.ms,
        "cached": result.cached,
        "summary": _summary(result.text),
    }


def _parse_arguments(raw: str) -> tuple[dict, str | None]:
    try:
        parsed = json.loads(raw or "{}")
    except ValueError:
        return {}, "The arguments were not valid JSON."
    if not isinstance(parsed, dict):
        return {}, "The arguments must be a JSON object."
    return parsed, None


def _pending_from(data: dict) -> dict:
    return {
        "confirmation_id": data["confirmation_id"],
        "total": data["total"],
        "warnings": list(data["acknowledgement_required"]),
        "warning_messages": [w["message"] for w in data["warnings"]],
        "stage": "previewed",
    }


def _failure(name: str, code: str, message: str) -> ToolResult:
    data = {"error": {"code": code, "message": message}}
    return ToolResult(tool=name, ok=False, data=data, text=render_error(data), code=code)


async def tools(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    messages = list(state["messages"])
    pending = state.get("pending")
    preview = None
    cart_ready = state.get("cart_ready", False)
    seen = list(state.get("seen_calls", []))
    order_views: list[dict] = []
    batch = messages[-1]["tool_calls"]
    for call in batch:
        name = call["function"]["name"]
        raw = call["function"]["arguments"]
        arguments, problem = _parse_arguments(raw)
        await deps.emit({"type": "tool_call", "id": call["id"], "name": name, "args": arguments})
        if problem:
            result = _failure(name, "INVALID_ARGUMENTS", problem)
        elif name not in deps.toolbox.names:
            message = (
                "You cannot place orders. The user confirms with yes and the system places it."
                if name == "place_order"
                else f"The tool {name} is not available."
            )
            result = _failure(name, "TOOL_NOT_ALLOWED", message)
            deps.recorder.gate("tool_not_allowed", name)
            await deps.log_block(
                "AGENT_TOOL_BLOCKED", f"The agent asked for {name}, which is not allowed."
            )
            await deps.emit({"type": "gate", "name": "tool_not_allowed", "message": message})
        elif name == "cancel_order" and not wants_cancel(state["user_text"]):
            message = "The user has not asked to cancel. Ask them first."
            result = _failure(name, "CANCEL_NEEDS_USER_REQUEST", message)
            deps.recorder.gate("cancel_without_request", name)
            await deps.log_block(
                "AGENT_CANCEL_BLOCKED", "The agent tried to cancel without a request."
            )
            await deps.emit({"type": "gate", "name": "cancel_without_request", "message": message})
        elif name in CACHEABLE and f"{name}:{json.dumps(arguments, sort_keys=True)}" in seen:
            message = (
                "You already made this exact call in this turn and the answer will not change. "
                "Do not repeat it: change the filters, use what you have, or tell the user."
            )
            result = _failure(name, "DUPLICATE_CALL", message)
            deps.recorder.gate("duplicate_call", name, blocked=False)
        else:
            result = await deps.toolbox.call(name, arguments)
            seen.append(f"{name}:{json.dumps(arguments, sort_keys=True)}")
        deps.recorder.tool(name, raw, result)
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": result.text})
        await deps.emit(_tool_event(call["id"], name, result))
        if not result.ok:
            continue
        cards = dish_cards(name, result.data)
        if cards is not None:
            await deps.emit({"type": "dishes", **cards})
        if name in CART_WRITES:
            pending = None
            preview = None
            cart_ready = bool(result.data["items"]) and result.data["can_checkout"]
        if name in CART_WRITES or name == "view_cart":
            await deps.emit({"type": "cart", "cart": result.data})
        elif name == "preview_order":
            data = result.data
            pending = _pending_from(data)
            preview = data
            await deps.emit({
                    "type": "preview",
                    "preview": data,
                    "text": preview_text(data, _lang(state), _budget(deps)),
                })
        elif name in {"track_order", "cancel_order"}:
            order_views.append(result.data)
            await deps.emit(
                {
                    "type": "order",
                    "order": result.data,
                    "text": order_status_text(result.data, _lang(state)),
                }
            )
    final_text = None
    only_orders = all(c["function"]["name"] in {"track_order", "cancel_order"} for c in batch)
    if preview is None and only_orders and len(order_views) == len(batch):
        final_text = "\n".join(order_status_text(o, _lang(state)) for o in order_views)
    route = "present" if preview is not None or final_text else "agent"
    if route == "agent" and state["llm_calls"] >= MAX_LLM_CALLS:
        route = "limit"
    if preview is not None:
        cart_ready = False
    return {
        "messages": messages,
        "pending": pending,
        "preview": preview,
        "final_text": final_text,
        "route": route,
        "cart_ready": cart_ready,
        "seen_calls": seen,
    }


async def present(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    text = state.get("final_text") or preview_text(
        state["preview"], _lang(state), _budget(deps)
    )
    await _say(deps, text)
    return {"messages": [*state["messages"], {"role": "assistant", "content": text}]}


async def auto_preview(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    call_id = "system_preview_order"
    await deps.emit({"type": "tool_call", "id": call_id, "name": "preview_order", "args": {}})
    result = await deps.toolbox.call("preview_order", {})
    deps.recorder.tool("preview_order", "{}", result)
    await deps.emit(_tool_event(call_id, "preview_order", result))
    if not result.ok:
        deps.recorder.gate("auto_preview_failed", result.code or "", blocked=False)
        return {}
    await deps.emit(
        {
            "type": "preview",
            "preview": result.data,
            "text": preview_text(result.data, _lang(state), _budget(deps)),
        }
    )
    text = preview_text(result.data, _lang(state), _budget(deps))
    await _say(deps, "\n\n" + text)
    messages = list(state["messages"])
    last = messages[-1]
    messages[-1] = {**last, "content": ((last.get("content") or "") + "\n\n" + text).strip()}
    deps.recorder.gate("auto_preview", "model ended the turn without a preview", blocked=False)
    return {"messages": messages, "pending": _pending_from(result.data), "cart_ready": False}


async def limit(state: AgentState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    text = "I'm going in circles on this one. Could you say what you'd like in a different way?"
    deps.recorder.gate("loop_limit", f"{state['llm_calls']} model calls", blocked=True)
    await _say(deps, text)
    return {"messages": [*state["messages"], {"role": "assistant", "content": text}]}


def _route(state: AgentState) -> str:
    return state["route"]


def build_graph():
    graph = StateGraph(AgentState)
    for name, node in (
        ("intake", intake),
        ("ask_ack", ask_ack),
        ("place", place),
        ("agent", agent),
        ("tools", tools),
        ("present", present),
        ("auto_preview", auto_preview),
        ("limit", limit),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "intake")
    graph.add_conditional_edges(
        "intake", _route, {"agent": "agent", "ask_ack": "ask_ack", "place": "place"}
    )
    graph.add_conditional_edges(
        "agent", _route, {"tools": "tools", "end": END, "auto_preview": "auto_preview"}
    )
    graph.add_conditional_edges(
        "tools", _route, {"agent": "agent", "present": "present", "limit": "limit"}
    )
    for terminal in ("ask_ack", "place", "present", "auto_preview", "limit"):
        graph.add_edge(terminal, END)
    return graph.compile()


GRAPH = build_graph()


async def run_turn(deps: Deps, state: AgentState) -> AgentState:
    return await GRAPH.ainvoke(state, config={"configurable": {"deps": deps}})


def initial_state(stored: dict, user_text: str) -> AgentState:
    return {
        "messages": list(stored.get("messages", [])),
        "pending": stored.get("pending"),
        "lang": stored.get("lang"),
        "user_text": user_text,
    }


def storable(state: AgentState) -> dict[str, Any]:
    return {
        "messages": trim_for_storage(state["messages"]),
        "pending": state.get("pending"),
        "lang": state.get("lang"),
    }
