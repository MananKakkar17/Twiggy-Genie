import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import AccessToken, Profile, User
from app.schemas import ProfileIn
from app.security import hash_password, hash_token, new_token, verify_password
from app.services.profiles import apply_profile


class EmailTaken(Exception):
    pass


def create_user(
    session: Session,
    email: str,
    name: str,
    password: str | None,
    profile: ProfileIn,
    is_eval: bool = False,
) -> User:
    email = email.strip().lower()
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailTaken(email)
    user = User(
        email=email,
        name=name.strip(),
        password_hash=hash_password(password) if password else None,
        is_eval=is_eval,
    )
    user.profile = apply_profile(Profile(), profile)
    session.add(user)
    session.flush()
    return user


def authenticate(session: Session, email: str, password: str) -> User | None:
    user = session.scalar(select(User).where(User.email == email.strip().lower()))
    stored = user.password_hash if user else None
    if not verify_password(password, stored) or user is None:
        return None
    return user


def issue_token(session: Session, user: User, kind: str = "web") -> tuple[str, datetime]:
    settings = get_settings()
    days = settings.eval_token_ttl_days if kind == "eval" else settings.token_ttl_days
    raw = new_token()
    expires_at = datetime.now(UTC) + timedelta(days=days)
    session.add(
        AccessToken(user_id=user.id, token_hash=hash_token(raw), kind=kind, expires_at=expires_at)
    )
    session.flush()
    return raw, expires_at


def resolve_token(session: Session, raw: str) -> AccessToken | None:
    token = session.scalar(
        select(AccessToken)
        .where(
            AccessToken.token_hash == hash_token(raw),
            AccessToken.revoked_at.is_(None),
            AccessToken.expires_at > func.now(),
        )
        .options(joinedload(AccessToken.user).joinedload(User.profile))
    )
    if token is None:
        return None
    token.last_used_at = datetime.now(UTC)
    session.commit()
    return token


def revoke_token(session: Session, token: AccessToken) -> None:
    token.revoked_at = datetime.now(UTC)
    session.commit()


def new_eval_identity() -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:12]
    return f"eval-{suffix}@eval.twiggy.test", f"Eval User {suffix[:4]}"
