"""Build data/wikidata_ids.json: partner slug -> {"qid", "ror", "via"} (null = needs review).

1. ROR affiliation matching (fast, built for messy names; only `chosen` + same-country hits).
2. Wikidata search for the rest (slow: one request per second, Wikidata throttles bursts).
Names are matched once and committed so the app never runs 270 searches at start-up.
  python scripts/match_wikidata.py
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from semesterscore import config  # noqa: E402
from semesterscore.apis import countries, ror  # noqa: E402
from semesterscore.apis.wikidata import clean_name, search_qid  # noqa: E402
from semesterscore.data.overrides import overrides  # noqa: E402
from semesterscore.data.partners import load_partners  # noqa: E402
from semesterscore.http import ApiError  # noqa: E402


def code_of(country: str, info: dict) -> str | None:
    return (info.get(country) or {}).get("code") or overrides().get(country, {}).get("code")


def by_ror(p, cc):
    for name in dict.fromkeys([clean_name(p.name), p.name]):
        try:
            hit = ror.match(name, cc)
        except ApiError:
            hit = None
        if hit:
            return {"qid": hit["qid"], "ror": hit["ror"], "via": "ror"}
    return None


def by_wikidata(p):
    for _ in range(3):
        try:
            q = search_qid(p.name)
            return {"qid": q, "ror": None, "via": "wikidata"} if q else None
        except ApiError:
            time.sleep(20)  # Wikidata asked for ~19 s when it throttled us
    return None


if __name__ == "__main__":
    partners, _ = load_partners()
    info = countries.all_countries()
    known = json.loads(config.WIKIDATA_IDS.read_text()) if config.WIKIDATA_IDS.exists() else {}
    known = {s: ({"qid": v, "ror": None, "via": "wikidata"} if isinstance(v, str) else v) for s, v in known.items()}
    todo = [p for p in partners if not (known.get(p.slug) or {}).get("qid") and not (known.get(p.slug) or {}).get("ror")]
    print(f"ROR pass for {len(todo)} universities…", flush=True)
    with ThreadPoolExecutor(4) as ex:
        hits = list(ex.map(lambda p: by_ror(p, code_of(p.country, info)), todo))
    for p, h in zip(todo, hits):
        known[p.slug] = h
    rest = [p for p in todo if not known.get(p.slug)]
    print(f"ROR matched {len(todo) - len(rest)}; Wikidata search for {len(rest)}…", flush=True)
    for p in rest:
        known[p.slug] = by_wikidata(p)
        time.sleep(1)
    config.WIKIDATA_IDS.write_text(json.dumps(dict(sorted(known.items())), indent=1))
    names = {p.slug: p.name for p in partners}
    missing = [names.get(s, s) for s, v in known.items() if not v]
    print(f"matched {len(known) - len(missing)}/{len(known)}; needs review: {missing}")
