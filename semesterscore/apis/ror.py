"""ROR (Research Organization Registry): match messy university names to a ROR id + Wikidata QID.

The affiliation endpoint is built for names like 'Maastricht University - School of Business'.
We accept a match only if ROR marks it `chosen` AND its country agrees, because unchosen top hits
can be a different university (e.g. 'Vrije University Amsterdam' -> University of Amsterdam).
"""
from semesterscore.http import request_json

API = "ROR"
URL = "https://api.ror.org/v2/organizations"


def match(name: str, country_code: str | None) -> dict | None:
    """Return {"ror", "qid", "name"} for a confident match, else None."""
    items = request_json(API, URL, {"affiliation": name}).get("items", [])
    for it in items:
        org = it["organization"]
        cc = (org.get("locations") or [{}])[0].get("geonames_details", {}).get("country_code")
        if it.get("chosen") and (not country_code or cc == country_code):
            wd = [x.get("preferred") or x["all"][0] for x in org.get("external_ids", []) if x["type"] == "wikidata"]
            label = next((n["value"] for n in org["names"] if "ror_display" in n["types"]), name)
            return {"ror": org["id"].rsplit("/", 1)[-1], "qid": wd[0] if wd else None, "name": label}
    return None
