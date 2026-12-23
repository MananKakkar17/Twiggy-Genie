import asyncio
import hashlib
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

import groq

from app.agent.router import MODELS, ModelRouter, get_router, parse_duration

MAX_WAIT_SECONDS = 45.0
MAX_COMPLETION_TOKENS = 1200
TEMPERATURE = 0.3
REQUEST_TIMEOUT_SECONDS = 45.0
CACHE_VERSION = 1

TextSink = Callable[[str], Awaitable[None]]
ResetSink = Callable[[], Awaitable[None]]
WaitSink = Callable[[float], Awaitable[None]]


@dataclass
class LLMResult:
    content: str
    tool_calls: list[dict]
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    latency_ms: int = 0
    failovers: list[dict] = field(default_factory=list)
    replayed: bool = False

    def assistant_message(self) -> dict:
        message: dict = {"role": "assistant", "content": self.content or None}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c["id"],
                    "type": "function",
                    "function": {"name": c["name"], "arguments": c["arguments"]},
                }
                for c in self.tool_calls
            ]
        return message


class LLMUnavailable(Exception):
    def __init__(self, retry_after: float, failovers: list[dict] | None = None) -> None:
        super().__init__(f"No model is available right now. Retry in about {retry_after:.0f}s.")
        self.retry_after = retry_after
        self.failovers = failovers or []


class LLMConfigError(Exception):
    pass


class LLM(Protocol):
    async def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tier: str,
        on_text: TextSink | None = None,
        on_reset: ResetSink | None = None,
        on_wait: WaitSink | None = None,
    ) -> LLMResult: ...


def estimate_tokens(messages: list[dict], tools: list[dict]) -> int:
    text = json.dumps(messages, ensure_ascii=False) + json.dumps(tools, ensure_ascii=False)
    return len(text) // 3


