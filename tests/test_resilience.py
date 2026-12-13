"""Every API failing at once must still produce a ranked answer (degraded), never a crash."""
from semesterscore import fetch
from semesterscore.http import ApiError
from semesterscore.scoring.engine import make_plan, score_all
from tests.helpers import profile


def boom(*a, **k):
    raise ApiError("down")


def test_gather_survives_total_outage(monkeypatch):
    for mod, fn in [("countries", "all_countries"), ("worldbank", "price_levels"), ("worldbank", "homicide_rates"),
                    ("fx", "trends"), ("holidays", "public_holidays"), ("wikidata", "facts"), ("wikidata", "city_info"),
                    ("wikidata", "search_qid"), ("openalex", "institutions"), ("openalex", "interest_counts"),
                    ("climate", "semester_normals"), ("climate", "mean_aqi"), ("quakes", "quake_count"),
                    ("geocode", "geocode")]:
        monkeypatch.setattr(getattr(fetch, mod), fn, boom)
    prof = profile()
    world = fetch.gather(prof, shortlist=5)
    results = score_all(world, prof)
    assert world.errors and any(r.eligible for r in results)
    plan = make_plan(results, prof)
    assert plan["picks"] and all(r.degraded for r in plan["picks"])
