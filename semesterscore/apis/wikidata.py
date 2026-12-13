"""Wikidata: university name -> QID, then batched facts (ROR, enrollment, founding, city, coordinates).

SPARQL was swapped out: query.wikidata.org returned 429 on the second query. wbgetentities takes
50 ids per call and is far more forgiving.
"""
import re

from semesterscore import config
from semesterscore.http import ApiError, request_json

API = "Wikidata"
URL = "https://www.wikidata.org/w/api.php"
EDU = re.compile(r"universit|college|institut|school|academy|polytechn|hochschule|ecole|école", re.I)
NOT_EDU = re.compile(r"disambiguation|wikimedia|category|family name|hospital|journal", re.I)


def _call(params: dict) -> dict:
    """Wikidata reports throttling as HTTP 200 + {"error": ...}; treat that as a failure, not 'no match'."""
    data = request_json(API, URL, params)
    if "error" in data:
        raise ApiError(f"{API}: {data['error'].get('code', 'error')}")
    return data


def clean_name(name: str) -> str:
    """'(UIC Exclusive) Barnard College' -> 'Barnard College'; drop other bracketed notes too."""
    return re.sub(r"\s*\([^)]*\)\s*", " ", name).strip()


def name_variants(name: str) -> list[str]:
    """Search terms, most specific first: full cleaned name, then the part before ' - ' or ', '.

    'Maastricht University - School of Business & Economics' -> [..., 'Maastricht University']
    'University of Toronto- Mississauga campus'              -> [..., 'University of Toronto']
    """
    full = clean_name(name)
    head = re.split(r"\s*-\s+|\s+-\s*|,\s+", full)[0].strip()
    return list(dict.fromkeys([full, head]))


def search_qid(name: str) -> str | None:
    """Best educational-looking Wikidata match for a university name, or None."""
    for q in name_variants(name):
        hits = _call({"action": "wbsearchentities", "search": q, "language": "en",
                       "type": "item", "limit": 5, "format": "json"}).get("search", [])
        for h in hits:
            desc = h.get("description", "")
            if EDU.search(desc + " " + h.get("label", "")) and not NOT_EDU.search(desc):
                return h["id"]
    return None


def _claims(entity: dict, prop: str) -> list:
    """Values of a property, preferred-rank first, deprecated dropped."""
    cs = [c for c in entity.get("claims", {}).get(prop, []) if c.get("rank") != "deprecated"]
    cs.sort(key=lambda c: c.get("rank") != "preferred")
    return [c["mainsnak"]["datavalue"]["value"] for c in cs if "datavalue" in c["mainsnak"]]


def _get(qids: list[str], props: str) -> dict:
    out = {}
    for i in range(0, len(qids), config.BATCH):
        chunk = "|".join(qids[i:i + config.BATCH])
        params = {"action": "wbgetentities", "ids": chunk, "props": props, "format": "json"}
        if "sitelinks" in props:
            params["sitefilter"] = "enwiki"
        out.update(_call(params)["entities"])
    return out


def facts(qids: list[str]) -> dict[str, dict]:
    """{QID: {ror, enrollment, inception, city_qid, lat, lng, enwiki}}; missing facts are None."""
    out = {}
    for qid, e in _get(qids, "claims|sitelinks").items():
        first = lambda p: (_claims(e, p) or [None])[0]  # noqa: E731
        coord, enroll, born, city = first("P625"), first("P2196"), first("P571"), first("P131")
        out[qid] = {
            "ror": first("P6782"),
            "enrollment": int(float(enroll["amount"])) if enroll else None,
            "inception": born["time"][1:5] if born else None,
            "city_qid": city["id"] if city else None,
            "lat": coord["latitude"] if coord else None, "lng": coord["longitude"] if coord else None,
            "enwiki": e.get("sitelinks", {}).get("enwiki", {}).get("title"),
        }
    return out


def _places(qids: list[str]) -> dict[str, dict]:
    out = {}
    for qid, e in _get(qids, "claims|labels").items():
        pop, parent = _claims(e, "P1082"), _claims(e, "P131")
        out[qid] = {"name": e.get("labels", {}).get("en", {}).get("value", qid),
                    "population": int(float(pop[0]["amount"])) if pop else None,
                    "parent": parent[0]["id"] if parent else None}
    return out


def city_info(qids: list[str]) -> dict[str, dict]:
    """{place QID: {name, population}} via P1082 (preferred rank = most recent figure).

    Campuses often sit in a district with no population figure (e.g. Xihu District, Hangzhou),
    so for those we go one level up (P131) and use the parent city instead.
    """
    out = _places(qids)
    parents = sorted({v["parent"] for v in out.values() if v["population"] is None and v["parent"]})
    try:
        up = _places(parents) if parents else {}
    except ApiError:  # the parent hop is a bonus; never lose the cities we already have
        up = {}
    for v in out.values():
        pv = up.get(v["parent"] or "")
        if v["population"] is None and pv and pv["population"]:
            v.update(name=f"{v['name']}, {pv['name']}", population=pv["population"])
    return out
