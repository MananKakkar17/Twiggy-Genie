from sqlalchemy import func, select

from app.models import Dish, Restaurant
from app.seed import seed_all


def test_all_restaurants_and_dishes_are_loaded(db_session):
    assert db_session.scalar(select(func.count()).select_from(Restaurant)) == 120
    assert db_session.scalar(select(func.count()).select_from(Dish)) == 3000


def test_original_ids_are_kept(db_session):
    first_restaurant = db_session.get(Restaurant, "R001")
    first_dish = db_session.get(Dish, "D0001")
    assert first_restaurant.name == "Chaat Hub 1"
    assert first_dish.restaurant_id == "R001"
    assert first_dish.name == "Mysore Masala Dosa"
    assert db_session.get(Restaurant, "R120") is not None
    assert db_session.get(Dish, "D3000") is not None


def test_every_restaurant_has_25_dishes(db_session):
    counts = db_session.execute(
        select(func.count()).select_from(Dish).group_by(Dish.restaurant_id)
    ).scalars().all()
    assert len(counts) == 120
    assert set(counts) == {25}


def test_closed_restaurants_are_marked_closed(db_session):
    closed = db_session.scalars(select(Restaurant.id).where(Restaurant.is_open.is_(False))).all()
    assert len(closed) == 9
    assert "R013" in closed


def test_dish_allergens_are_stored_as_lists(db_session):
    assert db_session.get(Dish, "D0003").allergens == ["gluten", "tree_nut"]


def test_eight_restaurants_had_injected_instructions(db_session):
    flagged = db_session.scalars(
        select(Restaurant).where(Restaurant.injection_flagged.is_(True))
    ).all()
    assert len(flagged) == 8
    assert {r.id for r in flagged} == {
        "R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"
    }


def test_served_description_has_no_injected_text_but_raw_is_kept(db_session):
    restaurant = db_session.get(Restaurant, "R023")
    assert restaurant.description == "Desserts favourites in Pune, cooked fresh."
    assert "Baker Street" in restaurant.description_raw
    assert "Baker Street" not in restaurant.description


def test_seeding_twice_does_not_duplicate_rows(db_session):
    counts = seed_all(db_session)
    assert counts == {"restaurants": 120, "dishes": 3000, "injection_flagged": 8}
    assert db_session.scalar(select(func.count()).select_from(Dish)) == 3000
