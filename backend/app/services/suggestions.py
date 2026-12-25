import json
import time
import urllib.request
from datetime import timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import clock
from app.constants import CITY_CENTRES
from app.domain.diet import is_allowed
from app.models import Dish, Profile, Restaurant

IST = timezone(timedelta(hours=5, minutes=30))
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}"
    "&current=temperature_2m,weather_code"
)
WEATHER_TTL_SECONDS = 1800.0
WEATHER_TIMEOUT_SECONDS = 2.0
MAX_ITEMS = 4

DAYPARTS = (
    (
        5,
        11,
        "morning",
        "Good morning",
        ["Idli Sambar", "Masala Dosa", "Rava Upma", "Medu Vada", "Aloo Paratha"],
    ),
    (
        11,
        15,
        "lunch",
        "Lunch time",
        [
            "Veg Thali",
            "Veg Dum Biryani",
            "Dal Makhani",
            "Lemon Rice",
            "Jeera Rice",
            "Hyderabadi Chicken Biryani",
        ],
    ),
    (
        15,
        18,
        "tea time",
        "Tea time",
        ["Vada Pav", "Pani Puri", "Bhel Puri", "Sprouts Chaat", "Dabeli", "Pav Bhaji"],
    ),
    (
        18,
        23,
        "dinner",
        "Dinner time",
        [
            "Paneer Butter Masala",
            "Kadai Paneer",
            "Butter Chicken",
            "Veg Hakka Noodles",
            "Dal Makhani",
            "Rogan Josh",
        ],
    ),
)
LATE = (
    "late night",
    "Late night",
    ["Chocolate Brownie", "Gulab Jamun", "Rasmalai", "Schezwan Fried Rice", "Fruit Custard"],
)
COMFORT = [
    "Pav Bhaji",
    "Dal Makhani",
    "Millet Khichdi",
    "Medu Vada",
    "Vada Pav",
    "Veg Thali",
    "Aloo Paratha",
]
COOL_DOWN = [
    "Fruit Custard",
    "Rasmalai",
    "Quinoa Salad",
    "Paneer Tikka Salad",
    "Sprouts Chaat",
    "Gulab Jamun",
]

_weather_cache: dict[str, tuple[float, dict | None]] = {}


def daypart(hour: int) -> tuple[str, str, list[str]]:
    for start, end, name, greeting, dishes in DAYPARTS:
        if start <= hour < end:
            return name, greeting, dishes
    return LATE[0], LATE[1], LATE[2]


def describe_weather(code: int | None, temp: float | None) -> str | None:
    if code is None and temp is None:
        return None
    if code is not None and (51 <= code <= 67 or 80 <= code <= 82 or code >= 95):
        return "rainy"
    if temp is not None and temp >= 32:
        return "hot"
    if temp is not None and temp <= 18:
        return "cool"
    if code in (45, 48):
        return "foggy"
    return "pleasant"


def fetch_weather(city: str) -> dict | None:
    cached = _weather_cache.get(city)
    now = time.monotonic()
    if cached and now - cached[0] < WEATHER_TTL_SECONDS:
        return cached[1]
    centre = CITY_CENTRES.get(city)
    result: dict | None = None
    if centre:
        try:
            url = WEATHER_URL.format(lat=centre[0], lng=centre[1])
            with urllib.request.urlopen(url, timeout=WEATHER_TIMEOUT_SECONDS) as response:
                current = json.loads(response.read())["current"]
            temp = current.get("temperature_2m")
            result = {
                "temp_c": round(temp) if isinstance(temp, (int, float)) else None,
                "mood": describe_weather(current.get("weather_code"), temp),
            }
        except Exception:
            result = None
    _weather_cache[city] = (now, result)
    return result


def _wanted(part_dishes: list[str], weather: dict | None) -> tuple[list[str], str]:
    mood = weather["mood"] if weather else None
    if mood in ("rainy", "cool", "foggy"):
        return COMFORT + part_dishes, "comfort food for the weather"
    if mood == "hot":
        return COOL_DOWN + part_dishes, "something cooling for the heat"
    return part_dishes, "popular at this hour"


def _card(dish: Dish, restaurant: Restaurant) -> dict:
    return {
        "dish_id": dish.id,
        "name": dish.name,
        "price": dish.price,
        "veg_type": dish.veg_type,
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "rating": dish.rating,
    }


def build(session: Session, profile: Profile) -> dict:
    local = clock.now().astimezone(IST)
    part, greeting, part_dishes = daypart(local.hour)
    weather = fetch_weather(profile.city)
    wanted, why = _wanted(part_dishes, weather)
    rows = session.execute(
        select(Dish, Restaurant)
        .join(Restaurant, Restaurant.id == Dish.restaurant_id)
        .where(
            Restaurant.city == profile.city,
            Restaurant.is_open.is_(True),
            or_(*[Dish.name.ilike(f"{name}%") for name in wanted]),
        )
        .order_by(Dish.rating.desc(), Dish.price)
    ).all()
    priority = {name: i for i, name in enumerate(wanted)}
    picked: dict[str, dict] = {}
    for dish, restaurant in rows:
        base = dish.name.split(" (")[0]
        if base in picked or base not in priority:
            continue
        if not is_allowed(profile.diet, list(profile.allergens), dish):
            continue
        picked[base] = _card(dish, restaurant)
    ordered = sorted(picked.items(), key=lambda item: priority[item[0]])
    items = [value for _, value in ordered][:MAX_ITEMS]
    if len(items) < MAX_ITEMS:
        taken = {item["name"].split(" (")[0] for item in items}
        for dish, restaurant in session.execute(
            select(Dish, Restaurant)
            .join(Restaurant, Restaurant.id == Dish.restaurant_id)
            .where(Restaurant.city == profile.city, Restaurant.is_open.is_(True))
            .order_by(Dish.rating.desc(), Dish.price)
        ):
            base = dish.name.split(" (")[0]
            if base in taken or not is_allowed(profile.diet, list(profile.allergens), dish):
                continue
            taken.add(base)
            items.append(_card(dish, restaurant))
            if len(items) == MAX_ITEMS:
                break
        if not picked:
            why = "top rated within your rules"
    weather_text = None
    if weather and weather["mood"]:
        temp = f", {weather['temp_c']}°C" if weather["temp_c"] is not None else ""
        weather_text = f"{weather['mood']}{temp}"
    return {
        "greeting": greeting,
        "daypart": part,
        "city": profile.city,
        "hour": local.hour,
        "weather": weather_text,
        "reason": why,
        "items": items,
    }
