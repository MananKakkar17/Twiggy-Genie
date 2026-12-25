from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from app.deps import AuthDep, SessionDep
from app.services import suggestions

router = APIRouter(prefix="/api", tags=["suggestions"])


@router.get("/suggestions")
async def read_suggestions(auth: AuthDep, session: SessionDep) -> dict:
    await run_in_threadpool(suggestions.fetch_weather, auth.profile.city)
    return suggestions.build(session, auth.profile)
