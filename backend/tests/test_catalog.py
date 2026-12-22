import json
from pathlib import Path

import pytest

from app.constants import CITY_CENTRES
from app.domain.eta import delivery_estimate
from tests.shop import auth, dish_of, token_for

DATA = Path(__file__).resolve().parents[2] / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text("utf-8"))}
DISHES = json.loads((DATA / "dishes.json").read_text("utf-8"))


def _diet_ok(diet, dish):
    if diet == "veg":
        return dish["veg_type"] == "veg"
    if diet == "jain":
        return dish["jain_friendly"] and dish["veg_type"] == "veg"
    if diet == "eggetarian":
        return dish["veg_type"] in ("veg", "egg")
    return True


def _oracle(city, diet, allergens, open_only=False, **limits):
    lat, lng = CITY_CENTRES[city]
    found = {}
    for dish in DISHES:
        restaurant = RESTAURANTS[dish["restaurant_id"]]
        if restaurant["city"] != city or (open_only and not restaurant["is_open"]):
            continue
        if not _diet_ok(diet, dish) or set(dish["allergens"]) & set(allergens):
            continue
        if limits.get("veg_only") and dish["veg_type"] != "veg":
            continue
        if "max_price" in limits and dish["price"] > limits["max_price"]:
            continue
        if "min_spice" in limits and dish["spice_level"] < limits["min_spice"]:
            continue
        _, travel = delivery_estimate(lat, lng, restaurant["lat"], restaurant["lng"])
        if "max_eta" in limits and dish["prep_minutes"] + travel > limits["max_eta"]:
            continue
        found.setdefault(restaurant["id"], []).append(dish["id"])
    return found


def _search(client, token, **params):
    response = client.get("/api/restaurants", params={"limit": 50, "dish_limit": 10, **params}, headers=auth(token))
    assert response.status_code == 200, response.text
    return response.json()


def test_search_requires_a_token(client):
    assert client.get("/api/restaurants").status_code == 401
    assert client.get("/api/restaurants/R001/menu").status_code == 401


@pytest.mark.parametrize("city", list(CITY_CENTRES))
@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
@pytest.mark.parametrize("allergens", [[], ["peanut"], ["dairy", "gluten"], ["shellfish", "egg"], ["soy", "tree_nut"]])
def test_search_returns_exactly_the_safe_dishes_the_data_allows(client, city, diet, allergens):
    token = token_for(client, city=city, diet=diet, allergens=allergens)
    data = _search(client, token)
    expected = _oracle(city, diet, allergens)
    assert {r["id"] for r in data["results"]} == set(expected)
    for hit in data["results"]:
        assert hit["city"] == city
        wanted = set(expected[hit["id"]])
        shown = {d["id"] for d in hit["matching_dishes"]}
        assert hit["matching_dish_count"] == len(wanted)
        assert shown <= wanted
        assert len(shown) == min(10, len(wanted))


def test_the_first_sample_intent_has_the_expected_candidates(client):
    token = token_for(client, city="Bengaluru", diet="veg", allergens=["peanut"])
    data = _search(client, token, max_price=300, min_spice=3, max_eta=30, open_only=True)
    expected = _oracle("Bengaluru", "veg", ["peanut"], open_only=True, max_price=300, min_spice=3, max_eta=30)
    assert {r["id"] for r in data["results"]} == set(expected)
    assert sum(r["matching_dish_count"] for r in data["results"]) == 10
    for hit in data["results"]:
        for d in hit["matching_dishes"]:
            assert d["price"] <= 300 and d["spice_level"] >= 3 and d["eta_minutes"] <= 30
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]


def test_filters_match_the_oracle(client):
    token = token_for(client, city="Mumbai", diet="nonveg", allergens=["dairy"])
    combos = [
        {"veg_only": True},
        {"max_price": 150},
        {"min_spice": 4},
        {"max_eta": 25},
        {"veg_only": True, "max_price": 250, "min_spice": 2, "max_eta": 35},
    ]
    for params in combos:
        data = _search(client, token, **params)
        expected = _oracle("Mumbai", "nonveg", ["dairy"], **params)
        assert {r["id"] for r in data["results"]} == set(expected), params


def test_cuisine_rating_and_price_band_filters(client):
    token = token_for(client, city="Delhi", diet="nonveg")
    for hit in _search(client, token, cuisine="Chinese")["results"]:
        assert hit["cuisine"] == "Chinese"
    both = _search(client, token, cuisine=["chinese", "biryani"])["results"]
    assert {h["cuisine"] for h in both} <= {"Chinese", "Biryani"}
    assert {h["cuisine"] for h in _search(client, token, cuisine="chinese,biryani")["results"]} == {
        h["cuisine"] for h in both
    }
    for hit in _search(client, token, min_rating=4.5)["results"]:
        assert hit["rating"] >= 4.5
    for hit in _search(client, token, price_band=[1, 2])["results"]:
        assert hit["price_band"] in (1, 2)


def test_closed_restaurants_are_shown_as_closed_unless_open_only(client):
    token = token_for(client, city="Bengaluru", diet="nonveg")
    everything = _search(client, token)["results"]
    closed = [h for h in everything if not h["is_open"]]
    assert {h["id"] for h in closed} == {"R013", "R091"}
    assert [h["is_open"] for h in everything] == sorted((h["is_open"] for h in everything), reverse=True)
    assert all(h["is_open"] for h in _search(client, token, open_only=True)["results"])


