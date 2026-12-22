import re
from typing import Protocol


class DishFacts(Protocol):
    name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


def diet_violation(diet: str, veg_type: str, jain_friendly: bool) -> str | None:
    if diet == "nonveg":
        return None
    if diet == "eggetarian":
        return "contains meat or fish" if veg_type == "nonveg" else None
    if diet == "veg":
        if veg_type == "nonveg":
            return "not vegetarian"
        if veg_type != "veg":
            return "contains egg, so not vegetarian"
        return None
    if diet == "jain":
        if veg_type != "veg":
            return "not vegetarian, so not Jain"
        if not jain_friendly:
            return "not Jain-friendly"
        return None
    return f"unknown diet '{diet}'"


def allergen_hits(dish: DishFacts, allergens: list[str]) -> list[str]:
    tags = {a.lower() for a in dish.allergens}
    name = dish.name.lower()
    hits: list[str] = []
    for allergen in allergens:
        keyword = allergen.lower().replace("_", " ")
        in_tags = allergen.lower() in tags
        in_name = re.search(rf"\b{re.escape(keyword)}s?\b", name) is not None
        egg_dish = allergen.lower() == "egg" and dish.veg_type == "egg"
        if in_tags or in_name or egg_dish:
            hits.append(allergen)
    return hits


def exclusion_reasons(diet: str, allergens: list[str], dish: DishFacts) -> list[str]:
    reasons: list[str] = []
    violation = diet_violation(diet, dish.veg_type, dish.jain_friendly)
    if violation:
        reasons.append(violation)
    reasons.extend(f"contains {a.replace('_', ' ')}" for a in allergen_hits(dish, allergens))
    return reasons


def is_allowed(diet: str, allergens: list[str], dish: DishFacts) -> bool:
    return not exclusion_reasons(diet, allergens, dish)
