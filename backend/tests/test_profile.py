import pytest

from tests.helpers import BASE_PROFILE, bearer, signup


def _put(client, token, **overrides):
    return client.put(
        "/api/me/profile", json={**BASE_PROFILE, **overrides}, headers=bearer(token)
    )


def test_profile_update_changes_every_field(client):
    token = signup(client)["token"]
    response = _put(
        client,
        token,
        diet="jain",
        allergens=["gluten", "soy"],
        city="Mumbai",
        budget=900,
        locality="Bandra",
        address_line="12 Hill Road",
    )
    assert response.status_code == 200
    profile = response.json()["profile"]
    assert profile["diet"] == "jain"
    assert profile["allergens"] == ["gluten", "soy"]
    assert profile["city"] == "Mumbai"
    assert profile["budget"] == 900
    assert profile["locality"] == "Bandra"
    assert profile["address_line"] == "12 Hill Road"
    assert (profile["lat"], profile["lng"]) == (19.0596, 72.8295)


def test_address_defaults_to_the_city_centre(client):
    profile = signup(client, city="Pune")["user"]["profile"]
    assert (profile["lat"], profile["lng"]) == (18.5204, 73.8567)
    assert profile["locality"] is None


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("Vegetarian", "veg"),
        ("NON-VEG", "nonveg"),
        ("non veg", "nonveg"),
        ("Jain", "jain"),
        ("eggetarian", "eggetarian"),
    ],
)
def test_diet_aliases_are_normalised(client, given, expected):
    assert signup(client, diet=given)["user"]["profile"]["diet"] == expected


def test_unknown_diet_is_rejected(client):
    token = signup(client)["token"]
    assert _put(client, token, diet="carnivore").status_code == 422


def test_allergen_aliases_are_normalised_and_deduplicated(client):
    profile = signup(client, allergens=["Tree Nut", "milk", "Dairy", "prawns", "wheat"])["user"][
        "profile"
    ]
    assert profile["allergens"] == ["dairy", "gluten", "shellfish", "tree_nut"]


def test_the_word_nuts_covers_both_peanut_and_tree_nut(client):
    assert signup(client, allergens=["nuts"])["user"]["profile"]["allergens"] == [
        "peanut",
        "tree_nut",
    ]


def test_unknown_allergen_is_kept_not_dropped(client):
    assert signup(client, allergens=["Sesame Seed"])["user"]["profile"]["allergens"] == [
        "sesame_seed"
    ]


def test_profile_update_also_accepts_a_comma_separated_allergen_string(client):
    token = signup(client)["token"]
    response = _put(client, token, allergens="gluten, Dairy")
    assert response.json()["profile"]["allergens"] == ["dairy", "gluten"]


def test_city_aliases_are_normalised(client):
    assert signup(client, city="bangalore")["user"]["profile"]["city"] == "Bengaluru"


def test_unknown_city_is_rejected(client):
    token = signup(client)["token"]
    assert _put(client, token, city="Atlantis").status_code == 422


def test_locality_must_belong_to_the_city(client):
    token = signup(client)["token"]
    assert _put(client, token, locality="Bandra").status_code == 422


def test_coordinates_far_from_the_city_are_rejected(client):
    token = signup(client)["token"]
    assert _put(client, token, lat=28.6, lng=77.2).status_code == 422


def test_lat_without_lng_is_rejected(client):
    token = signup(client)["token"]
    assert _put(client, token, lat=12.95).status_code == 422


def test_budget_must_be_positive(client):
    token = signup(client)["token"]
    assert _put(client, token, budget=0).status_code == 422


def test_each_user_only_ever_sees_their_own_profile(client):
    asha = signup(client, "asha@example.com", diet="veg", city="Bengaluru")
    ravi = signup(client, "ravi@example.com", diet="nonveg", city="Chennai")
    asha_view = client.get("/api/me", headers=bearer(asha["token"])).json()
    ravi_view = client.get("/api/me", headers=bearer(ravi["token"])).json()
    assert asha_view["email"] == "asha@example.com"
    assert asha_view["profile"]["diet"] == "veg"
    assert ravi_view["email"] == "ravi@example.com"
    assert ravi_view["profile"]["city"] == "Chennai"


def test_updating_one_profile_does_not_touch_another(client):
    asha = signup(client, "asha@example.com")
    ravi = signup(client, "ravi@example.com")
    assert _put(client, asha["token"], diet="jain", budget=999).status_code == 200
    ravi_view = client.get("/api/me", headers=bearer(ravi["token"])).json()
    assert ravi_view["profile"]["diet"] == "veg"
    assert ravi_view["profile"]["budget"] == 400


def test_meta_lists_choices_for_the_signup_form(client):
    data = client.get("/api/meta").json()
    assert data["diets"] == ["veg", "jain", "eggetarian", "nonveg"]
    assert "shellfish" in data["allergens"]
    assert len(data["cities"]) == 6
    assert {"name", "lat", "lng"} <= set(data["localities"]["Pune"][0])
