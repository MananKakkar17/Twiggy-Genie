import asyncio
import inspect
import json
from dataclasses import dataclass, field
from types import SimpleNamespace

import httpx
import httpx2
from groq import RateLimitError
from groq.resources.chat.completions import AsyncCompletions

from app.agent.llm import LLMResult, LLMUnavailable


@dataclass
class Step:
    content: str = ""
    calls: list[tuple[str, dict | str]] = field(default_factory=list)
    delay: float = 0.0
    unavailable: float | None = None
    wait: float | None = None
    tokens: tuple[int, int, int] = (400, 40, 0)


def say(text: str, **kw) -> Step:
    return Step(content=text, **kw)


def use(name: str, arguments: dict | str | None = None, **kw) -> Step:
    return Step(calls=[(name, arguments if arguments is not None else {})], **kw)


def use_many(*calls: tuple[str, dict], **kw) -> Step:
    return Step(calls=list(calls), **kw)


def busy(seconds: float = 30.0) -> Step:
    return Step(unavailable=seconds)


class ScriptedLLM:
    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.requests: list[dict] = []

    async def complete(
        self, messages, tools, tier, on_text=None, on_reset=None, on_wait=None
    ) -> LLMResult:
        self.requests.append(
            {"messages": json.loads(json.dumps(messages)), "tools": tools, "tier": tier}
        )
        if not self.steps:
            raise AssertionError("the agent made an LLM call the test did not expect")
        step = self.steps.pop(0)
        if step.delay:
            await asyncio.sleep(step.delay)
        if step.wait is not None and on_wait:
            await on_wait(step.wait)
        if step.unavailable is not None:
            raise LLMUnavailable(step.unavailable)
        if on_text and step.content:
            await on_text(step.content)
        calls = [
            {
                "id": f"call_{len(self.requests)}_{i}",
                "name": name,
                "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments),
            }
            for i, (name, arguments) in enumerate(step.calls)
        ]
        prompt, completion, cached = step.tokens
        return LLMResult(
            content=step.content,
            tool_calls=calls,
            model="openai/gpt-oss-120b",
            prompt_tokens=prompt,
            completion_tokens=completion,
            cached_tokens=cached,
            latency_ms=5,
        )

    @property
    def calls_made(self) -> int:
        return len(self.requests)


def parse_events(body: str) -> list[dict]:
    events = []
    for block in body.split("\n\n"):
        for line in block.splitlines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


def post_chat(base: str, token: str, message: str, conversation_id: str | None = None):
    payload: dict = {"message": message}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    response = httpx2.post(
        base + "/api/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    )
    events = parse_events(response.text) if response.status_code == 200 else []
    return response, events


def text_of(events: list[dict]) -> str:
    return "".join(e["delta"] for e in events if e["type"] == "text")


def kinds(events: list[dict]) -> list[str]:
    return [e["type"] for e in events]


def conversation_id_of(events: list[dict]) -> str:
    return next(e["conversation_id"] for e in events if e["type"] == "run_started")


class FakeStream:
    def __init__(self, chunks: list, error: Exception | None = None) -> None:
        self.chunks = chunks
        self.error = error

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for chunk in self.chunks:
            yield chunk
        if self.error:
            raise self.error


class FakeRaw:
    def __init__(self, stream: FakeStream, headers: dict) -> None:
        self.stream = stream
        self.headers = headers

    async def parse(self) -> FakeStream:
        return self.stream


class FakeGroqClient:
    def __init__(self, *outcomes) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(with_raw_response=SimpleNamespace(create=self._create))
        )

    async def _create(self, **kwargs):
        inspect.signature(AsyncCompletions.create).bind(None, **kwargs)
        self.requests.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def chunk(content=None, calls=None, usage=None):
    delta = SimpleNamespace(content=content, tool_calls=calls)
    return SimpleNamespace(choices=[SimpleNamespace(delta=delta)], usage=usage, x_groq=None)


def piece(index, call_id=None, name=None, arguments=None):
    return SimpleNamespace(
        index=index, id=call_id, function=SimpleNamespace(name=name, arguments=arguments)
    )


def usage(prompt=100, completion=20, cached=0):
    return SimpleNamespace(
        prompt_tokens=prompt,
        completion_tokens=completion,
        prompt_tokens_details=SimpleNamespace(cached_tokens=cached),
    )


def ok_stream(text="hello", headers=None, **kw) -> FakeRaw:
    return FakeRaw(
        FakeStream([chunk(content=text), chunk(usage=usage(**kw))]), headers or {}
    )


def rate_limited(retry_after="12") -> RateLimitError:
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(429, request=request, headers={"retry-after": retry_after})
    return RateLimitError("rate limited", response=response, body=None)
