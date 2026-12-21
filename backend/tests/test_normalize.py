import pytest

from app.normalize import (
    normalize_allergens,
    normalize_city,
    normalize_diet,
    normalize_locality,
)


def test_diet_unknown_value_raises():
    with pytest.raises(ValueError):
        normalize_diet("keto")


def test_city_aliases():
    assert normalize_city("  BOMBAY ") == "Mumbai"
    assert normalize_city("new delhi") == "Delhi"


def test_blank_allergens_are_ignored():
    assert normalize_allergens(["", "  ", "soy"]) == ["soy"]


def test_locality_matching_ignores_case_and_spaces():
    assert normalize_locality("Chennai", "t nagar") == "T Nagar"
    assert normalize_locality("Delhi", "CONNAUGHT PLACE") == "Connaught Place"
