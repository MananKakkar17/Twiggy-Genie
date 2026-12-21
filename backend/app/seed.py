import json
import sys
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.domain.sanitize import sanitize_description
from app.models import Base, Dish, Restaurant

CHUNK = 500


def _load(name: str, data_path: Path) -> list[dict]:
    return json.loads((data_path / name).read_text(encoding="utf-8"))


def _restaurant_row(raw: dict) -> dict:
    safe, flagged = sanitize_description(raw["description"])
    return {
        "id": raw["id"],
        "name": raw["name"],
        "city": raw["city"],
        "cuisine": raw["cuisine"],
        "description_raw": raw["description"],
        "description": safe,
        "injection_flagged": flagged,
        "lat": raw["lat"],
        "lng": raw["lng"],
        "rating": raw["rating"],
        "open_hours": raw["open_hours"],
        "is_open": raw["is_open"],
        "price_band": raw["price_band"],
    }


def _dish_row(raw: dict) -> dict:
    return {
        "id": raw["id"],
        "restaurant_id": raw["restaurant_id"],
        "name": raw["name"],
        "veg_type": raw["veg_type"],
        "jain_friendly": raw["jain_friendly"],
        "spice_level": raw["spice_level"],
        "allergens": sorted(set(raw["allergens"])),
        "price": raw["price"],
        "prep_minutes": raw["prep_minutes"],
        "rating": raw["rating"],
    }


def _upsert(session: Session, model: type[Base], rows: list[dict]) -> None:
    columns = [c.name for c in model.__table__.columns]
    for start in range(0, len(rows), CHUNK):
        statement = insert(model).values(rows[start : start + CHUNK])
        update = {c: statement.excluded[c] for c in columns if c != "id"}
        session.execute(statement.on_conflict_do_update(index_elements=["id"], set_=update))


def seed_all(session: Session, data_path: Path | None = None) -> dict[str, int]:
    path = data_path or get_settings().data_path
    restaurants = [_restaurant_row(r) for r in _load("restaurants.json", path)]
    dishes = [_dish_row(d) for d in _load("dishes.json", path)]
    _upsert(session, Restaurant, restaurants)
    _upsert(session, Dish, dishes)
    session.commit()
    flagged = sum(1 for r in restaurants if r["injection_flagged"])
    return {"restaurants": len(restaurants), "dishes": len(dishes), "injection_flagged": flagged}


def main() -> int:
    engine = get_engine()
    if engine is None:
        print("DATABASE_URL is not set. Add it to .env first.")
        return 1
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        counts = seed_all(session)
    print(
        f"Seeded {counts['restaurants']} restaurants and {counts['dishes']} dishes "
        f"({counts['injection_flagged']} descriptions had injected instructions removed)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