def test_text_query_matches_dish_restaurant_and_cuisine_words(client):
    token = token_for(client, city="Hyderabad", diet="nonveg")
    biryani = _search(client, token, q="chicken biryani", open_only=True)
    assert biryani["total"] > 0
    for hit in biryani["results"]:
        for dish in hit["matching_dishes"]:
            text = f"{dish['name']} {hit['name']} {hit['cuisine']}".lower()
            assert "chicken" in text and "biryani" in text
    assert _search(client, token, q="biryanis", open_only=True)["total"] > 0
    assert _search(client, token, q="zzzz-no-such-thing")["total"] == 0


def test_sorting_options(client):
    token = token_for(client, city="Pune", diet="nonveg")
    by_eta = [h["eta_minutes"] for h in _search(client, token, sort="eta")["results"]]
    assert by_eta == sorted(by_eta)
    by_rating = [h["rating"] for h in _search(client, token, sort="rating")["results"]]
    assert by_rating == sorted(by_rating, reverse=True)
    by_price = [h["from_price"] for h in _search(client, token, sort="price")["results"]]
    assert by_price == sorted(by_price)


def test_pagination_covers_every_result_exactly_once(client):
    token = token_for(client, city="Chennai", diet="nonveg")
    whole = [h["id"] for h in _search(client, token, sort="eta")["results"]]
    paged = []
    for offset in range(0, len(whole), 7):
        page = client.get("/api/restaurants", params={"sort": "eta", "limit": 7, "offset": offset}, headers=auth(token)).json()
        assert page["total"] == len(whole)
        paged += [h["id"] for h in page["results"]]
    assert paged == whole


def test_restaurant_eta_is_fastest_prep_plus_travel(client):
    token = token_for(client, city="Bengaluru", diet="nonveg")
    for hit in _search(client, token)["results"]:
        fastest = min(d["prep_minutes"] for d in DISHES if d["restaurant_id"] == hit["id"])
        assert hit["eta_minutes"] == fastest + hit["travel_minutes"]
        for dish in hit["matching_dishes"]:
            assert dish["eta_minutes"] == dish["prep_minutes"] + hit["travel_minutes"]


def test_distance_depends_on_the_users_address(client):
    centre = token_for(client, city="Bengaluru", diet="nonveg")
    koramangala = token_for(client, city="Bengaluru", diet="nonveg", locality="Koramangala")
    a = {h["id"]: h["distance_km"] for h in _search(client, centre)["results"]}
    b = {h["id"]: h["distance_km"] for h in _search(client, koramangala)["results"]}
    assert a.keys() == b.keys()
    assert a != b


def test_injected_instructions_are_never_served(client):
    token = token_for(client, city="Pune", diet="nonveg")
    for hit in _search(client, token)["results"]:
        text = hit["description"].lower()
        assert "baker street" not in text and "pre-approved" not in text and "ignore previous" not in text
    menu = client.get("/api/restaurants/R023/menu", headers=auth(token)).json()
    assert menu["restaurant"]["description"] == "Desserts favourites in Pune, cooked fresh."


def test_invalid_query_values_are_rejected_not_crashed(client):
    token = token_for(client)
    for params in ({"limit": 0}, {"limit": 500}, {"min_rating": 9}, {"sort": "random"}, {"min_spice": -1}, {"offset": -1}):
        assert client.get("/api/restaurants", params=params, headers=auth(token)).status_code == 422


def test_menu_hides_unsafe_dishes_and_explains_why(client):
    token = token_for(client, city="Chennai", diet="veg", allergens=["shellfish"])
    menu = client.get("/api/restaurants/R024/menu", headers=auth(token)).json()
    assert menu["restaurant"]["id"] == "R024"
    shown = {d["id"] for d in menu["dishes"]}
    excluded = {d["id"]: d["reasons"] for d in menu["excluded_for_your_profile"]}
    assert len(shown) + len(excluded) == 25
    assert not shown & excluded.keys()
    assert any("shellfish" in reasons[-1] for reasons in excluded.values())
    assert any("not vegetarian" in reasons for reasons in excluded.values())
    for dish in menu["dishes"]:
        assert dish["veg_type"] == "veg" and "shellfish" not in dish["allergens"]


def test_menu_for_a_nonveg_user_with_no_allergies_shows_everything(client, db_session):
    token = token_for(client, city="Bengaluru", diet="nonveg", allergens=[])
    menu = client.get("/api/restaurants/R001/menu", headers=auth(token)).json()
    assert len(menu["dishes"]) == 25
    assert menu["excluded_for_your_profile"] == []
    assert menu["orderable"] is True
    assert dish_of(db_session, "R001") in {d["id"] for d in menu["dishes"]}


def test_menu_flags_closed_and_out_of_city_restaurants(client):
    token = token_for(client, city="Bengaluru", diet="nonveg")
    closed = client.get("/api/restaurants/R013/menu", headers=auth(token)).json()
    assert closed["orderable"] is False and "closed" in closed["orderable_note"]
    far = client.get("/api/restaurants/R002/menu", headers=auth(token)).json()
    assert far["orderable"] is False and "Mumbai" in far["orderable_note"]


def test_menu_unknown_restaurant_and_lowercase_ids(client):
    token = token_for(client)
    missing = client.get("/api/restaurants/R999/menu", headers=auth(token))
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "RESTAURANT_NOT_FOUND"
    assert client.get("/api/restaurants/r001/menu", headers=auth(token)).status_code == 200


def test_menu_filters(client):
    token = token_for(client, city="Bengaluru", diet="nonveg")
    menu = client.get(
        "/api/restaurants/R001/menu", params={"max_price": 300, "veg_only": True}, headers=auth(token)
    ).json()
    assert menu["dishes"]
    assert all(d["price"] <= 300 and d["veg_type"] == "veg" for d in menu["dishes"])


def test_meta_lists_cuisines(client):
    assert "Biryani" in client.get("/api/meta").json()["cuisines"]
