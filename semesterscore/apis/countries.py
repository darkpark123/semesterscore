"""Countries GraphQL API (countries.trevorblades.com): replaces REST Countries, which now needs a key."""
from functools import lru_cache

from semesterscore.http import request_json

API = "Countries GraphQL"
URL = "https://countries.trevorblades.com/graphql"
QUERY = "{ countries { code name capital currency emoji continent { name } languages { name } } }"


@lru_cache(maxsize=1)
def all_countries() -> dict[str, dict]:
    """Return {country name: {code, capital, currency, emoji, continent, languages[]}} in one call."""
    data = request_json(API, URL, method="POST", json_body={"query": QUERY})
    out = {}
    for c in data["data"]["countries"]:
        out[c["name"]] = {
            "code": c["code"], "capital": c["capital"], "emoji": c["emoji"],
            "currency": (c["currency"] or "").split(",")[0],  # "USD,USN,USS" -> "USD"
            "continent": c["continent"]["name"], "languages": [l["name"] for l in c["languages"]],
        }
    return out
