from fastapi import APIRouter

from app.constants import CITIES, DIETS, KNOWN_ALLERGENS
from app.schemas import MetaOut, locality_catalogue

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/meta", response_model=MetaOut)
def meta() -> MetaOut:
    return MetaOut(
        diets=list(DIETS),
        allergens=list(KNOWN_ALLERGENS),
        cities=list(CITIES),
        localities=locality_catalogue(),
    )
