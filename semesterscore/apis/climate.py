"""Open-Meteo: semester climate normals (Archive API) and recent air quality (Air Quality API)."""
from semesterscore import config
from semesterscore.http import request_json, today

ARCHIVE_API, AIR_API = "Open-Meteo Archive", "Open-Meteo Air"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"


def semester_normals(lat: float, lng: float) -> dict[str, dict]:
    """Return {"Fall": {"temp_c", "rainy_days"}, "Spring": {...}} over the last 3 full years.

    rainy_days = average days per month with >= 1 mm of rain.
    """
    y = today().year
    d = request_json(ARCHIVE_API, ARCHIVE, {
        "latitude": round(lat, 3), "longitude": round(lng, 3), "timezone": "auto",
        "start_date": f"{y - config.CLIMATE_YEARS}-01-01", "end_date": f"{y - 1}-12-31",
        "daily": "temperature_2m_mean,precipitation_sum"})["daily"]
    out = {}
    for sem, (m0, m1) in config.SEMESTERS.items():
        idx = [i for i, t in enumerate(d["time"]) if m0 <= int(t[5:7]) <= m1]
        temps = [d["temperature_2m_mean"][i] for i in idx if d["temperature_2m_mean"][i] is not None]
        rain = [d["precipitation_sum"][i] for i in idx if d["precipitation_sum"][i] is not None]
        months = (m1 - m0 + 1) * config.CLIMATE_YEARS
        out[sem] = {"temp_c": round(sum(temps) / len(temps), 1),
                    "rainy_days": round(sum(r >= config.RAINY_DAY_MM for r in rain) / months, 1)}
    return out


def mean_aqi(lat: float, lng: float) -> float | None:
    """Average US AQI over the past 60 days (hourly values)."""
    h = request_json(AIR_API, AIR, {"latitude": round(lat, 3), "longitude": round(lng, 3), "hourly": "us_aqi",
                                     "past_days": config.AQ_PAST_DAYS, "forecast_days": 1})["hourly"]
    vals = [v for v in h["us_aqi"] if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None
