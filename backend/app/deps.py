from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import AccessToken, Profile, User
from app.services.auth import resolve_token

SessionDep = Annotated[Session, Depends(get_session)]


@dataclass
class AuthContext:
    user: User
    profile: Profile
    token: AccessToken


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


def parse_bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def get_auth(
    session: SessionDep, authorization: Annotated[str | None, Header()] = None
) -> AuthContext:
    raw = parse_bearer(authorization)
    if raw is None:
        raise _unauthorized("Missing or malformed bearer token")
    token = resolve_token(session, raw)
    if token is None:
        raise _unauthorized("Invalid or expired token")
    return AuthContext(user=token.user, profile=token.user.profile, token=token)


AuthDep = Annotated[AuthContext, Depends(get_auth)]
