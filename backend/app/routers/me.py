from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.deps import AuthDep, SessionDep
from app.schemas import ProfileIn, UserOut
from app.services import preferences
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


class NoteIn(BaseModel):
    text: str


@router.get("/preferences")
def read_preferences(auth: AuthDep, session: SessionDep) -> dict:
    return preferences.view(session, auth.user.id)


@router.post("/preferences/notes", status_code=201)
def add_preference_note(body: NoteIn, auth: AuthDep, session: SessionDep) -> dict:
    preferences.add_note(session, auth.user.id, body.text)
    return preferences.view(session, auth.user.id)


@router.delete("/preferences/notes/{note_id}")
def remove_preference_note(note_id: str, auth: AuthDep, session: SessionDep) -> dict:
    preferences.delete_note(session, auth.user.id, note_id)
    return preferences.view(session, auth.user.id)


@router.delete("/preferences/notes", status_code=204)
def clear_preference_notes(auth: AuthDep, session: SessionDep) -> Response:
    preferences.clear_notes(session, auth.user.id)
    return Response(status_code=204)
