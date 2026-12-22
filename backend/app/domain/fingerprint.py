import hashlib
import json
from collections.abc import Iterable


def cart_fingerprint(
    restaurant_id: str,
    lines: Iterable[tuple[str, int, int]],
    delivery_lat: float,
    delivery_lng: float,
    total: int,
) -> str:
    payload = {
        "restaurant": restaurant_id,
        "lines": sorted([dish_id, quantity, unit_price] for dish_id, quantity, unit_price in lines),
        "lat": round(delivery_lat, 5),
        "lng": round(delivery_lng, 5),
        "total": total,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
