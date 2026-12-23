import re
import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import String, cast, func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app import clock
from app.commerce_schemas import (
    CartOut,
    CartRestaurant,
    DeliveryAddress,
    OrderItemOut,
    OrderListOut,
    OrderOut,
    PreviewOut,
    StatusEvent,
)
from app.config import get_settings
from app.domain import lifecycle
from app.domain.fingerprint import cart_fingerprint
from app.domain.guardrails import ACKNOWLEDGEMENT_REQUIRED
from app.errors import DomainError
from app.models import Order, OrderConfirmation, OrderItem, Profile
from app.services.cart import cart_view, load_cart, lock_cart
from app.services.guardrail_log import record_event


def _fingerprint(view: CartOut, profile: Profile) -> str:
    assert view.restaurant is not None
    return cart_fingerprint(
        view.restaurant.id,
        [(line.dish_id, line.quantity, line.unit_price) for line in view.items],
        profile.lat,
        profile.lng,
        view.total,
    )


def _checked_cart(session: Session, profile: Profile, user_id) -> CartOut:
    view = cart_view(load_cart(session, user_id), profile)
    if not view.items or view.restaurant is None:
        raise DomainError("CART_EMPTY", "Your cart is empty. Add dishes before ordering.")
    if view.issues:
        first = view.issues[0]
        details = {"dish_id": first.dish_id} if first.dish_id else None
        raise DomainError(first.code, first.message, 409, details)
    return view


def _preview_message(view: CartOut) -> str:
    text = (
        "This is a preview only. Nothing has been ordered. Show it to the user and place "
        "the order only after they clearly say yes, using this confirmation_id."
    )
    if view.warnings:
        codes = ", ".join(w.code for w in view.warnings)
        text += (
            f" Warnings apply ({codes}). Tell the user about each one and place the order only "
            f"after they explicitly accept them, passing those codes in acknowledged_warnings."
        )
    return text


def preview_order(session: Session, profile: Profile, user_id) -> PreviewOut:
    lock_cart(session, user_id)
    view = _checked_cart(session, profile, user_id)
    now = clock.now()
    ttl = timedelta(minutes=get_settings().confirmation_ttl_minutes)
    session.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(expires_at=now)
    )
    confirmation = OrderConfirmation(
        id="cf_" + secrets.token_urlsafe(18),
        user_id=user_id,
        fingerprint=_fingerprint(view, profile),
        total=view.total,
        created_at=now,
        expires_at=now + ttl,
    )
    session.add(confirmation)
    session.commit()
    assert view.restaurant is not None and view.eta_minutes is not None
    assert view.travel_minutes is not None
    return PreviewOut(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        expires_in_seconds=int(ttl.total_seconds()),
        restaurant=view.restaurant,
        items=view.items,
        subtotal=view.subtotal,
        delivery_fee=view.delivery_fee,
        total=view.total,
        eta_minutes=view.eta_minutes,
        travel_minutes=view.travel_minutes,
        delivery_address=view.delivery_address,
        budget=view.budget,
        warnings=view.warnings,
        acknowledgement_required=[w.code for w in view.warnings],
        message=_preview_message(view),
    )


def place_order(
    session: Session,
    profile: Profile,
    user_id,
    confirmation_id: str,
    acknowledged_warnings: list[str] | None = None,
) -> OrderOut:
    lock_cart(session, user_id)
    now = clock.now()
    confirmation = session.get(OrderConfirmation, confirmation_id.strip())
    if confirmation is None or confirmation.user_id != user_id:
        raise DomainError(
            "CONFIRMATION_NOT_FOUND",
            "No such confirmation_id. Call preview_order first and use the id it returns.",
            404,
        )
    if confirmation.used_at is not None:
        raise DomainError(
            "CONFIRMATION_USED", "This confirmation_id was already used to place an order."
        )
    if confirmation.expires_at <= now:
        raise DomainError(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Call preview_order again.",
            410,
        )
    view = _checked_cart(session, profile, user_id)
    if _fingerprint(view, profile) != confirmation.fingerprint:
        raise DomainError(
            "CART_CHANGED",
            "The cart or address changed after the preview. Call preview_order again.",
        )
    required = [w.code for w in view.warnings]
    missing = [code for code in required if code not in set(acknowledged_warnings or [])]
    if missing:
        message = (
            " ".join(w.message for w in view.warnings)
            + " Ask the user to confirm explicitly, then call place_order again with the same "
            + f"confirmation_id and acknowledged_warnings set to {required}."
        )
        record_event(
            session,
            user_id,
            ACKNOWLEDGEMENT_REQUIRED,
            message,
            restaurant_id=view.restaurant.id if view.restaurant else None,
        )
        raise DomainError(
            ACKNOWLEDGEMENT_REQUIRED,
            message,
            409,
            {"required": required, "missing": missing},
        )

    claimed = session.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(used_at=now)
    ).rowcount
    if claimed != 1:
        raise DomainError(
            "CONFIRMATION_USED", "This confirmation_id was already used to place an order."
        )

    assert view.restaurant is not None and view.travel_minutes is not None
    assert view.eta_minutes is not None
    order = Order(
        id=uuid.uuid4(),
        user_id=user_id,
        restaurant_id=view.restaurant.id,
        confirmation_id=confirmation.id,
        status=lifecycle.PLACED,
        placed_at=now,
        sim_speed=get_settings().simulator_speed,
        prep_minutes=view.eta_minutes - view.travel_minutes,
        travel_minutes=view.travel_minutes,
        subtotal=view.subtotal,
        delivery_fee=view.delivery_fee,
        total=view.total,
        delivery_city=profile.city,
        delivery_locality=profile.locality,
        delivery_address_line=profile.address_line,
        delivery_lat=profile.lat,
        delivery_lng=profile.lng,
        items=[
            OrderItem(
                dish_id=line.dish_id,
                name=line.name,
                unit_price=line.unit_price,
                quantity=line.quantity,
                veg_type=line.veg_type,
                allergens=line.allergens,
            )
            for line in view.items
        ],
    )
    session.add(order)
    cart = load_cart(session, user_id)
    if cart is not None:
        for item in list(cart.items):
            session.delete(item)
        cart.items.clear()
        cart.restaurant = None
    session.commit()
    return order_view(order, now)


