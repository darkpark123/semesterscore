"""USGS earthquake catalog: count of M4.5+ events near a campus (count endpoint, no event list)."""
from datetime import date

from semesterscore import config
from semesterscore.http import request_json, today

API = "USGS"
URL = "https://earthquake.usgs.gov/fdsnws/event/1/count"


def quake_count(lat: float, lng: float) -> int:
    """M4.5+ earthquakes within 100 km in the last 5 years."""
    t = today()
    start = date(t.year - config.QUAKE_YEARS, t.month, 1).isoformat()  # month start keeps the cache key stable
    data = request_json(API, URL, {"format": "geojson", "latitude": round(lat, 3), "longitude": round(lng, 3),
                                   "maxradiuskm": config.QUAKE_RADIUS_KM, "minmagnitude": config.QUAKE_MIN_MAG,
                                   "starttime": start})
    return int(data["count"])
