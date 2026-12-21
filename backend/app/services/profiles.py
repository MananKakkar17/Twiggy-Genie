from app.constants import CITY_CENTRES, LOCALITIES
from app.models import Profile
from app.schemas import ProfileIn


def resolve_location(data: ProfileIn) -> tuple[float, float]:
    if data.lat is not None and data.lng is not None:
        return data.lat, data.lng
    if data.locality:
        return LOCALITIES[data.city][data.locality]
    return CITY_CENTRES[data.city]


def apply_profile(profile: Profile, data: ProfileIn) -> Profile:
    lat, lng = resolve_location(data)
    profile.diet = data.diet
    profile.allergens = list(data.allergens)
    profile.default_budget = data.budget
    profile.city = data.city
    profile.locality = data.locality
    profile.address_line = data.address_line
    profile.lat = lat
    profile.lng = lng
    return profile
