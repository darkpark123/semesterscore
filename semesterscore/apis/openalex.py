"""OpenAlex: research volume per institution, matched exactly by ROR id (from Wikidata).

Keyless use shares a budget of ~1,000 calls/day per IP, so everything is batched (50 per call)
and cached. Optional env OPENALEX_MAILTO joins the polite pool.
"""
import os

from semesterscore import config
from semesterscore.http import ApiError, request_json, today

API = "OpenAlex"
BASE = "https://api.openalex.org"


def _params(**kw) -> dict:
    mail = os.environ.get("OPENALEX_MAILTO")
    return {**kw, **({"mailto": mail} if mail else {})}


def first_year() -> int:
    return today().year - (config.ACADEMIC_YEARS - 1)


def institutions(rors: list[str]) -> dict[str, dict]:
    """{ROR: {id, name, works_5y}}; works_5y sums counts_by_year for the academic window."""
    out = {}
    rors = sorted(set(rors))
    for i in range(0, len(rors), config.BATCH):
        try:  # batches fail independently: one throttled batch must not erase the rest
            data = request_json(API, f"{BASE}/institutions", _params(
                filter="ror:" + "|".join(rors[i:i + config.BATCH]), per_page=config.BATCH,
                select="id,display_name,ror,counts_by_year"))
        except ApiError:
            continue
        for r in data["results"]:
            total = sum(y["works_count"] for y in r["counts_by_year"] if y["year"] >= first_year())
            out[r["ror"].rsplit("/", 1)[-1]] = {"id": r["id"].rsplit("/", 1)[-1], "name": r["display_name"],
                                                "works_5y": total}
    return out


def keyword_query(keywords: list[str]) -> str:
    """['tissue engineering', 'biosensor'] -> '"tissue engineering" OR biosensor' (filter-safe)."""
    clean = [k.replace(",", " ").replace("|", " ").strip() for k in keywords if k.strip()]
    return " OR ".join(f'"{k}"' if " " in k else k for k in clean)


def _works_filter(ids: list[str], query: str) -> str:
    return (f"from_publication_date:{first_year()}-01-01,authorships.institutions.lineage:{'|'.join(ids)},"
            f"title_and_abstract.search:{query}")


def interest_counts(ids: list[str], keywords: list[str]) -> dict[str, dict]:
    """{OpenAlex institution id: {"n": works matching any keyword, "estimated": bool}}.

    One group_by call per 50 institutions (~5 calls for the whole candidate set). group_by also lists
    co-author institutions and stops at 200 groups. If one of ours is missing from a truncated answer,
    its true count is below the smallest group shown, so we use half of that cut-off and flag it as
    an estimate instead of spending one call per university (the keyless budget is ~1,000 calls/day).
    """
    query = keyword_query(keywords)
    if not query:
        return {}
    out: dict[str, dict] = {}
    for i in range(0, len(ids), config.BATCH):
        chunk = ids[i:i + config.BATCH]
        try:  # batches fail independently (anonymous search is sometimes throttled)
            data = request_json(API, f"{BASE}/works", _params(
                filter=_works_filter(chunk, query), group_by="authorships.institutions.lineage", per_page=200))
        except ApiError:
            continue
        groups = {g["key"].rsplit("/", 1)[-1]: g["count"] for g in data["group_by"]}
        cutoff = min(groups.values()) if len(groups) >= 200 else None
        for iid in chunk:
            if iid in groups:
                out[iid] = {"n": groups[iid], "estimated": False}
            elif cutoff is None:
                out[iid] = {"n": 0, "estimated": False}
            else:
                out[iid] = {"n": cutoff // 2, "estimated": True, "below": cutoff}
    return out
