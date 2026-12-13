"""Nager.Date public holidays. Unsupported countries (TW, TH, MY ...) return None, not an error."""
from semesterscore.http import request_json

API = "Nager.Date"
URL = "https://date.nager.at/api/v3/PublicHolidays/{year}/{cc}"


def public_holidays(cc: str, year: int) -> list[dict] | None:
    """Return [{"date": "2027-04-29", "name": ...}] of nationwide holidays, or None if unsupported."""
    data = request_json(API, URL.format(year=year, cc=cc), empty_ok=True)
    if not data:
        return None
    return [{"date": h["date"], "name": h["name"]} for h in data if h.get("global", True)]
