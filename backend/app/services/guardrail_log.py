import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.commerce_schemas import GuardrailEventOut, GuardrailEventsOut
from app.models import GuardrailEvent


def record_event(
    session: Session,
    user_id,
    code: str,
    message: str,
    dish_id: str | None = None,
    restaurant_id: str | None = None,
) -> None:
    session.rollback()
    session.add(
        GuardrailEvent(
            id=uuid.uuid4(),
            user_id=user_id,
            code=code,
            message=message[:300],
            dish_id=dish_id,
            restaurant_id=restaurant_id,
            created_at=clock.now(),
        )
    )
    session.commit()


def list_events(session: Session, user_id, limit: int) -> GuardrailEventsOut:
    rows = session.scalars(
        select(GuardrailEvent)
        .where(GuardrailEvent.user_id == user_id)
        .order_by(GuardrailEvent.created_at.desc())
        .limit(limit)
    ).all()
    return GuardrailEventsOut(
        count=len(rows),
        events=[
            GuardrailEventOut(
                id=row.id,
                code=row.code,
                message=row.message,
                dish_id=row.dish_id,
                restaurant_id=row.restaurant_id,
                created_at=row.created_at,
            )
            for row in rows
        ],
    )
