import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import clock
from app.errors import DomainError
from app.models import AgentRun, AgentStep, Conversation


def create_conversation(session: Session, user_id: uuid.UUID) -> Conversation:
    conversation = Conversation(id=uuid.uuid4(), user_id=user_id, state={})
    session.add(conversation)
    session.commit()
    return conversation


def get_conversation(
    session: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    conversation = session.scalars(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
    ).first()
    if conversation is None:
        raise DomainError("CONVERSATION_NOT_FOUND", "No such conversation.", 404)
    return conversation


def save_state(session: Session, conversation_id: uuid.UUID, state: dict) -> None:
    conversation = session.get(Conversation, conversation_id)
    if conversation is not None:
        conversation.state = state
        conversation.updated_at = clock.now()
        session.commit()


def visible_messages(state: dict) -> list[dict]:
    return [
        {"role": m["role"], "content": m["content"]}
        for m in state.get("messages", [])
        if m["role"] in {"user", "assistant"} and m.get("content")
    ]


def save_run(session: Session, recorder) -> uuid.UUID:
    run = AgentRun(
        id=uuid.uuid4(),
        user_id=recorder.user_id,
        conversation_id=recorder.conversation_id,
        started_at=recorder.started_at,
        status=recorder.status,
        user_text=recorder.user_text[:500],
        models=recorder.models,
        llm_calls=recorder.llm_calls,
        tool_calls=recorder.tool_calls,
        blocked=recorder.blocked,
        failovers=recorder.failovers,
        prompt_tokens=recorder.prompt_tokens,
        completion_tokens=recorder.completion_tokens,
        cached_tokens=recorder.cached_tokens,
        cost_usd=recorder.cost_usd,
        latency_ms=recorder.latency_ms,
        error=recorder.error,
    )
    run.steps = [
        AgentStep(
            seq=s["seq"], kind=s["kind"], name=s["name"], ok=s["ok"], ms=s["ms"], data=s["data"]
        )
        for s in recorder.steps
    ]
    session.add(run)
    session.commit()
    return run.id


def run_out(run: AgentRun, with_steps: bool) -> dict:
    out = {
        "id": str(run.id),
        "conversation_id": str(run.conversation_id) if run.conversation_id else None,
        "started_at": run.started_at,
        "status": run.status,
        "user_text": run.user_text,
        "models": list(run.models),
        "llm_calls": run.llm_calls,
        "tool_calls": run.tool_calls,
        "blocked": run.blocked,
        "failovers": run.failovers,
        "prompt_tokens": run.prompt_tokens,
        "completion_tokens": run.completion_tokens,
        "cached_tokens": run.cached_tokens,
        "cost_usd": round(run.cost_usd, 6),
        "latency_ms": run.latency_ms,
        "error": run.error,
    }
    if with_steps:
        out["steps"] = [
            {"seq": s.seq, "kind": s.kind, "name": s.name, "ok": s.ok, "ms": s.ms, "data": s.data}
            for s in run.steps
        ]
    return out


def list_runs(session: Session, user_id: uuid.UUID, limit: int, with_steps: bool) -> list[dict]:
    query = select(AgentRun).where(AgentRun.user_id == user_id)
    query = query.order_by(AgentRun.started_at.desc()).limit(limit)
    if with_steps:
        query = query.options(selectinload(AgentRun.steps))
    return [run_out(r, with_steps) for r in session.scalars(query).all()]


def get_run(session: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> dict:
    run = session.scalars(
        select(AgentRun)
        .where(AgentRun.id == run_id, AgentRun.user_id == user_id)
        .options(selectinload(AgentRun.steps))
    ).first()
    if run is None:
        raise DomainError("RUN_NOT_FOUND", "No such run.", 404)
    return run_out(run, True)


def metrics(session: Session, user_id: uuid.UUID, since: datetime | None = None) -> dict:
    query = select(
        func.count(AgentRun.id),
        func.coalesce(func.sum(AgentRun.llm_calls), 0),
        func.coalesce(func.sum(AgentRun.tool_calls), 0),
        func.coalesce(func.sum(AgentRun.prompt_tokens), 0),
        func.coalesce(func.sum(AgentRun.completion_tokens), 0),
        func.coalesce(func.sum(AgentRun.cached_tokens), 0),
        func.coalesce(func.sum(AgentRun.cost_usd), 0.0),
        func.coalesce(func.sum(AgentRun.blocked), 0),
        func.coalesce(func.sum(AgentRun.failovers), 0),
        func.percentile_cont(0.5).within_group(AgentRun.latency_ms),
        func.percentile_cont(0.95).within_group(AgentRun.latency_ms),
    ).where(AgentRun.user_id == user_id)
    if since is not None:
        query = query.where(AgentRun.started_at >= since)
    (runs, llm, tools, prompt, completion, cached, cost, blocked, failovers, p50, p95) = (
        session.execute(query).one()
    )
    statuses = session.execute(
        select(AgentRun.status, func.count())
        .where(AgentRun.user_id == user_id)
        .group_by(AgentRun.status)
    ).all()
    return {
        "runs": runs,
        "by_status": {status: count for status, count in statuses},
        "avg_llm_calls": round(llm / runs, 2) if runs else 0,
        "avg_tool_calls": round(tools / runs, 2) if runs else 0,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cached_tokens": cached,
        "cache_hit_ratio": round(cached / prompt, 3) if prompt else 0,
        "cost_usd": round(cost, 6),
        "blocked_actions": blocked,
        "model_failovers": failovers,
        "latency_ms_p50": round(p50) if p50 is not None else None,
        "latency_ms_p95": round(p95) if p95 is not None else None,
    }
