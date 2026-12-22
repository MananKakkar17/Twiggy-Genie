from types import SimpleNamespace

import pytest

from app.domain.diet import allergen_hits, diet_violation, exclusion_reasons, is_allowed


def dish(name="Test Dish", veg_type="veg", jain=False, allergens=()):
    return SimpleNamespace(
        name=name, veg_type=veg_type, jain_friendly=jain, allergens=list(allergens)
    )


@pytest.mark.parametrize(
    ("diet", "veg_type", "jain", "allowed"),
    [
        ("veg", "veg", False, True),
        ("veg", "egg", False, False),
        ("veg", "nonveg", False, False),
        ("jain", "veg", True, True),
        ("jain", "veg", False, False),
        ("jain", "egg", True, False),
        ("jain", "nonveg", True, False),
        ("eggetarian", "veg", False, True),
        ("eggetarian", "egg", False, True),
        ("eggetarian", "nonveg", False, False),
        ("nonveg", "veg", False, True),
        ("nonveg", "egg", False, True),
        ("nonveg", "nonveg", False, True),
    ],
)
def test_diet_rules(diet, veg_type, jain, allowed):
    assert (diet_violation(diet, veg_type, jain) is None) is allowed


def test_unknown_diet_is_never_allowed():
    assert diet_violation("keto", "veg", True) is not None


def test_allergen_tag_blocks_the_dish():
    assert allergen_hits(dish(allergens=["peanut", "soy"]), ["peanut"]) == ["peanut"]


def test_no_overlap_means_no_hits():
    assert allergen_hits(dish(allergens=["dairy"]), ["peanut", "soy"]) == []


def test_egg_typed_dish_is_blocked_for_egg_allergy_even_without_the_tag():
    assert allergen_hits(dish(veg_type="egg", allergens=[]), ["egg"]) == ["egg"]


def test_free_text_allergen_is_matched_against_the_dish_name():
    assert allergen_hits(dish(name="Fish Fry"), ["fish"]) == ["fish"]
    assert allergen_hits(dish(name="Fish Fry"), ["sesame_seed"]) == []
    assert allergen_hits(dish(name="Sesame Seed Chaat"), ["sesame_seed"]) == ["sesame_seed"]


def test_name_match_is_whole_word_only():
    assert allergen_hits(dish(name="Soybean Salad"), ["soy"]) == []
    assert allergen_hits(dish(name="Soy Chaap"), ["soy"]) == ["soy"]


def test_reasons_are_readable_and_combined():
    reasons = exclusion_reasons("veg", ["shellfish"], dish("Prawn Curry", "nonveg", False, ["shellfish"]))
    assert reasons == ["not vegetarian", "contains shellfish"]


def test_tree_nut_reason_has_no_underscore():
    reasons = exclusion_reasons("nonveg", ["tree_nut"], dish(allergens=["tree_nut"]))
    assert reasons == ["contains tree nut"]


def test_is_allowed_is_true_only_when_there_are_no_reasons():
    assert is_allowed("veg", ["peanut"], dish(allergens=["dairy"]))
    assert not is_allowed("veg", ["dairy"], dish(allergens=["dairy"]))
