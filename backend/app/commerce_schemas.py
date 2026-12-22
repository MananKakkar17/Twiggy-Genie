import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.constants import MAX_LINE_QUANTITY


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int


class RestaurantOut(BaseModel):
    id: str
    name: str
    cuisine: str
    city: str
    rating: float
    price_band: int
    is_open: bool
    open_hours: str
    description: str
    distance_km: float
    travel_minutes: int
    eta_minutes: int


class RestaurantHit(RestaurantOut):
    from_price: int
    matching_dish_count: int
    matching_dishes: list[DishOut]


class SearchOut(BaseModel):
    total: int
    count: int
    offset: int
    results: list[RestaurantHit]


class ExcludedDish(BaseModel):
    id: str
    name: str
    price: int
    reasons: list[str]


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    orderable: bool
    orderable_note: str | None
    dishes: list[DishOut]
    excluded_for_your_profile: list[ExcludedDish]


class Issue(BaseModel):
    code: str
    message: str


class DeliveryAddress(BaseModel):
    city: str
    locality: str | None
    address_line: str | None
    lat: float
    lng: float


class CartLine(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int
    veg_type: str
    spice_level: int
    allergens: list[str]
    prep_minutes: int


class CartRestaurant(BaseModel):
    id: str
    name: str
    city: str
    is_open: bool


class CartOut(BaseModel):
    restaurant: CartRestaurant | None
    items: list[CartLine]
    item_count: int
    subtotal: int
    delivery_fee: int
    total: int
    eta_minutes: int | None
    travel_minutes: int | None
    distance_km: float | None
    delivery_address: DeliveryAddress
    issues: list[Issue]
    can_checkout: bool


class AddToCartIn(BaseModel):
    dish_id: str = Field(min_length=1, max_length=20)
    quantity: int = Field(default=1, ge=1, le=MAX_LINE_QUANTITY)
    replace_cart: bool = False


class SetQuantityIn(BaseModel):
    quantity: int = Field(ge=0, le=MAX_LINE_QUANTITY)


class PreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    expires_in_seconds: int
    restaurant: CartRestaurant
    items: list[CartLine]
    subtotal: int
    delivery_fee: int
    total: int
    eta_minutes: int
    travel_minutes: int
    delivery_address: DeliveryAddress
    message: str


class PlaceOrderIn(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=64)


class CancelOrderIn(BaseModel):
    reason: str | None = Field(default=None, max_length=200)


class OrderItemOut(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int


class StatusEvent(BaseModel):
    status: str
    at: datetime


class OrderOut(BaseModel):
    id: uuid.UUID
    status: str
    restaurant: CartRestaurant
    items: list[OrderItemOut]
    subtotal: int
    delivery_fee: int
    total: int
    placed_at: datetime
    eta_minutes: int
    eta_minutes_remaining: int
    estimated_delivery_at: datetime
    delivery_address: DeliveryAddress
    history: list[StatusEvent]
    can_cancel: bool
    cancel_reason: str | None
    simulation_speed: float


class OrderListOut(BaseModel):
    count: int
    orders: list[OrderOut]


SortKey = Literal["relevance", "eta", "rating", "price"]
