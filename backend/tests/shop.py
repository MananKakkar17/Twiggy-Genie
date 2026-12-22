from sqlalchemy import select

from app.models import Dish, Restaurant

CENTRE_PROFILE = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 5000}


def token_for(client, **profile) -> str:
    body = {**CENTRE_PROFILE, **profile}
    response = client.post("/api/eval/token", json=body)
    assert response.status_code == 200, response.text
    return response.json()["token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def dish_of(session, restaurant_id: str, index: int = 0) -> str:
    return session.scalars(
        select(Dish.id).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
    ).all()[index]


def open_restaurants(session, city: str) -> list[str]:
    return list(
        session.scalars(
            select(Restaurant.id)
            .where(Restaurant.city == city, Restaurant.is_open.is_(True))
            .order_by(Restaurant.id)
        )
    )


def add(client, token: str, dish_id: str, quantity: int = 1, **extra):
    return client.post(
        "/api/cart/items",
        json={"dish_id": dish_id, "quantity": quantity, **extra},
        headers=auth(token),
    )


def preview(client, token: str):
    return client.post("/api/orders/preview", headers=auth(token))


def place(client, token: str, confirmation_id: str):
    return client.post(
        "/api/orders", json={"confirmation_id": confirmation_id}, headers=auth(token)
    )


def order_it(client, token: str, dish_id: str = "D0001", quantity: int = 1) -> dict:
    assert add(client, token, dish_id, quantity).status_code == 200
    previewed = preview(client, token)
    assert previewed.status_code == 200, previewed.text
    placed = place(client, token, previewed.json()["confirmation_id"])
    assert placed.status_code == 201, placed.text
    return placed.json()


def track(client, token: str, order_id: str):
    return client.get(f"/api/orders/{order_id}", headers=auth(token))
