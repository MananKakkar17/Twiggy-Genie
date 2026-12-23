import json
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "http://twiggy.internal/mcp"
CALL_TIMEOUT_SECONDS = 30.0

MODEL_TOOLS: tuple[str, ...] = (
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "update_cart_item",
    "view_cart",
    "preview_order",
    "track_order",
    "cancel_order",
    "clear_cart",
)
CACHEABLE = frozenset({"search_restaurants", "get_menu"})
CART_WRITES = frozenset({"add_to_cart", "update_cart_item", "clear_cart"})
AGENT_DESCRIPTIONS = {
    "search_restaurants": "Find restaurants and matching dishes in the user's city. Results are already safe for the user's diet and allergens.",
    "get_menu": "Show one restaurant's menu. Check that it is open before adding dishes.",
    "add_to_cart": "Add a dish by id. Refused if it breaks the user's diet or allergens. A cart holds one restaurant; set replace_cart only if the user agreed to start a new cart.",
    "update_cart_item": "Set a dish's quantity in the cart. Quantity 0 removes it.",
    "view_cart": "Show the cart with total, budget, issues and warnings.",
    "preview_order": "Create the order preview for the user to confirm. Does not place anything.",
    "track_order": "Status of an order. Leave order_id empty for the latest order.",
    "cancel_order": "Cancel an order. Only when the user asked to cancel.",
    "clear_cart": "Empty the cart.",
}
MAX_MENU_LINES = 25
MAX_TEXT_CHARS = 2400
CACHE_TTL_SECONDS = 300.0
CACHE_MAX_ENTRIES = 512


@dataclass
class ToolResult:
    tool: str
    ok: bool
    data: dict[str, Any]
    text: str
    ms: int = 0
    cached: bool = False
    code: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def slim_schema(node: Any) -> Any:
    if isinstance(node, list):
        return [slim_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    if "anyOf" in node:
        options = [o for o in node["anyOf"] if o.get("type") != "null"]
        if len(options) == 1:
            merged = {k: v for k, v in node.items() if k != "anyOf"}
            merged.update(options[0])
            return slim_schema(merged)
    drop = {"title", "default", "additionalProperties", "maxLength", "minLength", "maxItems"}
    return {k: slim_schema(v) for k, v in node.items() if k not in drop}


KEEP_PARAMETER_NOTES = frozenset(
    {
        "max_price",
        "min_spice",
        "max_spice",
        "max_eta_minutes",
        "replace_cart",
        "cuisine",
        "quantity",
    }
)


def _trim_parameter_notes(parameters: dict) -> dict:
    for name, spec in parameters.get("properties", {}).items():
        if name not in KEEP_PARAMETER_NOTES:
            spec.pop("description", None)
    return parameters


def model_tool_defs(mcp_tools: list[Any]) -> list[dict]:
    by_name = {t.name: t for t in mcp_tools}
    defs = []
    for name in MODEL_TOOLS:
        tool = by_name.get(name)
        if tool is None:
            continue
        defs.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": AGENT_DESCRIPTIONS.get(name, tool.description),
                    "parameters": _trim_parameter_notes(slim_schema(tool.input_schema)),
                },
            }
        )
    return defs


def _dish_line(d: dict) -> str:
    extras = [d["veg_type"], f"sp{d['spice_level']}", f"{d['eta_minutes']}m"]
    if d.get("allergens"):
        extras.append("has:" + ",".join(d["allergens"]))
    return f"  {d['id']} {d['name']} ₹{d['price']} " + " ".join(extras)


def _restaurant_line(r: dict) -> str:
    state = "open" if r["is_open"] else "CLOSED"
    return (
        f"{r['id']} {r['name']} | {r['cuisine']} | {r['rating']}★ | {state} | {r['eta_minutes']}m"
    )


def _cart_lines(items: list[dict]) -> str:
    return "; ".join(
        f"{i['quantity']}×{i['dish_id']} {i['name']} ₹{i['unit_price']}=₹{i['line_total']}"
        for i in items
    )


def _notices(label: str, notices: list[dict]) -> list[str]:
    return [f"{label} {n['code']}: {n['message']}" for n in notices]


def render_search(data: dict) -> str:
    if not data["restaurants"]:
        return "No restaurants match. Try fewer or looser filters."
    lines = [f"{data['shown']} of {data['total']} restaurants:"]
    for hit in data["restaurants"]:
        lines.append(_restaurant_line(hit) + f" | from ₹{hit['from_price']}")
        lines.extend(_dish_line(d) for d in hit["dishes"])
    return "\n".join(lines)


def render_menu(data: dict) -> str:
    restaurant = data["restaurant"]
    lines = [_restaurant_line(restaurant)]
    if not data["orderable"]:
        lines.append(f"CANNOT ORDER: {data.get('orderable_note') or 'restaurant is closed'}")
    dishes = data["dishes"]
    lines.extend(_dish_line(d) for d in dishes[:MAX_MENU_LINES])
    if len(dishes) > MAX_MENU_LINES:
        lines.append(
            f"+{len(dishes) - MAX_MENU_LINES} more dishes: narrow with query or max_price."
        )
    if data["hidden_count"]:
        hidden = ", ".join(f"{h['id']} {h['name']}" for h in data["hidden_for_profile"][:4])
        lines.append(
            f"{data['hidden_count']} dishes hidden for this user's diet/allergens (e.g. {hidden})."
        )
    return "\n".join(lines)


