from typing import Any

MAX_CARD_DISHES = 9
MAX_SKIPPED = 4


def _dish(dish: dict, restaurant: dict) -> dict[str, Any]:
    return {
        "id": dish["id"],
        "name": dish["name"],
        "price": dish["price"],
        "veg_type": dish["veg_type"],
        "jain_friendly": dish["jain_friendly"],
        "spice_level": dish["spice_level"],
        "eta_minutes": dish["eta_minutes"],
        "rating": dish["rating"],
        "restaurant_id": restaurant["id"],
        "restaurant_name": restaurant["name"],
        "cuisine": restaurant["cuisine"],
        "is_open": restaurant["is_open"],
    }


def search_cards(data: dict) -> dict[str, Any] | None:
    dishes: list[dict] = []
    for hit in data.get("restaurants", []):
        for dish in hit.get("dishes", []):
            dishes.append(_dish(dish, hit))
    if not dishes:
        return None
    return {
        "source": "search_restaurants",
        "restaurant": None,
        "dishes": dishes[:MAX_CARD_DISHES],
        "more": max(len(dishes) - MAX_CARD_DISHES, 0),
        "skipped": [],
        "hidden_count": 0,
        "orderable": True,
    }


def menu_cards(data: dict) -> dict[str, Any] | None:
    restaurant = data.get("restaurant")
    if not restaurant:
        return None
    dishes = [_dish(d, restaurant) for d in data.get("dishes", [])]
    skipped = [
        {"id": h["id"], "name": h["name"], "reasons": h["reasons"]}
        for h in data.get("hidden_for_profile", [])[:MAX_SKIPPED]
    ]
    if not dishes and not skipped:
        return None
    return {
        "source": "get_menu",
        "restaurant": {
            "id": restaurant["id"],
            "name": restaurant["name"],
            "cuisine": restaurant["cuisine"],
            "rating": restaurant["rating"],
            "is_open": restaurant["is_open"],
            "eta_minutes": restaurant["eta_minutes"],
        },
        "dishes": dishes[:MAX_CARD_DISHES],
        "more": max(len(dishes) - MAX_CARD_DISHES, 0),
        "skipped": skipped,
        "hidden_count": data.get("hidden_count", len(skipped)),
        "orderable": bool(data.get("orderable", True)),
    }


def dish_cards(tool: str, data: dict) -> dict[str, Any] | None:
    if tool == "search_restaurants":
        return search_cards(data)
    if tool == "get_menu":
        return menu_cards(data)
    return None
