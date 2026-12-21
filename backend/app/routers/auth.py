from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError

from app.deps import AuthDep, SessionDep
from app.ratelimit import rate_limit
from app.schemas import AuthOut, LoginIn, SignupIn, UserOut
from app.services.auth import (
    EmailTaken,
    authenticate,
    create_user,
    issue_token,
    revoke_token,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _auth_response(user, token: str, expires_at) -> AuthOut:
    return AuthOut(
        token=token, expires_at=expires_at, user=UserOut.model_validate(user, from_attributes=True)
    )


@router.post(
    "/signup",
    response_model=AuthOut,
    status_code=201,
    dependencies=[Depends(rate_limit("signup", 20, 60))],
)
def signup(body: SignupIn, session: SessionDep) -> AuthOut:
    try:
        user = create_user(session, body.email, body.name, body.password, body.profile)
        token, expires_at = issue_token(session, user)
        session.commit()
    except (EmailTaken, IntegrityError):
        session.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        ) from None
    return _auth_response(user, token, expires_at)


@router.post(
    "/login", response_model=AuthOut, dependencies=[Depends(rate_limit("login", 20, 60))]
)
def login(body: LoginIn, session: SessionDep) -> AuthOut:
    user = authenticate(session, body.email, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token, expires_at = issue_token(session, user)
    session.commit()
    return _auth_response(user, token, expires_at)


@router.post("/logout", status_code=204)
def logout(auth: AuthDep, session: SessionDep) -> Response:
    revoke_token(session, auth.token)
    return Response(status_code=204)
