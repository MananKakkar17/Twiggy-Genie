import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.agent.llm import LLMResult
from app.agent.pricing import estimate_cost
from app.agent.toolbox import ToolResult

MAX_ARG_CHARS = 300


@dataclass
class RunRecorder:
    user_id: Any
    conversation_id: Any
    user_text: str
    started_at: datetime
    steps: list[dict] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    llm_calls: int = 0
    tool_calls: int = 0
    blocked: int = 0
    failovers: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0.0
    status: str = "ok"
    error: str | None = None
    _t0: float = field(default_factory=time.perf_counter)
    _latency_ms: int | None = None

    def _add(self, kind: str, name: str, ok: bool, ms: int, data: dict) -> None:
        self.steps.append(
            {"seq": len(self.steps), "kind": kind, "name": name, "ok": ok, "ms": ms, "data": data}
        )

    def llm(self, result: LLMResult, tier: str) -> float:
        cost = estimate_cost(
            result.model, result.prompt_tokens, result.cached_tokens, result.completion_tokens
        )
        self.llm_calls += 1
        self.failovers += len(result.failovers)
        self.prompt_tokens += result.prompt_tokens
        self.completion_tokens += result.completion_tokens
        self.cached_tokens += result.cached_tokens
        self.cost_usd += cost
        if result.model not in self.models:
            self.models.append(result.model)
        self._add(
            "llm",
            result.model,
            True,
            result.latency_ms,
            {
                "tier": tier,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "cached_tokens": result.cached_tokens,
                "cost_usd": round(cost, 6),
                "failovers": result.failovers,
                "replayed": result.replayed,
                "tool_calls": [c["name"] for c in result.tool_calls],
            },
        )
        return cost

    def tool(self, name: str, arguments: str, result: ToolResult) -> None:
        self.tool_calls += 1
        self._add(
            "tool",
            name,
            result.ok,
            result.ms,
            {
                "args": arguments[:MAX_ARG_CHARS],
                "code": result.code,
                "cached": result.cached,
                "chars": len(result.text),
            },
        )

    def gate(self, name: str, detail: str, blocked: bool = True) -> None:
        if blocked:
            self.blocked += 1
        self._add("gate", name, not blocked, 0, {"detail": detail[:MAX_ARG_CHARS]})

    def finish(self, status: str, error: str | None = None) -> None:
        self.status = status
        self.error = error[:300] if error else None
        self._latency_ms = round((time.perf_counter() - self._t0) * 1000)

    @property
    def latency_ms(self) -> int:
        if self._latency_ms is not None:
            return self._latency_ms
        return round((time.perf_counter() - self._t0) * 1000)

    def usage(self) -> dict:
        return {
            "llm_calls": self.llm_calls,
            "tool_calls": self.tool_calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cached_tokens": self.cached_tokens,
            "cost_usd": round(self.cost_usd, 6),
            "latency_ms": self.latency_ms,
            "models": self.models,
            "blocked": self.blocked,
        }
