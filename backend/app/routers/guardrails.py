from typing import Annotated

from fastapi import APIRouter, Query

from app.commerce_schemas import GuardrailEventsOut
from app.deps import AuthDep, SessionDep
from app.services import guardrail_log

router = APIRouter(prefix="/api/guardrails", tags=["guardrails"])


@router.get("/events", response_model=GuardrailEventsOut)
def events(
    auth: AuthDep, session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> GuardrailEventsOut:
    return guardrail_log.list_events(session, auth.user.id, limit)
