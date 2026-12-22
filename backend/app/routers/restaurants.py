from typing import Annotated

from fastapi import APIRouter, Query

from app.commerce_schemas import MenuOut, SearchOut, SortKey
from app.deps import AuthDep, SessionDep
from app.services.catalog import DishFilters, SearchParams, get_menu, search_restaurants

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


def _split(values: list[str] | None) -> list[str]:
    return [part.strip() for value in values or [] for part in value.split(",") if part.strip()]


@router.get("", response_model=SearchOut)
def search(
    auth: AuthDep,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    cuisine: Annotated[list[str] | None, Query()] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    max_eta: Annotated[int | None, Query(ge=1, le=300)] = None,
    max_price: Annotated[int | None, Query(ge=1)] = None,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    veg_only: bool = False,
    open_only: bool = False,
    price_band: Annotated[list[int] | None, Query()] = None,
    sort: SortKey = "relevance",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    dish_limit: Annotated[int, Query(ge=1, le=10)] = 3,
) -> SearchOut:
    params = SearchParams(
        filters=DishFilters(
            q=q,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            veg_only=veg_only,
            max_eta=max_eta,
        ),
        cuisines=_split(cuisine),
        min_rating=min_rating,
        price_bands=price_band or [],
        open_only=open_only,
        sort=sort,
        limit=limit,
        offset=offset,
        dish_limit=dish_limit,
    )
    return search_restaurants(session, auth.profile, params)


@router.get("/{restaurant_id}/menu", response_model=MenuOut)
def menu(
    restaurant_id: str,
    auth: AuthDep,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    max_price: Annotated[int | None, Query(ge=1)] = None,
    min_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    max_spice: Annotated[int | None, Query(ge=0, le=5)] = None,
    veg_only: bool = False,
    max_eta: Annotated[int | None, Query(ge=1, le=300)] = None,
) -> MenuOut:
    filters = DishFilters(
        q=q,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        veg_only=veg_only,
        max_eta=max_eta,
    )
    return get_menu(session, auth.profile, restaurant_id, filters)
