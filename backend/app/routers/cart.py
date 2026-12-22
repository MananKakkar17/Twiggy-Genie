from fastapi import APIRouter

from app.commerce_schemas import AddToCartIn, CartOut, SetQuantityIn
from app.deps import AuthDep, SessionDep
from app.services import cart as cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartOut)
def read_cart(auth: AuthDep, session: SessionDep) -> CartOut:
    return cart_service.view_cart(session, auth.profile, auth.user.id)


@router.post("/items", response_model=CartOut)
def add_item(body: AddToCartIn, auth: AuthDep, session: SessionDep) -> CartOut:
    return cart_service.add_to_cart(
        session, auth.profile, auth.user.id, body.dish_id, body.quantity, body.replace_cart
    )


@router.patch("/items/{dish_id}", response_model=CartOut)
def change_quantity(
    dish_id: str, body: SetQuantityIn, auth: AuthDep, session: SessionDep
) -> CartOut:
    return cart_service.set_quantity(session, auth.profile, auth.user.id, dish_id, body.quantity)


@router.delete("/items/{dish_id}", response_model=CartOut)
def remove_item(dish_id: str, auth: AuthDep, session: SessionDep) -> CartOut:
    return cart_service.set_quantity(session, auth.profile, auth.user.id, dish_id, 0)


@router.delete("", response_model=CartOut)
def empty_cart(auth: AuthDep, session: SessionDep) -> CartOut:
    return cart_service.clear_cart(session, auth.profile, auth.user.id)
