import asyncio
import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import anyio
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import clock
from app.agent.graph import Deps, initial_state, run_turn, storable
from app.agent.llm import LLM, GroqLLM, LLMConfigError, ReplayCache
from app.agent.present import busy_text
from app.agent.router import get_router
from app.agent.toolbox import connect_toolbox, get_tool_cache
from app.agent.trace import RunRecorder
from app.config import get_settings
from app.db import get_engine
from app.deps import AuthContext, get_auth, parse_bearer
from app.errors import DomainError
from app.ratelimit import client_ip, too_many
from app.services import agent_store, preferences
from app.services.guardrail_log import record_event

router = APIRouter(prefix="/api", tags=["agent"])
log = logging.getLogger("twiggy.agent")

_llm: LLM | None = None
_locks: dict[uuid.UUID, asyncio.Lock] = {}
_background: set[asyncio.Task] = set()


def get_llm() -> LLM:
    global _llm
    if _llm is None:
        settings = get_settings()
        cache = ReplayCache(settings.llm_cache_dir) if settings.llm_cache_dir else None
        try:
            _llm = GroqLLM(settings.groq_api_key, cache=cache)
        except LLMConfigError as exc:
            raise DomainError("AGENT_UNAVAILABLE", "The agent is not configured.", 503) from exc
    return _llm


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


def sse(event: dict) -> bytes:
    body = json.dumps(event, ensure_ascii=False, default=str)
    return f"event: {event['type']}\ndata: {body}\n\n".encode()


async def _db(work, *args):
    def job():
        engine = get_engine()
        if engine is None:
            raise DomainError("SERVICE_UNAVAILABLE", "The database is not available.", 503)
        with Session(engine, expire_on_commit=False) as session:
            return work(session, *args)

    return await anyio.to_thread.run_sync(job)


def _address(profile) -> str:
    return ", ".join(p for p in (profile.address_line, profile.locality, profile.city) if p)


@router.post("/chat")
async def chat(
    body: ChatIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(get_auth)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> StreamingResponse:
    user_id = auth.user.id
    limit = get_settings().chat_rate_limit_per_minute
    if too_many("chat", str(user_id), limit, 60):
        raise DomainError("RATE_LIMITED", "Too many messages. Wait a moment.", 429)
    if too_many("chat_ip_hour", client_ip(request), get_settings().chat_ip_limit_per_hour, 3600):
        raise DomainError("RATE_LIMITED", "Too many messages from this network. Try later.", 429)
    text = body.message.strip()
    if not text:
        raise DomainError("INVALID_INPUT", "Say something first.", 422)

    if body.conversation_id is None:
        conversation = await _db(agent_store.create_conversation, user_id)
    else:
        conversation = await _db(agent_store.get_conversation, user_id, body.conversation_id)
    lock = _locks.setdefault(conversation.id, asyncio.Lock())
    if lock.locked():
        raise DomainError("CONVERSATION_BUSY", "Genie is still answering your last message.", 409)
    await lock.acquire()

    profile = auth.profile
    profile_view = {
        "diet": profile.diet,
        "allergens": list(profile.allergens),
        "budget": profile.default_budget,
        "address": _address(profile),
    }
    try:
        memory = preferences.memory_line(await _db(preferences.view, user_id))
    except Exception:
        log.exception("could not load preferences")
        memory = None
    profile_view["memory"] = memory
    token = parse_bearer(request.headers.get("authorization")) or ""
    scope = (str(user_id), profile.updated_at.isoformat() if profile.updated_at else "")
    app = request.app
    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def emit(event: dict) -> None:
        await queue.put(event)

    async def log_block(code: str, message: str) -> None:
        await _db(record_event, user_id, code, message)

    async def work() -> None:
        recorder = RunRecorder(user_id, conversation.id, text, clock.now())
        run_id = None
        try:
            await emit({"type": "run_started", "conversation_id": str(conversation.id)})
            async with connect_toolbox(app, token, scope) as toolbox:
                deps = Deps(llm, toolbox, recorder, emit, log_block, profile_view)
                final = await run_turn(deps, initial_state(conversation.state, text))
            if final.get("busy") is not None:
                recorder.finish("busy")
                await emit(
                    {
                        "type": "error",
                        "code": "AI_BUSY",
                        "message": busy_text(final["busy"]),
                        "retry_after": max(round(final["busy"]), 5),
                    }
                )
            else:
                await _db(agent_store.save_state, conversation.id, storable(final))
                recorder.finish("ok")
        except Exception as exc:
            log.exception("agent turn failed")
            recorder.finish("error", f"{type(exc).__name__}: {exc}")
            await emit(
                {
                    "type": "error",
                    "code": "AGENT_ERROR",
                    "message": "Something went wrong on my side. Please try again.",
                }
            )
        finally:
            try:
                run_id = await _db(agent_store.save_run, recorder)
            except Exception:
                log.exception("could not save the run trace")
            await emit(
                {
                    "type": "done",
                    "run_id": str(run_id) if run_id else None,
                    "conversation_id": str(conversation.id),
                    "status": recorder.status,
                    "usage": recorder.usage(),
                }
            )
            await queue.put(None)
            lock.release()
            if not lock.locked():
                _locks.pop(conversation.id, None)

    task = asyncio.create_task(work())
    _background.add(task)
    task.add_done_callback(_background.discard)

    async def stream():
        while True:
            event = await queue.get()
            if event is None:
                break
            yield sse(event)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/chat/{conversation_id}")
async def conversation(
    conversation_id: uuid.UUID, auth: Annotated[AuthContext, Depends(get_auth)]
) -> dict:
    found = await _db(agent_store.get_conversation, auth.user.id, conversation_id)
    pending = found.state.get("pending")
    return {
        "conversation_id": str(found.id),
        "messages": agent_store.visible_messages(found.state),
        "pending_confirmation": (
            {"total": pending["total"], "stage": pending["stage"]} if pending else None
        ),
    }


@router.get("/agent/runs")
async def runs(
    auth: Annotated[AuthContext, Depends(get_auth)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    steps: bool = False,
) -> dict:
    items = await _db(agent_store.list_runs, auth.user.id, limit, steps)
    return {"count": len(items), "runs": items}


@router.get("/agent/runs/{run_id}")
async def run_detail(run_id: uuid.UUID, auth: Annotated[AuthContext, Depends(get_auth)]) -> dict:
    return await _db(agent_store.get_run, auth.user.id, run_id)


@router.get("/agent/metrics")
async def agent_metrics(
    auth: Annotated[AuthContext, Depends(get_auth)],
    hours: Annotated[int | None, Query(ge=1, le=24 * 30)] = None,
) -> dict:
    since = datetime.now(UTC) - timedelta(hours=hours) if hours else None
    summary = await _db(agent_store.metrics, auth.user.id, since)
    cache = get_tool_cache()
    return {
        **summary,
        "models": get_router().snapshot(),
        "tool_cache": {"hits": cache.hits, "misses": cache.misses, "entries": len(cache.entries)},
    }
