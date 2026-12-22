from typing import Annotated

from fastapi import APIRouter, Body, Query

from app.commerce_schemas import (
    CancelOrderIn,
    OrderListOut,
    OrderOut,
    PlaceOrderIn,
    PreviewOut,
)
from app.deps import AuthDep, SessionDep
from app.services import orders as order_service

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=PreviewOut)
def preview(auth: AuthDep, session: SessionDep) -> PreviewOut:
    return order_service.preview_order(session, auth.profile, auth.user.id)


@router.post("", response_model=OrderOut, status_code=201)
def place(body: PlaceOrderIn, auth: AuthDep, session: SessionDep) -> OrderOut:
    return order_service.place_order(
        session, auth.profile, auth.user.id, body.confirmation_id, body.acknowledged_warnings
    )


@router.get("", response_model=OrderListOut)
def list_my_orders(
    auth: AuthDep, session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> OrderListOut:
    return order_service.list_orders(session, auth.user.id, limit)


@router.get("/{order_id}", response_model=OrderOut)
def track(order_id: str, auth: AuthDep, session: SessionDep) -> OrderOut:
    return order_service.track_order(session, auth.user.id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(
    order_id: str,
    auth: AuthDep,
    session: SessionDep,
    body: Annotated[CancelOrderIn | None, Body()] = None,
) -> OrderOut:
    reason = body.reason if body else None
    return order_service.cancel_order(session, auth.user.id, order_id, reason)
