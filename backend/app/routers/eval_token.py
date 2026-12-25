from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.deps import SessionDep
from app.ratelimit import rate_limit
from app.schemas import EvalProfileIn, EvalTokenOut
from app.services.auth import create_user, issue_token, new_eval_identity

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post(
    "/token",
    response_model=EvalTokenOut,
    dependencies=[
        Depends(rate_limit("eval", 120, 60)),
        Depends(rate_limit("eval_hour", 1500, 3600)),
    ],
)
def create_eval_token(
    session: SessionDep, body: Annotated[EvalProfileIn | None, Body()] = None
) -> EvalTokenOut:
    profile = body or EvalProfileIn()
    email, name = new_eval_identity()
    user = create_user(session, email, name, None, profile, is_eval=True)
    token, _ = issue_token(session, user, kind="eval")
    session.commit()
    return EvalTokenOut(token=token)
