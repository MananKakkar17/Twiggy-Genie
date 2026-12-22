import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from app.commerce_schemas import CartLine, CartOut, CartRestaurant, DeliveryAddress, Issue
from app.constants import DELIVERY_FEE, MAX_LINE_QUANTITY
from app.domain.eta import delivery_estimate, order_eta_minutes
from app.domain.guardrails import Conflict, dish_conflict, order_warnings
from app.errors import DomainError
from app.models import Cart, CartItem, Dish, Profile, Restaurant
from app.services.guardrail_log import record_event


def load_cart(session: Session, user_id) -> Cart | None:
    return (
        session.scalars(
            select(Cart)
            .where(Cart.user_id == user_id)
            .options(
                joinedload(Cart.items).joinedload(CartItem.dish),
                joinedload(Cart.restaurant),
            )
            .execution_options(populate_existing=True)
        )
        .unique()
        .first()
    )


def lock_cart(session: Session, user_id) -> Cart:
    session.execute(
        insert(Cart)
        .values(id=uuid.uuid4(), user_id=user_id)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    session.execute(select(Cart.id).where(Cart.user_id == user_id).with_for_update())
    cart = load_cart(session, user_id)
    assert cart is not None
    return cart


def delivery_address(profile: Profile) -> DeliveryAddress:
    return DeliveryAddress(
        city=profile.city,
        locality=profile.locality,
        address_line=profile.address_line,
        lat=profile.lat,
        lng=profile.lng,
    )


def conflict_error(dish: Dish, conflict: Conflict) -> DomainError:
    return DomainError(
        conflict.code,
        conflict.message,
        409,
        {
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "reasons": conflict.reasons,
            "allergens": conflict.allergens,
            "override_allowed": False,
        },
    )


def enforce_profile_rules(session: Session, profile: Profile, user_id, dish: Dish) -> None:
    conflict = dish_conflict(profile.diet, profile.allergens, dish)
    if conflict is None:
        return
    record_event(
        session, user_id, conflict.code, conflict.message, dish.id, dish.restaurant_id
    )
    raise conflict_error(dish, conflict)


def cart_issues(restaurant: Restaurant, profile: Profile, dishes: list[Dish]) -> list[Issue]:
    issues: list[Issue] = []
    for dish in dishes:
        conflict = dish_conflict(profile.diet, profile.allergens, dish)
        if conflict is not None:
            issues.append(Issue(code=conflict.code, message=conflict.message, dish_id=dish.id))
    if not restaurant.is_open:
        issues.append(
            Issue(
                code="RESTAURANT_CLOSED",
                message=f"{restaurant.name} is closed right now, so it cannot take orders.",
            )
        )
    if restaurant.city != profile.city:
        issues.append(
            Issue(
                code="OUT_OF_CITY",
                message=(
                    f"{restaurant.name} is in {restaurant.city} but your delivery address is in "
                    f"{profile.city}, so it cannot deliver to you."
                ),
            )
        )
    return issues


def cart_view(cart: Cart | None, profile: Profile) -> CartOut:
    address = delivery_address(profile)
    if cart is None or not cart.items or cart.restaurant is None:
        return CartOut(
            restaurant=None,
            items=[],
            item_count=0,
            subtotal=0,
            delivery_fee=0,
            total=0,
            eta_minutes=None,
            travel_minutes=None,
            distance_km=None,
            delivery_address=address,
            budget=profile.default_budget,
            issues=[],
            warnings=[],
            can_checkout=False,
        )
    restaurant = cart.restaurant
    if any(item.dish.restaurant_id != restaurant.id for item in cart.items):
        raise DomainError(
            "CART_INCONSISTENT",
            "Your cart is in an inconsistent state. Clear the cart and add your dishes again.",
        )
    distance, travel = delivery_estimate(profile.lat, profile.lng, restaurant.lat, restaurant.lng)
    lines = [
        CartLine(
            dish_id=item.dish.id,
            name=item.dish.name,
            unit_price=item.dish.price,
            quantity=item.quantity,
            line_total=item.dish.price * item.quantity,
            veg_type=item.dish.veg_type,
            spice_level=item.dish.spice_level,
            allergens=list(item.dish.allergens),
            prep_minutes=item.dish.prep_minutes,
        )
        for item in cart.items
    ]
    subtotal = sum(line.line_total for line in lines)
    issues = cart_issues(restaurant, profile, [item.dish for item in cart.items])
    warnings = [
        Issue(code=w.code, message=w.message)
        for w in order_warnings(subtotal + DELIVERY_FEE, profile.default_budget)
    ]
    return CartOut(
        restaurant=CartRestaurant(
            id=restaurant.id, name=restaurant.name, city=restaurant.city, is_open=restaurant.is_open
        ),
        items=lines,
        item_count=sum(line.quantity for line in lines),
        subtotal=subtotal,
        delivery_fee=DELIVERY_FEE,
        total=subtotal + DELIVERY_FEE,
        eta_minutes=order_eta_minutes((line.prep_minutes for line in lines), travel),
        travel_minutes=travel,
        distance_km=distance,
        delivery_address=address,
        budget=profile.default_budget,
        issues=issues,
        warnings=warnings,
        can_checkout=not issues,
    )


def view_cart(session: Session, profile: Profile, user_id) -> CartOut:
    return cart_view(load_cart(session, user_id), profile)


def _clear_items(session: Session, cart: Cart) -> None:
    for item in list(cart.items):
        session.delete(item)
    cart.items.clear()
    cart.restaurant = None
    session.flush()


def add_to_cart(
    session: Session, profile: Profile, user_id, dish_id: str, quantity: int, replace_cart: bool
) -> CartOut:
    dish = session.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise DomainError("DISH_NOT_FOUND", f"No dish with id {dish_id}", 404)
    enforce_profile_rules(session, profile, user_id, dish)
    restaurant = session.get(Restaurant, dish.restaurant_id)
    if not restaurant.is_open:
        raise DomainError(
            "RESTAURANT_CLOSED",
            f"{restaurant.name} is closed right now, so it cannot take orders.",
        )
    cart = lock_cart(session, user_id)
    if cart.items and cart.restaurant_id != restaurant.id:
        if not replace_cart:
            current = cart.restaurant.name if cart.restaurant else cart.restaurant_id
            raise DomainError(
                "DIFFERENT_RESTAURANT",
                f"Your cart already has items from {current}. A cart can only hold one "
                f"restaurant. Clear the cart first, or add with replace_cart set to true.",
            )
        _clear_items(session, cart)
    existing = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing is not None:
        if existing.quantity + quantity > MAX_LINE_QUANTITY:
            raise DomainError(
                "QUANTITY_LIMIT",
                f"You can order at most {MAX_LINE_QUANTITY} of one dish.",
                422,
            )
        existing.quantity += quantity
    else:
        cart.items.append(CartItem(dish_id=dish.id, quantity=quantity))
    cart.restaurant = restaurant
    session.commit()
    return view_cart(session, profile, user_id)


def set_quantity(
    session: Session, profile: Profile, user_id, dish_id: str, quantity: int
) -> CartOut:
    cart = lock_cart(session, user_id)
    item = next((i for i in cart.items if i.dish_id == dish_id.strip().upper()), None)
    if item is None:
        raise DomainError("ITEM_NOT_IN_CART", f"Dish {dish_id} is not in your cart", 404)
    if quantity > item.quantity:
        enforce_profile_rules(session, profile, user_id, item.dish)
    if quantity == 0:
        cart.items.remove(item)
        session.delete(item)
        if not cart.items:
            cart.restaurant = None
    else:
        item.quantity = quantity
    session.commit()
    return view_cart(session, profile, user_id)


def clear_cart(session: Session, profile: Profile, user_id) -> CartOut:
    cart = lock_cart(session, user_id)
    _clear_items(session, cart)
    session.commit()
    return view_cart(session, profile, user_id)
