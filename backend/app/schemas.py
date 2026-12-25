import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.constants import (
    CITY_CENTRES,
    LOCALITIES,
    MAX_ALLERGEN_NAME_LENGTH,
    MAX_ALLERGENS,
    MAX_DISTANCE_FROM_CITY_CENTRE_KM,
)
from app.domain.geo import haversine_km
from app.normalize import normalize_allergens, normalize_city, normalize_diet, normalize_locality

PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _as_allergen_list(value: Any) -> Any:
    if value is None:
        return []
    if isinstance(value, str):
        return value.split(",")
    return value


def _as_whole_number(value: Any) -> Any:
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            return value
    if isinstance(value, float):
        return round(value)
    return value


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1, le=100000)
    locality: str | None = None
    address_line: str | None = Field(default=None, max_length=200)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("diet")
    @classmethod
    def _diet(cls, value: str) -> str:
        return normalize_diet(value)

    @field_validator("allergens", mode="before")
    @classmethod
    def _allergens_input(cls, value: Any) -> Any:
        items = _as_allergen_list(value)
        if isinstance(items, list) and any(
            isinstance(i, str) and len(i) > MAX_ALLERGEN_NAME_LENGTH for i in items
        ):
            raise ValueError(
                f"Allergen names must be {MAX_ALLERGEN_NAME_LENGTH} characters or fewer"
            )
        return items

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, value: list[str]) -> list[str]:
        normalised = normalize_allergens(value)
        if len(normalised) > MAX_ALLERGENS:
            raise ValueError(f"At most {MAX_ALLERGENS} allergens are allowed")
        return normalised

    @field_validator("budget", mode="before")
    @classmethod
    def _budget_input(cls, value: Any) -> Any:
        return _as_whole_number(value)

    @field_validator("city")
    @classmethod
    def _city(cls, value: str) -> str:
        return normalize_city(value)

    @model_validator(mode="after")
    def _location(self) -> "ProfileIn":
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Give both lat and lng, or neither")
        if self.locality:
            self.locality = normalize_locality(self.city, self.locality)
        if self.lat is not None and self.lng is not None:
            centre_lat, centre_lng = CITY_CENTRES[self.city]
            distance = haversine_km(self.lat, self.lng, centre_lat, centre_lng)
            if distance > MAX_DISTANCE_FROM_CITY_CENTRE_KM:
                raise ValueError(f"Address is too far from the centre of {self.city}")
        return self


class EvalProfileIn(ProfileIn):
    diet: str = "veg"
    city: str = "Bengaluru"

    @model_validator(mode="before")
    @classmethod
    def _null_means_not_given(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return {key: value for key, value in data.items() if value is not None}
        return data


class SignupIn(BaseModel):
    website: str = Field(default="", max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: PersonName
    profile: ProfileIn


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    diet: str
    allergens: list[str]
    budget: int = Field(validation_alias="default_budget")
    city: str
    locality: str | None
    address_line: str | None
    lat: float
    lng: float


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    is_eval: bool
    profile: ProfileOut


class AuthOut(BaseModel):
    token: str
    expires_at: datetime
    user: UserOut


class EvalTokenOut(BaseModel):
    token: str


class LocalityOut(BaseModel):
    name: str
    lat: float
    lng: float


class MetaOut(BaseModel):
    diets: list[str]
    allergens: list[str]
    cities: list[str]
    cuisines: list[str]
    localities: dict[str, list[LocalityOut]]


def locality_catalogue() -> dict[str, list[LocalityOut]]:
    return {
        city: [LocalityOut(name=n, lat=lat, lng=lng) for n, (lat, lng) in places.items()]
        for city, places in LOCALITIES.items()
    }
