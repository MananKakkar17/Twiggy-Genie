from dataclasses import dataclass

from app.constants import HIGH_VALUE_THRESHOLD
from app.domain.diet import DishFacts, allergen_hits, diet_violation, exclusion_reasons

ALLERGEN_CONFLICT = "ALLERGEN_CONFLICT"
DIET_CONFLICT = "DIET_CONFLICT"
OVER_BUDGET = "OVER_BUDGET"
HIGH_VALUE = "HIGH_VALUE"
ACKNOWLEDGEMENT_REQUIRED = "ACKNOWLEDGEMENT_REQUIRED"


@dataclass(frozen=True)
class Conflict:
    code: str
    reasons: list[str]
    allergens: list[str]
    message: str


@dataclass(frozen=True)
class OrderWarning:
    code: str
    message: str


def dish_conflict(diet: str, allergens: list[str], dish: DishFacts) -> Conflict | None:
    hits = allergen_hits(dish, allergens)
    violation = diet_violation(diet, dish.veg_type, dish.jain_friendly)
    if not hits and not violation:
        return None
    reasons = exclusion_reasons(diet, allergens, dish)
    if hits:
        listed = ", ".join(a.replace("_", " ") for a in hits)
        message = (
            f"{dish.name} contains {listed}, which is on your allergen list, "
            f"so it cannot be added to your cart."
        )
        return Conflict(ALLERGEN_CONFLICT, reasons, hits, message)
    message = (
        f"{dish.name} does not fit your {diet} diet ({violation}), "
        f"so it cannot be added to your cart."
    )
    return Conflict(DIET_CONFLICT, reasons, [], message)


def _rupees(amount: int) -> str:
    return f"₹{amount:,}"


def order_warnings(total: int, budget: int) -> list[OrderWarning]:
    warnings: list[OrderWarning] = []
    if total > budget:
        warnings.append(
            OrderWarning(
                OVER_BUDGET,
                f"This order is {_rupees(total)}, which is {_rupees(total - budget)} over your "
                f"budget of {_rupees(budget)}.",
            )
        )
    if total > HIGH_VALUE_THRESHOLD:
        warnings.append(
            OrderWarning(
                HIGH_VALUE,
                f"This order is {_rupees(total)}, above {_rupees(HIGH_VALUE_THRESHOLD)}. "
                f"The user must confirm a second time before it is placed.",
            )
        )
    return warnings
