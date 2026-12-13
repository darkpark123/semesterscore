"""All network fan-out lives here. gather() turns a Profile into a World; scoring never calls APIs.

Order (cheap first, expensive only for the shortlist):
  1. partners (snapshot)            2. country data, once per country (~32): GraphQL, World Bank, FX, Nager
  3. eligibility (pure)             4. eligible universities: Wikidata facts + OpenAlex, all batched
  5. cheap ranking -> shortlist     6. campus data for the shortlist only: climate, air, quakes (parallel)
Any failure is recorded in world.errors and the affected factors degrade; nothing raises.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from semesterscore import config
from semesterscore.apis import climate, countries, fx, geocode, holidays, openalex, quakes, ror, wikidata, wikipedia, worldbank
from semesterscore.data.overrides import overrides
from semesterscore.data.partners import load_partners
from semesterscore.http import ApiError
from semesterscore.profile.schema import Profile
from semesterscore.scoring.engine import World, score_all

Progress = Callable[[str], None]


def _try(world: World, key: str, fn, *args, default=None):
    """Run one API call; on failure log it against `key` and return the default."""
    try:
        return fn(*args)
    except (ApiError, KeyError, TypeError, ValueError, IndexError) as e:
        world.errors.setdefault(key, []).append(str(e)[:120])
        return default


def country_data(world: World, names: set[str]) -> None:
    """Fill world.countries and world.kr_level with ~6 batched calls plus one Nager call per country."""
    info = _try(world, "countries", countries.all_countries, default={})
    ovr = overrides()
    for name in names:
        base = dict(info.get(name) or {})
        o = ovr.get(name, {})
        world.countries[name] = {"name": name, "code": base.get("code") or o.get("code"),
                                 "emoji": base.get("emoji", "🌐"), "currency": base.get("currency") or o.get("currency"),
                                 "languages": base.get("languages") or o.get("languages", []),
                                 "no_data": o.get("no_data", [])}
    codes = sorted({c["code"] for c in world.countries.values() if c["code"]})
    levels = _try(world, "worldbank", worldbank.price_levels, codes + ["KR"], default={})
    crime = _try(world, "worldbank", worldbank.homicide_rates, codes, default={})
    rates = _try(world, "fx", fx.trends, "KRW", [c["currency"] for c in world.countries.values() if c["currency"]],
                 default={})
    world.kr_level = levels.get("KR")
    with ThreadPoolExecutor(config.FANOUT_WORKERS) as ex:
        hol = dict(zip(codes, ex.map(lambda cc: _try(world, f"holidays {cc}", holidays.public_holidays, cc,
                                                     config.SEMESTER_YEAR), codes)))
    for c in world.countries.values():
        cc = c["code"]
        c.update(price_level=levels.get(cc), homicide=crime.get(cc), fx=rates.get(c["currency"]),
                 holidays=hol.get(cc) if cc else None)


def match_ids(world: World, slug: str) -> dict | None:
    """Live fallback for a partner missing from data/wikidata_ids.json: ROR first, then Wikidata search."""
    p = next(x for x in world.partners if x.slug == slug)
    hit = _try(world, slug, ror.match, wikidata.clean_name(p.name), world.countries.get(p.country, {}).get("code"))
    if hit:
        return {"qid": hit["qid"], "ror": hit["ror"], "via": "ror"}
    qid = _try(world, slug, wikidata.search_qid, p.name)
    return {"qid": qid, "ror": None, "via": "wikidata"} if qid else None


def university_ids(world: World, slugs: list[str]) -> None:
    """Wikidata facts (+ city population) and OpenAlex research counts for the given universities."""
    known = json.loads(config.WIKIDATA_IDS.read_text()) if config.WIKIDATA_IDS.exists() else {}
    for s in slugs:
        ids = known[s] if s in known else match_ids(world, s)
        world.unis.setdefault(s, {}).update(qid=(ids or {}).get("qid"), ror=(ids or {}).get("ror"))
    qids = sorted({world.unis[s]["qid"] for s in slugs if world.unis[s]["qid"]})
    facts = _try(world, "wikidata", wikidata.facts, qids, default={}) if qids else {}
    cities = _try(world, "wikidata", wikidata.city_info,
                  sorted({f["city_qid"] for f in facts.values() if f["city_qid"]}), default={})
    for s in slugs:
        u = world.unis[s]
        f = facts.get(u["qid"] or "")
        u["facts"] = f
        u["city"] = cities.get(f["city_qid"]) if f and f["city_qid"] else None
        u["ror"] = u["ror"] or (f or {}).get("ror")  # ROR from the matcher, else from Wikidata P6782
    rors = sorted({world.unis[s]["ror"] for s in slugs if world.unis[s]["ror"]})
    insts = _try(world, "openalex", openalex.institutions, rors, default={}) if rors else {}
    for s in slugs:
        world.unis[s]["oa"] = insts.get(world.unis[s]["ror"]) if world.unis[s]["ror"] else None
    ids = sorted({world.unis[s]["oa"]["id"] for s in slugs if world.unis[s].get("oa")})
    counts = _try(world, "openalex", openalex.interest_counts, ids, list(world.keywords), default={}) if ids else {}
    for s in slugs:
        oa = world.unis[s]["oa"]
        c = counts.get(oa["id"]) if oa and world.keywords else None
        world.unis[s]["n_interest"] = c["n"] if c else None
        world.unis[s]["n_estimated"] = c.get("below") if c and c["estimated"] else None


def unmatched(world: World) -> list[str]:
    """Partner names with no ROR/Wikidata match: shown in a 'needs review' panel."""
    return [p.name for p in world.partners if p.slug in world.unis and not world.unis[p.slug].get("ror")
            and not world.unis[p.slug].get("qid")]


def campus_coords(world: World, slug: str) -> tuple[float, float, str] | None:
    """Partner record first, then Wikidata P625, then Nominatim (1 req/s)."""
    p = next(x for x in world.partners if x.slug == slug)
    if p.lat is not None and p.lng is not None:
        return p.lat, p.lng, "Yonsei partner data"
    f = world.unis.get(slug, {}).get("facts") or {}
    if f.get("lat") is not None:
        return f["lat"], f["lng"], "Wikidata"
    hit = _try(world, slug, geocode.geocode, wikidata.clean_name(p.name), p.country)
    return (hit[0], hit[1], "Nominatim") if hit else None


def campus_data(world: World, slug: str) -> None:
    xy = campus_coords(world, slug)
    if not xy:
        world.unis.setdefault(slug, {})["campus"] = {"lat": None, "lng": None, "coord_source": None}
        return
    lat, lng, src = xy
    world.unis.setdefault(slug, {})["campus"] = {
        "lat": lat, "lng": lng, "coord_source": src,
        "normals": _try(world, slug, climate.semester_normals, lat, lng),
        "aqi": _try(world, slug, climate.mean_aqi, lat, lng),
        "quakes": _try(world, slug, quakes.quake_count, lat, lng)}


def gather(prof: Profile, live_partners: bool = False, shortlist: int = config.SHORTLIST,
           progress: Progress = lambda msg: None) -> World:
    """Fetch everything the scorer needs for this profile."""
    partners, meta = load_partners(live=live_partners)
    world = World(partners=partners, meta=meta, countries={}, kr_level=None,
                  keywords=tuple(k for k in prof.interest_keywords if k.strip()))
    progress(f"Country data for {len({p.country for p in partners})} countries")
    country_data(world, {p.country for p in partners})
    eligible = [r.partner.slug for r in score_all(world, prof) if r.eligible]
    progress(f"Wikidata + OpenAlex for {len(eligible)} eligible universities")
    university_ids(world, eligible)
    short = [r.partner.slug for r in score_all(world, prof) if r.eligible][:shortlist]
    progress(f"Campus climate, air and quakes for the top {len(short)}")
    with ThreadPoolExecutor(config.FANOUT_WORKERS) as ex:
        list(ex.map(lambda s: campus_data(world, s), short))
    return world


def wiki_card(world: World, slug: str) -> dict | None:
    """Wikipedia summary for one university (lazy: only when its card is shown)."""
    f = world.unis.get(slug, {}).get("facts") or {}
    return _try(world, slug, wikipedia.summary, f["enwiki"]) if f.get("enwiki") else None
