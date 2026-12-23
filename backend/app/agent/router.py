import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_COOLDOWN_SECONDS = 24 * 3600


@dataclass(frozen=True)
class ModelSpec:
    name: str
    reasoning_effort: str | None


MODELS: dict[str, ModelSpec] = {
    "openai/gpt-oss-120b": ModelSpec("openai/gpt-oss-120b", "low"),
    "openai/gpt-oss-20b": ModelSpec("openai/gpt-oss-20b", "low"),
    "qwen/qwen3.8-27b": ModelSpec("qwen/qwen3.8-27b", None),
}

PREFERENCE: dict[str, tuple[str, ...]] = {
    "main": ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
    "fast": ("openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"),
}

FAST_INTENT = re.compile(
    r"\b(track|tracking|status|where(?:'s| is)?\s+(?:my|the)\s+(?:order|food)|eta|how long|"
    r"cancel|view (?:my )?cart|show (?:my )?cart|what(?:'s| is) in my cart|my orders?|"
    r"kitna time|kab aayega|kahan hai)\b",
    re.IGNORECASE,
)
ORDERING_INTENT = re.compile(
    r"\b(order|add|get me|i want|i need|find|suggest|recommend|hungry|under|below|spicy|veg|"
    r"biryani|pizza|burger|dosa|paneer|chicken|dinner|lunch|breakfast|snack|dessert|khana|"
    r"chahiye|mangao)\b",
    re.IGNORECASE,
)

_DURATION = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s|d)")
_UNITS = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0}


def parse_duration(value: str | None) -> float | None:
    if not value:
        return None
    parts = _DURATION.findall(value.strip().lower())
    if not parts:
        try:
            return float(value)
        except ValueError:
            return None
    return sum(float(number) * _UNITS[unit] for number, unit in parts)


def choose_tier(text: str) -> str:
    if FAST_INTENT.search(text) and not ORDERING_INTENT.search(FAST_INTENT.sub("", text)):
        return "fast"
    return "main"


@dataclass
class Health:
    cooldown_until: float = 0.0
    remaining_requests: int | None = None
    remaining_tokens: int | None = None
    tokens_back_at: float = 0.0
    requests_back_at: float = 0.0
    calls: int = 0
    failures: int = 0
    last_error: str | None = None


@dataclass
class ModelRouter:
    clock: Callable[[], float] = time.monotonic
    health: dict[str, Health] = field(default_factory=dict)

    def _health(self, model: str) -> Health:
        return self.health.setdefault(model, Health())

    def available(self, model: str, estimated_tokens: int = 0) -> bool:
        now = self.clock()
        state = self._health(model)
        if now < state.cooldown_until:
            return False
        if state.remaining_requests is not None and state.remaining_requests <= 0:
            if now < state.requests_back_at:
                return False
        if state.remaining_tokens is not None and now < state.tokens_back_at:
            if state.remaining_tokens < estimated_tokens:
                return False
        return True

    def order(self, tier: str, estimated_tokens: int = 0) -> list[str]:
        preference = PREFERENCE.get(tier, PREFERENCE["main"])
        return [m for m in preference if self.available(m, estimated_tokens)]

    def seconds_until_any(self, tier: str, estimated_tokens: int = 0) -> float:
        now = self.clock()
        waits = []
        for model in PREFERENCE.get(tier, PREFERENCE["main"]):
            state = self._health(model)
            wait = max(state.cooldown_until - now, 0.0)
            if state.remaining_requests is not None and state.remaining_requests <= 0:
                wait = max(wait, state.requests_back_at - now)
            if state.remaining_tokens is not None and state.remaining_tokens < estimated_tokens:
                wait = max(wait, state.tokens_back_at - now)
            waits.append(max(wait, 0.0))
        return min(waits) if waits else 0.0

    def observe(self, model: str, headers: dict[str, str] | None) -> None:
        state = self._health(model)
        state.calls += 1
        state.failures = 0
        state.last_error = None
        if not headers:
            return
        lowered = {k.lower(): v for k, v in headers.items()}
        now = self.clock()
        remaining_requests = lowered.get("x-ratelimit-remaining-requests")
        remaining_tokens = lowered.get("x-ratelimit-remaining-tokens")
        if remaining_requests is not None and remaining_requests.isdigit():
            state.remaining_requests = int(remaining_requests)
            wait = parse_duration(lowered.get("x-ratelimit-reset-requests")) or 0.0
            state.requests_back_at = now + wait
        if remaining_tokens is not None and remaining_tokens.isdigit():
            state.remaining_tokens = int(remaining_tokens)
            wait = parse_duration(lowered.get("x-ratelimit-reset-tokens")) or 0.0
            state.tokens_back_at = now + wait

    def penalize(self, model: str, seconds: float, reason: str) -> None:
        state = self._health(model)
        state.failures += 1
        state.last_error = reason
        seconds = min(max(seconds, 1.0), MAX_COOLDOWN_SECONDS)
        state.cooldown_until = max(state.cooldown_until, self.clock() + seconds)

    def snapshot(self) -> list[dict]:
        now = self.clock()
        rows = []
        for model in MODELS:
            state = self._health(model)
            rows.append(
                {
                    "model": model,
                    "available": self.available(model),
                    "cooldown_seconds": round(max(state.cooldown_until - now, 0.0), 1),
                    "remaining_requests_today": state.remaining_requests,
                    "remaining_tokens_this_minute": state.remaining_tokens,
                    "calls": state.calls,
                    "last_error": state.last_error,
                }
            )
        return rows


_router = ModelRouter()


def get_router() -> ModelRouter:
    return _router