def _timeline(order: Order) -> lifecycle.Timeline:
    return lifecycle.Timeline(
        placed_at=order.placed_at,
        speed=order.sim_speed,
        prep_minutes=order.prep_minutes,
        travel_minutes=order.travel_minutes,
    )


def effective_status(order: Order, now: datetime) -> str:
    if order.cancelled_at is not None and order.cancelled_at <= now:
        return lifecycle.CANCELLED
    return _timeline(order).status_at(now)


def order_view(order: Order, now: datetime) -> OrderOut:
    timeline = _timeline(order)
    status = effective_status(order, now)
    cancelled = status == lifecycle.CANCELLED
    history = [
        StatusEvent(status=s, at=timeline.reached_at(s))
        for s in lifecycle.STATUS_FLOW
        if timeline.reached_at(s) <= now
        and (order.cancelled_at is None or timeline.reached_at(s) <= order.cancelled_at)
    ]
    if cancelled and order.cancelled_at is not None:
        history.append(StatusEvent(status=lifecycle.CANCELLED, at=order.cancelled_at))
    restaurant = order.restaurant
    return OrderOut(
        id=order.id,
        status=status,
        restaurant=CartRestaurant(
            id=restaurant.id, name=restaurant.name, city=restaurant.city, is_open=restaurant.is_open
        ),
        items=[
            OrderItemOut(
                dish_id=i.dish_id,
                name=i.name,
                unit_price=i.unit_price,
                quantity=i.quantity,
                line_total=i.unit_price * i.quantity,
            )
            for i in order.items
        ],
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        total=order.total,
        placed_at=order.placed_at,
        eta_minutes=timeline.total_minutes,
        eta_minutes_remaining=0 if cancelled else timeline.remaining_minutes(now),
        estimated_delivery_at=timeline.delivery_time(),
        delivery_address=DeliveryAddress(
            city=order.delivery_city,
            locality=order.delivery_locality,
            address_line=order.delivery_address_line,
            lat=order.delivery_lat,
            lng=order.delivery_lng,
        ),
        history=history,
        can_cancel=status in lifecycle.CANCELLABLE,
        cancel_reason=order.cancel_reason,
        simulation_speed=order.sim_speed,
    )


_HEX_PREFIX = re.compile(r"^[0-9a-f]{6,32}$")


def _not_found(order_id: str) -> DomainError:
    return DomainError("ORDER_NOT_FOUND", f"No order with id {order_id}", 404)


def _find_order(session: Session, user_id, order_id: str) -> Order:
    options = (joinedload(Order.restaurant), selectinload(Order.items))
    cleaned = order_id.strip()
    try:
        parsed = uuid.UUID(cleaned)
    except ValueError:
        parsed = None
    if parsed is not None:
        order = session.scalar(
            select(Order).where(Order.id == parsed, Order.user_id == user_id).options(*options)
        )
    else:
        prefix = cleaned.lstrip("#").replace("-", "").lower()
        if not _HEX_PREFIX.match(prefix):
            raise _not_found(order_id)
        matches = session.scalars(
            select(Order)
            .where(
                Order.user_id == user_id,
                func.replace(cast(Order.id, String), "-", "").like(prefix + "%"),
            )
            .options(*options)
            .limit(2)
        ).all()
        order = matches[0] if len(matches) == 1 else None
    if order is None:
        raise _not_found(order_id)
    return order


def _sync_status(session: Session, order: Order, now: datetime) -> None:
    status = effective_status(order, now)
    if order.status != status:
        order.status = status
        session.commit()


def track_order(session: Session, user_id, order_id: str) -> OrderOut:
    order = _find_order(session, user_id, order_id)
    now = clock.now()
    _sync_status(session, order, now)
    return order_view(order, now)


def list_orders(session: Session, user_id, limit: int = 20) -> OrderListOut:
    now = clock.now()
    orders = session.scalars(
        select(Order)
        .where(Order.user_id == user_id)
        .order_by(Order.placed_at.desc())
        .limit(limit)
        .options(joinedload(Order.restaurant), selectinload(Order.items))
    ).all()
    for order in orders:
        _sync_status(session, order, now)
    return OrderListOut(count=len(orders), orders=[order_view(o, now) for o in orders])


def cancel_order(session: Session, user_id, order_id: str, reason: str | None) -> OrderOut:
    order = _find_order(session, user_id, order_id)
    now = clock.now()
    status = effective_status(order, now)
    if status not in lifecycle.CANCELLABLE:
        raise DomainError(
            "CANNOT_CANCEL",
            f"This order is {status} and can no longer be cancelled. Orders can only be "
            f"cancelled while PLACED, ACCEPTED or PREPARING.",
        )
    order.cancelled_at = now
    order.cancel_reason = (reason or "").strip() or None
    order.status = lifecycle.CANCELLED
    session.commit()
    return order_view(order, now)