class ReplayCache:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def key(self, tier: str, messages: list[dict], tools: list[dict]) -> str:
        payload = json.dumps(
            {"v": CACHE_VERSION, "tier": tier, "messages": messages, "tools": tools},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def get(self, key: str) -> LLMResult | None:
        path = self.directory / f"{key}.json"
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data["replayed"] = True
            return LLMResult(**data)
        except (OSError, ValueError, TypeError):
            return None

    def put(self, key: str, result: LLMResult) -> None:
        data = asdict(result)
        data["replayed"] = False
        (self.directory / f"{key}.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )


class _Retryable(Exception):
    def __init__(self, label: str, cooldown: float = 1.0) -> None:
        super().__init__(label)
        self.label = label
        self.cooldown = cooldown


def classify_error(exc: Exception) -> tuple[bool, float, str]:
    if isinstance(exc, groq.RateLimitError):
        retry = parse_duration(exc.response.headers.get("retry-after")) or 30.0
        return True, retry, "rate_limited"
    if isinstance(exc, groq.APITimeoutError):
        return True, 15.0, "timeout"
    if isinstance(exc, groq.APIConnectionError):
        return True, 15.0, "connection"
    if isinstance(exc, groq.NotFoundError):
        return True, 3600.0, "model_unavailable"
    if isinstance(exc, groq.InternalServerError):
        return True, 20.0, "server_error"
    if isinstance(exc, groq.BadRequestError):
        text = f"{exc} {getattr(exc, 'body', '')}"
        if "tool_use_failed" in text or "failed_generation" in text:
            return True, 1.0, "bad_tool_call"
        return False, 0.0, "bad_request"
    if isinstance(exc, (groq.AuthenticationError, groq.PermissionDeniedError)):
        return False, 0.0, "auth"
    if isinstance(exc, _Retryable):
        return True, exc.cooldown, exc.label
    if isinstance(exc, groq.APIError):
        text = f"{exc} {getattr(exc, 'body', '')}".lower()
        label = "bad_tool_call" if "tool call" in text or "tool_use" in text else "stream_error"
        return True, 2.0, label
    return False, 0.0, type(exc).__name__


class GroqLLM:
    def __init__(
        self,
        api_key: str | None,
        router: ModelRouter | None = None,
        cache: ReplayCache | None = None,
        client: groq.AsyncGroq | None = None,
    ) -> None:
        if client is None:
            if not api_key:
                raise LLMConfigError("GROQ_API_KEY is not set.")
            client = groq.AsyncGroq(api_key=api_key, max_retries=0, timeout=REQUEST_TIMEOUT_SECONDS)
        self.client = client
        self.router = router or get_router()
        self.cache = cache

    async def complete(
        self,
        messages: list[dict],
        tools: list[dict],
        tier: str,
        on_text: TextSink | None = None,
        on_reset: ResetSink | None = None,
        on_wait: WaitSink | None = None,
    ) -> LLMResult:
        key = self.cache.key(tier, messages, tools) if self.cache else None
        if self.cache and key:
            hit = self.cache.get(key)
            if hit is not None:
                if on_text and hit.content:
                    await on_text(hit.content)
                return hit

        estimate = estimate_tokens(messages, tools)
        failovers: list[dict] = []
        for attempt in range(2):
            for model in self.router.order(tier, estimate):
                emitted = False

                async def forward(piece: str) -> None:
                    nonlocal emitted
                    emitted = True
                    if on_text:
                        await on_text(piece)

                started = time.perf_counter()
                try:
                    result, headers = await self._call(model, messages, tools, forward)
                except Exception as exc:
                    retryable, cooldown, label = classify_error(exc)
                    if not retryable:
                        if label == "auth":
                            raise LLMConfigError("The Groq API key was rejected.") from exc
                        raise
                    self.router.penalize(model, cooldown, label)
                    failovers.append({"model": model, "reason": label})
                    if emitted and on_reset:
                        await on_reset()
                    continue
                result.latency_ms = round((time.perf_counter() - started) * 1000)
                result.failovers = failovers
                self.router.observe(model, headers)
                if self.cache and key:
                    self.cache.put(key, result)
                return result
            wait = self.router.seconds_until_any(tier, estimate)
            if attempt == 1 or wait > MAX_WAIT_SECONDS:
                raise LLMUnavailable(wait, failovers)
            if on_wait:
                await on_wait(wait)
            await asyncio.sleep(wait + 0.05)
        raise LLMUnavailable(self.router.seconds_until_any(tier, estimate), failovers)

    async def _call(
        self, model: str, messages: list[dict], tools: list[dict], forward: TextSink
    ) -> tuple[LLMResult, dict[str, str]]:
        spec = MODELS[model]
        kwargs: dict = {
            "model": model,
            "messages": messages,
            "temperature": TEMPERATURE,
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
            "stream": True,
        }
        if tools:
            kwargs.update(tools=tools, tool_choice="auto", parallel_tool_calls=True)
        if spec.reasoning_effort:
            kwargs.update(reasoning_effort=spec.reasoning_effort, include_reasoning=False)
        raw = await self.client.chat.completions.with_raw_response.create(**kwargs)
        headers = {k: v for k, v in raw.headers.items()}
        stream = await raw.parse()
        parts: list[str] = []
        calls: dict[int, dict] = {}
        usage = None
        async for chunk in stream:
            chunk_usage = getattr(chunk, "usage", None)
            if chunk_usage is None and getattr(chunk, "x_groq", None) is not None:
                chunk_usage = getattr(chunk.x_groq, "usage", None)
            if chunk_usage is not None:
                usage = chunk_usage
            for choice in chunk.choices or []:
                delta = choice.delta
                if delta.content:
                    parts.append(delta.content)
                    await forward(delta.content)
                for piece in delta.tool_calls or []:
                    slot = calls.setdefault(piece.index, {"id": "", "name": "", "arguments": ""})
                    if piece.id:
                        slot["id"] = piece.id
                    if piece.function is not None:
                        if piece.function.name:
                            slot["name"] += piece.function.name
                        if piece.function.arguments:
                            slot["arguments"] += piece.function.arguments
        tool_calls = []
        for index in sorted(calls):
            call = calls[index]
            if not call["name"]:
                raise _Retryable("bad_tool_call")
            tool_calls.append(
                {
                    "id": call["id"] or f"call_{index}",
                    "name": call["name"],
                    "arguments": call["arguments"] or "{}",
                }
            )
        content = "".join(parts)
        if not content.strip() and not tool_calls:
            raise _Retryable("empty_response", 2.0)
        details = getattr(usage, "prompt_tokens_details", None) if usage else None
        return (
            LLMResult(
                content=content,
                tool_calls=tool_calls,
                model=model,
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
                cached_tokens=getattr(details, "cached_tokens", 0) or 0,
            ),
            headers,
        )
