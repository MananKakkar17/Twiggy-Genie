from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError

from app.deps import AuthDep, SessionDep
from app.ratelimit import clear_failures, client_ip, locked_out, rate_limit, record_failure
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
    dependencies=[
        Depends(rate_limit("signup", 5, 60)),
        Depends(rate_limit("signup_hour", 30, 3600)),
    ],
)
def signup(body: SignupIn, session: SessionDep) -> AuthOut:
    if body.website:
        raise HTTPException(status_code=400, detail="Could not create the account")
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


@router.post("/login", response_model=AuthOut, dependencies=[Depends(rate_limit("login", 20, 60))])
def login(body: LoginIn, request: Request, session: SessionDep) -> AuthOut:
    key = f"{body.email.lower()}|{client_ip(request)}"
    if locked_out(key):
        raise HTTPException(
            status_code=429,
            detail="Too many failed attempts. Try again in 15 minutes.",
            headers={"Retry-After": "900"},
        )
    user = authenticate(session, body.email, body.password)
    if user is None:
        record_failure(key)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    clear_failures(key)
    token, expires_at = issue_token(session, user)
    session.commit()
    return _auth_response(user, token, expires_at)


@router.post("/logout", status_code=204)
def logout(auth: AuthDep, session: SessionDep) -> Response:
    revoke_token(session, auth.token)
    return Response(status_code=204)
