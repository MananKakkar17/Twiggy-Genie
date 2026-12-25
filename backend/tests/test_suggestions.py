from datetime import UTC, datetime

import pytest

from app.models import Dish
from app.services import suggestions
from tests.shop import auth, token_for


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    suggestions._weather_cache.clear()
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: None)


def at_ist(fake_clock, hour: int) -> None:
    fake_clock.current = datetime(2026, 12, 25, hour, 0, tzinfo=suggestions.IST).astimezone(UTC)


def get(client, token):
    response = client.get("/api/suggestions", headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    ("hour", "daypart"),
    [
        (5, "morning"),
        (10, "morning"),
        (11, "lunch"),
        (14, "lunch"),
        (15, "tea time"),
        (17, "tea time"),
        (18, "dinner"),
        (22, "dinner"),
        (23, "late night"),
        (2, "late night"),
        (4, "late night"),
    ],
)
def test_the_daypart_follows_indian_time(hour, daypart):
    assert suggestions.daypart(hour)[0] == daypart


def test_breakfast_dishes_are_suggested_in_the_morning(client, fake_clock):
    at_ist(fake_clock, 8)
    data = get(client, token_for(client))
    assert data["daypart"] == "morning" and data["greeting"] == "Good morning"
    assert data["items"] and len(data["items"]) <= suggestions.MAX_ITEMS
    morning = set(suggestions.DAYPARTS[0][4])
    assert all(item["name"].split(" (")[0] in morning for item in data["items"])


def test_the_list_obeys_diet_and_allergens(client, fake_clock, db_session):
    at_ist(fake_clock, 19)
    token = token_for(client, diet="veg", allergens=["dairy", "gluten"])
    data = get(client, token)
    items = data["items"]
    assert len(items) == suggestions.MAX_ITEMS
    for item in items:
        dish = db_session.get(Dish, item["dish_id"])
        assert dish.veg_type == "veg"
        assert "dairy" not in dish.allergens and "gluten" not in dish.allergens


def test_each_dish_appears_once_and_comes_from_an_open_restaurant_in_the_city(
    client, fake_clock, db_session
):
    at_ist(fake_clock, 13)
    items = get(client, token_for(client, city="Mumbai"))["items"]
    bases = [i["name"].split(" (")[0] for i in items]
    assert len(bases) == len(set(bases))
    for item in items:
        dish = db_session.get(Dish, item["dish_id"])
        assert dish.restaurant.city == "Mumbai" and dish.restaurant.is_open


def test_rain_brings_comfort_food_first(client, fake_clock, monkeypatch):
    at_ist(fake_clock, 19)
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: {"temp_c": 22, "mood": "rainy"})
    data = get(client, token_for(client, diet="veg"))
    assert data["weather"] == "rainy, 22°C"
    assert data["reason"] == "comfort food for the weather"
    assert data["items"][0]["name"].split(" (")[0] in suggestions.COMFORT


def test_heat_brings_cooling_food_first(client, fake_clock, monkeypatch):
    at_ist(fake_clock, 16)
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: {"temp_c": 36, "mood": "hot"})
    data = get(client, token_for(client, diet="veg"))
    assert data["reason"] == "something cooling for the heat"
    assert data["items"][0]["name"].split(" (")[0] in suggestions.COOL_DOWN


def test_a_missing_weather_report_still_gives_suggestions(client, fake_clock):
    at_ist(fake_clock, 13)
    data = get(client, token_for(client))
    assert data["weather"] is None and data["items"]


def test_weather_words_follow_the_report():
    assert suggestions.describe_weather(63, 24) == "rainy"
    assert suggestions.describe_weather(0, 35) == "hot"
    assert suggestions.describe_weather(0, 14) == "cool"
    assert suggestions.describe_weather(45, 22) == "foggy"
    assert suggestions.describe_weather(1, 24) == "pleasant"
    assert suggestions.describe_weather(None, None) is None


def test_a_failing_weather_service_is_cached_and_never_raises(monkeypatch):
    suggestions._weather_cache.clear()
    calls = []

    def boom(*args, **kwargs):
        calls.append(1)
        raise OSError("offline")

    monkeypatch.undo()
    monkeypatch.setattr(suggestions.urllib.request, "urlopen", boom)
    assert suggestions.fetch_weather("Pune") is None
    assert suggestions.fetch_weather("Pune") is None
    assert len(calls) == 1
    assert suggestions.fetch_weather("Atlantis") is None


def test_suggestions_need_a_token(client):
    assert client.get("/api/suggestions").status_code == 401


def test_a_strict_profile_still_gets_the_best_dishes_it_may_eat(client, fake_clock, db_session):
    at_ist(fake_clock, 19)
    token = token_for(client, diet="jain", allergens=["dairy", "gluten", "soy", "tree_nut"])
    data = get(client, token)
    for item in data["items"]:
        dish = db_session.get(Dish, item["dish_id"])
        assert dish.jain_friendly and not {"dairy", "gluten", "soy", "tree_nut"} & set(
            dish.allergens
        )
    if data["items"]:
        assert data["reason"] in {"popular at this hour", "top rated within your rules"}
