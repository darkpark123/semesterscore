"""Nominatim (OpenStreetMap): fallback geocoding for campuses with no coordinates anywhere else."""
import threading
import time

from semesterscore import config
from semesterscore.http import ApiError, request_json

API = "Nominatim"
URL = "https://nominatim.openstreetmap.org/search"
_lock = threading.Lock()
_last = [0.0]


def geocode(name: str, country: str = "") -> tuple[float, float]:
    """Return (lat, lng). At most 1 request/second across all threads (Nominatim policy)."""
    with _lock:
        wait = config.NOMINATIM_GAP_S - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()
        hits = request_json(API, URL, {"q": f"{name}, {country}".strip(", "), "format": "jsonv2", "limit": 1})
    if not hits:
        raise ApiError(f"{API}: no match for '{name}'")
    return float(hits[0]["lat"]), float(hits[0]["lon"])
