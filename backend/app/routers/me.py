from fastapi import APIRouter

from app.deps import AuthDep, SessionDep
from app.schemas import ProfileIn, UserOut
from app.services.profiles import apply_profile

router = APIRouter(prefix="/api/me", tags=["profile"])


@router.get("", response_model=UserOut)
def read_me(auth: AuthDep) -> UserOut:
    return UserOut.model_validate(auth.user, from_attributes=True)


@router.put("/profile", response_model=UserOut)
def update_profile(body: ProfileIn, auth: AuthDep, session: SessionDep) -> UserOut:
    apply_profile(auth.profile, body)
    session.commit()
    return UserOut.model_validate(auth.user, from_attributes=True)
