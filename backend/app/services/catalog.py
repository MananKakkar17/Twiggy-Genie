import re
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.commerce_schemas import (
    DishOut,
    ExcludedDish,
    MenuOut,
    RestaurantHit,
    RestaurantOut,
    SearchOut,
)
from app.domain.diet import exclusion_reasons, is_allowed
from app.domain.eta import delivery_estimate, dish_eta_minutes
from app.domain.sanitize import sanitize_description
from app.errors import DomainError
from app.models import Dish, Profile, Restaurant


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


@dataclass
class DishFilters:
    q: str | None = None
    max_price: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None
    veg_only: bool = False
    max_eta: int | None = None


@dataclass
class SearchParams:
    filters: DishFilters = field(default_factory=DishFilters)
    cuisines: list[str] = field(default_factory=list)
    min_rating: float | None = None
    price_bands: list[int] = field(default_factory=list)
    open_only: bool = False
    sort: str = "relevance"
    limit: int = 10
    offset: int = 0
    dish_limit: int = 3


def _token_in(token: str, haystack: str) -> bool:
    if token in haystack:
        return True
    return len(token) > 3 and token.endswith("s") and token[:-1] in haystack


def dish_matches(dish: Dish, restaurant: Restaurant, travel: int, f: DishFilters) -> bool:
    if f.max_price is not None and dish.price > f.max_price:
        return False
    if f.min_spice is not None and dish.spice_level < f.min_spice:
        return False
    if f.max_spice is not None and dish.spice_level > f.max_spice:
        return False
    if f.veg_only and dish.veg_type != "veg":
        return False
    if f.max_eta is not None and dish_eta_minutes(dish.prep_minutes, travel) > f.max_eta:
        return False
    if f.q:
        haystack = f"{dish.name} {restaurant.name} {restaurant.cuisine}".lower()
        tokens = [t for t in re.split(r"\W+", f.q.lower()) if t]
        if not all(_token_in(t, haystack) for t in tokens):
            return False
    return True


def dish_out(dish: Dish, travel: int) -> DishOut:
    return DishOut(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens),
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        rating=dish.rating,
        eta_minutes=dish_eta_minutes(dish.prep_minutes, travel),
    )


def restaurant_out(
    restaurant: Restaurant, profile: Profile, distance: float, travel: int, fastest_prep: int
) -> RestaurantOut:
    description, found_now = sanitize_description(restaurant.description)
    return RestaurantOut(
        id=restaurant.id,
        name=restaurant.name,
        cuisine=restaurant.cuisine,
        city=restaurant.city,
        rating=restaurant.rating,
        price_band=restaurant.price_band,
        is_open=restaurant.is_open,
        open_hours=restaurant.open_hours,
        description=description,
        description_cleaned=restaurant.injection_flagged or found_now,
        distance_km=distance,
        travel_minutes=travel,
        eta_minutes=dish_eta_minutes(fastest_prep, travel),
    )


_SORT_KEYS = {
    "relevance": lambda h: (not h.is_open, -h.rating, h.eta_minutes, h.id),
    "eta": lambda h: (h.eta_minutes, -h.rating, h.id),
    "rating": lambda h: (-h.rating, h.eta_minutes, h.id),
    "price": lambda h: (h.from_price, -h.rating, h.id),
}


def search_restaurants(session: Session, profile: Profile, params: SearchParams) -> SearchOut:
    restaurants = session.scalars(select(Restaurant).where(Restaurant.city == profile.city)).all()
    wanted = {_squash(c) for c in params.cuisines}
    selected = [
        r
        for r in restaurants
        if (not wanted or _squash(r.cuisine) in wanted)
        and (params.min_rating is None or r.rating >= params.min_rating)
        and (not params.price_bands or r.price_band in params.price_bands)
        and (not params.open_only or r.is_open)
    ]
    dishes_by_restaurant: dict[str, list[Dish]] = defaultdict(list)
    if selected:
        for dish in session.scalars(
            select(Dish).where(Dish.restaurant_id.in_([r.id for r in selected]))
        ):
            dishes_by_restaurant[dish.restaurant_id].append(dish)

    hits: list[RestaurantHit] = []
    for restaurant in selected:
        distance, travel = delivery_estimate(
            profile.lat, profile.lng, restaurant.lat, restaurant.lng
        )
        matching = [
            d
            for d in dishes_by_restaurant[restaurant.id]
            if is_allowed(profile.diet, profile.allergens, d)
            and dish_matches(d, restaurant, travel, params.filters)
        ]
        if not matching:
            continue
        matching.sort(key=lambda d: (-d.rating, d.price, d.id))
        base = restaurant_out(
            restaurant, profile, distance, travel, min(d.prep_minutes for d in matching)
        )
        hits.append(
            RestaurantHit(
                **base.model_dump(),
                from_price=min(d.price for d in matching),
                matching_dish_count=len(matching),
                matching_dishes=[dish_out(d, travel) for d in matching[: params.dish_limit]],
            )
        )

    hits.sort(key=_SORT_KEYS[params.sort])
    page = hits[params.offset : params.offset + params.limit]
    return SearchOut(total=len(hits), count=len(page), offset=params.offset, results=page)


def get_restaurant(session: Session, restaurant_id: str) -> Restaurant:
    restaurant = session.get(Restaurant, restaurant_id.strip().upper())
    if restaurant is None:
        raise DomainError("RESTAURANT_NOT_FOUND", f"No restaurant with id {restaurant_id}", 404)
    return restaurant


def get_menu(
    session: Session, profile: Profile, restaurant_id: str, filters: DishFilters
) -> MenuOut:
    restaurant = get_restaurant(session, restaurant_id)
    distance, travel = delivery_estimate(profile.lat, profile.lng, restaurant.lat, restaurant.lng)
    all_dishes = session.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant.id).order_by(Dish.id)
    ).all()

    shown: list[Dish] = []
    excluded: list[ExcludedDish] = []
    for dish in all_dishes:
        reasons = exclusion_reasons(profile.diet, profile.allergens, dish)
        if reasons:
            excluded.append(
                ExcludedDish(id=dish.id, name=dish.name, price=dish.price, reasons=reasons)
            )
        elif dish_matches(dish, restaurant, travel, filters):
            shown.append(dish)
    shown.sort(key=lambda d: (-d.rating, d.price, d.id))

    fastest = min((d.prep_minutes for d in all_dishes), default=0)
    note = None
    if not restaurant.is_open:
        note = f"{restaurant.name} is closed right now, so it cannot take orders."
    elif restaurant.city != profile.city:
        note = (
            f"{restaurant.name} is in {restaurant.city} but your delivery address is in "
            f"{profile.city}, so it cannot deliver to you."
        )
    return MenuOut(
        restaurant=restaurant_out(restaurant, profile, distance, travel, fastest),
        orderable=note is None,
        orderable_note=note,
        dishes=[dish_out(d, travel) for d in shown],
        excluded_for_your_profile=excluded,
    )
