from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import clock
from app.config import get_settings
from app.models import AccessToken, Restaurant, User
from app.seed import seed_all

TOKEN_GRACE = timedelta(days=1)


def seed_if_empty(session: Session) -> bool:
    if not get_settings().seed_when_empty:
        return False
    count = session.scalar(select(func.count()).select_from(Restaurant))
    if count:
        return False
    seed_all(session)
    return True


def purge_stale(session: Session) -> dict[str, int]:
    now = clock.now()
    tokens = session.execute(
        delete(AccessToken).where(
            (AccessToken.expires_at < now - TOKEN_GRACE)
            | (AccessToken.revoked_at.is_not(None) & (AccessToken.revoked_at < now - TOKEN_GRACE))
        )
    ).rowcount
    days = get_settings().purge_eval_users_after_days
    users = 0
    if days > 0:
        users = session.execute(
            delete(User).where(User.is_eval.is_(True), User.created_at < now - timedelta(days=days))
        ).rowcount
    session.commit()
    return {"tokens": tokens, "eval_users": users}
