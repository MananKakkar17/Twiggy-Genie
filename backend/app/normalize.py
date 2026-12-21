import re

from app.constants import (
    ALLERGEN_ALIASES,
    CITIES,
    CITY_ALIASES,
    DIET_ALIASES,
    DIETS,
    LOCALITIES,
)


def _squash(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def normalize_diet(value: str) -> str:
    diet = DIET_ALIASES.get(_squash(value))
    if diet is None:
        raise ValueError(f"Unknown diet '{value}'. Use one of: {', '.join(DIETS)}")
    return diet


def normalize_city(value: str) -> str:
    city = CITY_ALIASES.get(_squash(value))
    if city is None:
        raise ValueError(f"Unknown city '{value}'. Use one of: {', '.join(CITIES)}")
    return city


def normalize_allergens(values: list[str]) -> list[str]:
    result: set[str] = set()
    for value in values:
        cleaned = value.strip()
        if not cleaned:
            continue
        mapped = ALLERGEN_ALIASES.get(_squash(cleaned))
        if mapped is not None:
            result.update(mapped)
        else:
            result.add(re.sub(r"\s+", "_", cleaned.lower()))
    return sorted(result)


def normalize_locality(city: str, value: str) -> str:
    for name in LOCALITIES[city]:
        if _squash(name) == _squash(value):
            return name
    choices = ", ".join(LOCALITIES[city])
    raise ValueError(f"Unknown locality '{value}' for {city}. Use one of: {choices}")