def render_cart(data: dict) -> str:
    if not data["items"]:
        return "Cart is empty."
    restaurant = data["restaurant"]["name"] if data["restaurant"] else "?"
    head = (
        f"Cart from {data['restaurant']['id']} {restaurant}: {_cart_lines(data['items'])}. "
        f"Total ₹{data['total']}, budget ₹{data['budget']}, ETA {data['eta_minutes']}m, "
        f"{'ready to preview' if data['can_checkout'] else 'BLOCKED'}."
    )
    return "\n".join(
        [head, *_notices("ISSUE", data["issues"]), *_notices("WARNING", data["warnings"])]
    )


def render_preview(data: dict) -> str:
    return (
        f"Preview created for ₹{data['total']}. It has been shown to the user. Wait for their yes."
    )


def render_order(data: dict) -> str:
    cancel = "can cancel" if data["can_cancel"] else "cannot cancel"
    return (
        f"Order {data['order_id']} {data['status']} from {data['restaurant']['name']}: "
        f"{_cart_lines(data['items'])}. Total ₹{data['total']}. "
        f"{data['eta_minutes_remaining']}m remaining, {cancel}."
    )


def render_error(data: dict) -> str:
    error = data["error"]
    details = error.get("details")
    tail = f" details={json.dumps(details, ensure_ascii=False)[:300]}" if details else ""
    return f"ERROR {error['code']}: {error['message']}{tail}"


RENDERERS = {
    "search_restaurants": render_search,
    "get_menu": render_menu,
    "add_to_cart": render_cart,
    "update_cart_item": render_cart,
    "clear_cart": render_cart,
    "view_cart": render_cart,
    "preview_order": render_preview,
    "place_order": render_order,
    "track_order": render_order,
    "cancel_order": render_order,
}


def render(tool: str, data: dict) -> str:
    if "error" in data:
        return render_error(data)
    renderer = RENDERERS.get(tool)
    text = renderer(data) if renderer else json.dumps(data, ensure_ascii=False)
    return text if len(text) <= MAX_TEXT_CHARS else text[:MAX_TEXT_CHARS] + "\n…(shortened)"


class ToolCache:
    def __init__(self, clock=time.monotonic) -> None:
        self.clock = clock
        self.entries: OrderedDict[tuple, tuple[float, ToolResult]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: tuple) -> ToolResult | None:
        entry = self.entries.get(key)
        if entry is None or entry[0] < self.clock():
            self.entries.pop(key, None)
            self.misses += 1
            return None
        self.entries.move_to_end(key)
        self.hits += 1
        return entry[1]

    def put(self, key: tuple, result: ToolResult) -> None:
        self.entries[key] = (self.clock() + CACHE_TTL_SECONDS, result)
        self.entries.move_to_end(key)
        while len(self.entries) > CACHE_MAX_ENTRIES:
            self.entries.popitem(last=False)


_cache = ToolCache()


def get_tool_cache() -> ToolCache:
    return _cache


class McpToolbox:
    def __init__(
        self,
        client: Client,
        mcp_tools: list[Any],
        cache_scope: tuple,
        cache: ToolCache | None = None,
    ) -> None:
        self.client = client
        self.defs = model_tool_defs(mcp_tools)
        self.names = {d["function"]["name"] for d in self.defs}
        self.cache_scope = cache_scope
        self.cache = cache if cache is not None else get_tool_cache()

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        key = (*self.cache_scope, name, json.dumps(arguments, sort_keys=True, default=str))
        if name in CACHEABLE:
            hit = self.cache.get(key)
            if hit is not None:
                return ToolResult(
                    tool=hit.tool,
                    ok=hit.ok,
                    data=hit.data,
                    text=hit.text,
                    cached=True,
                    code=hit.code,
                )
        started = time.perf_counter()
        data: dict[str, Any]
        try:
            result = await self.client.call_tool(name, arguments)
            if result.structured_content and not result.is_error:
                data = result.structured_content
            else:
                data = _parse_text(result.content[0].text if result.content else "")
        except Exception as exc:
            data = {"error": {"code": "TOOL_CALL_FAILED", "message": str(exc)[:300]}}
        ms = round((time.perf_counter() - started) * 1000)
        code = data["error"]["code"] if "error" in data else None
        outcome = ToolResult(
            tool=name, ok=code is None, data=data, text=render(name, data), ms=ms, code=code
        )
        if name in CACHEABLE and outcome.ok:
            self.cache.put(key, outcome)
        return outcome


def _parse_text(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and "error" in parsed:
            return parsed
    except ValueError:
        pass
    return {"error": {"code": "TOOL_ERROR", "message": text[:300] or "The tool failed."}}


_tool_defs_cache: list[Any] | None = None


@asynccontextmanager
async def connect_toolbox(app: Any, token: str, cache_scope: tuple) -> AsyncIterator[McpToolbox]:
    global _tool_defs_cache
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app),
        base_url="http://twiggy.internal",
        headers={"Authorization": f"Bearer {token}"},
        timeout=CALL_TIMEOUT_SECONDS,
    )
    async with http, Client(streamable_http_client(MCP_URL, http_client=http)) as client:
        if _tool_defs_cache is None:
            _tool_defs_cache = (await client.list_tools()).tools
        yield McpToolbox(client, _tool_defs_cache, cache_scope)
