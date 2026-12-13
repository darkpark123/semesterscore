"""Lifestyle pillar factors. Campus-level: climate, city size, air, seismic. Country-level: language, safety, breaks."""
import math
from datetime import date, timedelta

from semesterscore import config
from semesterscore.profile.schema import Profile
from semesterscore.scoring.common import Factor, clamp

NO_DATA = "No data; neutral score."


def climate_factor(normals: dict | None, semester: str, ideal: float) -> Factor:
    """Distance from your ideal temperature (7 points per degree) minus extra rainy days."""
    if not normals:
        return Factor("climate", "Climate fit", None, "No climate data for this campus.", "Open-Meteo Archive")
    n = normals[semester]
    off = abs(n["temp_c"] - ideal)
    rain_pen = max(0.0, n["rainy_days"] - config.RAIN_FREE_DAYS) * config.RAIN_PENALTY_PER_DAY
    score = clamp(100 - off * config.TEMP_PENALTY_PER_C - rain_pen)
    return Factor("climate", "Climate fit", round(score, 1),
                  f"{semester} averages {n['temp_c']} °C ({off:.1f}° from your ideal {ideal:g} °C) "
                  f"with {n['rainy_days']} rainy days a month.", "Open-Meteo Archive", n)


def city_band(pop: int) -> int:
    small, big = config.CITY_BANDS
    return 0 if pop < small else 2 if pop >= big else 1


def city_factor(city: dict | None, wanted: str) -> Factor:
    """Wikidata city population vs your small / medium / big preference."""
    if not city or not city.get("population"):
        return Factor("city", "City size fit", None, "No population data for the campus city.", "Wikidata")
    names = ["small", "medium", "big"]
    band = city_band(city["population"])
    score = config.CITY_FIT[abs(band - names.index(wanted))]
    return Factor("city", "City size fit", score,
                  f"{city['name']} has {city['population']:,} people ({names[band]}); you prefer {wanted}.",
                  "Wikidata", city["population"])


def language_factor(languages: list[str], ok: list[str]) -> Factor:
    """Daily-life language (a proxy: classes may still be in English)."""
    match = {l.lower() for l in languages} & {l.lower() for l in ok}
    if not languages:
        return Factor("language", "Language fit", config.NEUTRAL, f"Languages unknown; {NO_DATA}", "Countries GraphQL")
    score = 100 if match else config.LANG_MISMATCH
    reason = (f"Daily life in {', '.join(languages)}: you're comfortable." if match else
              f"Daily life in {', '.join(languages)}, none of your languages (classes can still be in English).")
    return Factor("language", "Language fit", score, reason, "Countries GraphQL", languages)


def homicide_factor(rate: tuple[float, str] | None) -> Factor:
    if not rate:
        return Factor("safety", "Safety (crime)", config.NEUTRAL, f"No World Bank homicide data; {NO_DATA}", "World Bank")
    score = clamp(100 - rate[0] * config.HOMICIDE_PENALTY)
    return Factor("safety", "Safety (crime)", round(score, 1),
                  f"{rate[0]:.2f} intentional homicides per 100k people ({rate[1]}).", "World Bank", round(rate[0], 3))


def seismic_factor(count: int | None) -> Factor:
    """Log scale so 'a few' and 'a hundred' quakes both register: 0 -> 100, 10 -> 74, 100 -> 50."""
    if count is None:
        return Factor("seismic", "Seismic calm", None, "No earthquake data for this campus.", "USGS")
    score = clamp(100 - config.QUAKE_LOG_PENALTY * math.log10(1 + count))
    return Factor("seismic", "Seismic calm", round(score, 1),
                  f"{count} quakes of M{config.QUAKE_MIN_MAG}+ within {config.QUAKE_RADIUS_KM} km in "
                  f"{config.QUAKE_YEARS} years.", "USGS", count)


def air_factor(aqi: float | None) -> Factor:
    if aqi is None:
        return Factor("air", "Air quality", None, "No air-quality data for this campus.", "Open-Meteo Air")
    score = clamp(100 * (config.AQI_ZERO - aqi) / (config.AQI_ZERO - config.AQI_GOOD))
    return Factor("air", "Air quality", round(score, 1),
                  f"Average US AQI {aqi:.0f} over the last {config.AQ_PAST_DAYS} days (50 or less is good).",
                  "Open-Meteo Air", aqi)


def long_weekends(holidays: list[dict], start: date, end: date) -> list[str]:
    """Distinct long weekends in [start, end] created by public holidays.

    Fri or Mon holiday -> 3-day weekend; Thu or Tue holiday -> 4-day weekend if you bridge one day.
    Each weekend is identified by its Saturday, so two holidays in the same weekend count once.
    """
    shift = {4: 1, 0: -2, 3: 2, 1: -3}  # weekday -> days to that weekend's Saturday
    saturdays = set()
    for h in holidays:
        d = date.fromisoformat(h["date"])
        if start <= d <= end and d.weekday() in shift:
            saturdays.add(d + timedelta(days=shift[d.weekday()]))
    return sorted(s.isoformat() for s in saturdays)


def semester_dates(semester: str, year: int = config.SEMESTER_YEAR) -> tuple[date, date]:
    m0, m1 = config.SEMESTERS[semester]
    last = date(year + (m1 == 12), m1 % 12 + 1, 1) - timedelta(days=1)
    return date(year, m0, 1), last


def breaks_factor(holidays: list[dict] | None, semester: str) -> Factor:
    if holidays is None:
        return Factor("breaks", "Break opportunities", config.NEUTRAL,
                      f"Nager.Date has no holiday data for this country; {NO_DATA}", "Nager.Date")
    start, end = semester_dates(semester)
    lw = long_weekends(holidays, start, end)
    score = clamp(config.BREAKS_BASE + config.BREAKS_PER_LONG_WEEKEND * len(lw))
    return Factor("breaks", "Break opportunities", score,
                  f"{len(lw)} holiday long weekend{'s' if len(lw) != 1 else ''} in {semester} {config.SEMESTER_YEAR}.",
                  "Nager.Date", lw)


def weights(prof: Profile) -> dict[str, float]:
    """Your 1-5 sliders weight safety and breaks; the other factors weigh 3 (the slider midpoint), city 2, air 2."""
    pref = prof.preferences
    return {"climate": 3, "city": 2, "air": 2, "seismic": pref.safety_importance, "language": 3,
            "safety": pref.safety_importance, "breaks": pref.travel_appetite}
