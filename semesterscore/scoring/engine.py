"""Pure scoring: World (fetched data) + Profile -> ranked results and an application plan.

Nothing here touches the network, so sliders recompute instantly.
"""
from dataclasses import dataclass, field

from semesterscore import config
from semesterscore.data.partners import Partner
from semesterscore.profile.schema import Profile
from semesterscore.scoring import lifestyle as ls
from semesterscore.scoring.academics import academic_factors
from semesterscore.scoring.budget import budget_factor
from semesterscore.scoring.common import Factor, combine
from semesterscore.scoring.eligibility import check, profile_blockers
from semesterscore.scoring.placement import competitiveness, placement

PILLARS = ("budget", "academics", "lifestyle")
PILLAR_LABEL = {"budget": "Budget", "academics": "Academics", "lifestyle": "Lifestyle"}


@dataclass
class World:
    """Everything fetched from the APIs. Missing pieces are simply absent."""
    partners: list[Partner]
    meta: dict
    countries: dict[str, dict]                 # name -> code, emoji, currency, languages, price_level, homicide, fx, holidays
    kr_level: tuple[float, str] | None
    unis: dict[str, dict] = field(default_factory=dict)  # slug -> qid, facts, city, oa, n_interest, campus
    keywords: tuple[str, ...] = ()
    errors: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class Pillar:
    score: float | None
    factors: list[Factor]


@dataclass
class Result:
    partner: Partner
    country: dict
    reasons: list[str]
    warnings: list[str]
    pillars: dict[str, Pillar]
    final: float | None
    est_cost: float | None
    comp: dict
    campus_loaded: bool

    @property
    def eligible(self) -> bool:
        return not self.reasons

    @property
    def degraded(self) -> bool:
        return any(f.score is None or "neutral" in f.reason for p in self.pillars.values() for f in p.factors)

    def factor(self, key: str) -> Factor | None:
        return next((f for p in self.pillars.values() for f in p.factors if f.key == key), None)


def country_factors(c: dict, prof: Profile, semester: str) -> list[Factor]:
    return [ls.language_factor(c.get("languages", []), prof.preferences.languages_ok),
            ls.homicide_factor(c.get("homicide")), ls.breaks_factor(c.get("holidays"), semester)]


def campus_factors(u: dict, prof: Profile, semester: str) -> list[Factor]:
    campus = u.get("campus") or {}
    return [ls.climate_factor(campus.get("normals"), semester, prof.preferences.ideal_temp_c),
            ls.city_factor(u.get("city"), prof.preferences.city_size),
            ls.air_factor(campus.get("aqi")), ls.seismic_factor(campus.get("quakes"))]


def lifestyle_pillar(world: World, p: Partner, prof: Profile) -> tuple[Pillar, bool]:
    """University lifestyle = 0.6 x campus factors + 0.4 x country factors (spec inheritance rule)."""
    w = ls.weights(prof)
    u = world.unis.get(p.slug, {})
    country = country_factors(world.countries.get(p.country, {}), prof, prof.semester)
    loaded = bool(u.get("campus"))
    campus = campus_factors(u, prof, prof.semester) if loaded else []
    c_score, k_score = combine(campus, w), combine(country, w)
    a, b = config.CAMPUS_COUNTRY_SPLIT
    score = k_score if c_score is None else c_score if k_score is None else round(a * c_score + b * k_score, 1)
    return Pillar(score, campus + country), loaded


def final_score(pillars: dict[str, Pillar], prof: Profile) -> float | None:
    """Weighted sum of pillars with your weights; a pillar without data is reweighted away."""
    pw = prof.pillar_weights.model_dump()
    have = [(p.score, pw[k]) for k, p in pillars.items() if p.score is not None and pw[k] > 0]
    total = sum(w for _, w in have)
    return round(sum(s * w for s, w in have) / total, 1) if total else None


def score_all(world: World, prof: Profile) -> list[Result]:
    """Score every partner. Eligible ones come first, best first; filtered ones keep their reasons."""
    blockers = profile_blockers(prof)
    plc = placement(prof)
    staged = []
    for p in world.partners:
        c = world.countries.get(p.country, {})
        bf, cost = budget_factor(prof, c.get("price_level"), world.kr_level)
        reasons, warnings = check(p, prof, c.get("languages", []), cost)
        staged.append((p, c, bf, cost, blockers + reasons, warnings))

    eligible = [p.slug for p, *_, r, _ in staged if not r]
    counts = {s: (world.unis.get(s, {}).get("n_interest"), (world.unis.get(s, {}).get("oa") or {}).get("works_5y"))
              for s in eligible}
    estimated = {s: world.unis.get(s, {}).get("n_estimated") for s in eligible}
    acad = academic_factors(counts, list(world.keywords), estimated)

    results = []
    for p, c, bf, cost, reasons, warnings in staged:
        life, loaded = lifestyle_pillar(world, p, prof)
        af = acad.get(p.slug) or Factor("research", "Research fit", None, "Not scored (filtered out).", "OpenAlex")
        if af.score is None and not reasons:  # a whole pillar missing must not be reweighted into a bonus
            af = Factor("research", "Research fit", config.NEUTRAL,
                        "No OpenAlex data for this university; neutral score (neither rewarded nor penalised).", "OpenAlex")
        pillars = {"budget": Pillar(bf.score, [bf]), "academics": Pillar(af.score, [af]), "lifestyle": life}
        results.append(Result(p, c, reasons, warnings, pillars, final_score(pillars, prof), cost,
                              competitiveness(p, plc, prof), loaded))
    results.sort(key=lambda r: (not r.eligible, -(r.final or 0)))
    return results


# --- country view --------------------------------------------------------------------------

def country_rows(world: World, results: list[Result], prof: Profile) -> list[dict]:
    """One row per country: country score now, Fall vs Spring comparison, eligible count."""
    rows = []
    w = ls.weights(prof)
    for name, c in world.countries.items():
        mine = [r for r in results if r.partner.country == name]
        if not mine:
            continue
        bf, cost = budget_factor(prof, c.get("price_level"), world.kr_level)
        normals = [world.unis[r.partner.slug]["campus"]["normals"] for r in mine
                   if (world.unis.get(r.partner.slug, {}).get("campus") or {}).get("normals")]
        by_sem = {}
        for sem in ("Fall", "Spring"):
            ref = {sem: {"temp_c": round(sum(n[sem]["temp_c"] for n in normals) / len(normals), 1),
                         "rainy_days": round(sum(n[sem]["rainy_days"] for n in normals) / len(normals), 1)}} if normals else None
            facs = country_factors(c, prof, sem) + [ls.climate_factor(ref, sem, prof.preferences.ideal_temp_c)]
            life = combine(facs, w)
            by_sem[sem] = {"score": final_score({"budget": Pillar(bf.score, [bf]), "academics": Pillar(None, []),
                                                 "lifestyle": Pillar(life, facs)}, prof), "factors": facs}
        better = max(by_sem, key=lambda s: by_sem[s]["score"] or 0)
        other = "Spring" if better == "Fall" else "Fall"
        why = _semester_why(by_sem[better]["factors"], by_sem[other]["factors"], better)
        elig = [r for r in mine if r.eligible]
        rows.append({"country": name, "emoji": c.get("emoji", ""), "score": by_sem[prof.semester]["score"],
                     "fall": by_sem["Fall"]["score"], "spring": by_sem["Spring"]["score"], "better": better,
                     "why_better": why, "budget": bf, "est_cost": cost, "eligible": len(elig), "total": len(mine),
                     "best_uni": elig[0].partner.name if elig else None,
                     "factors": [bf] + by_sem[prof.semester]["factors"], "no_data": c.get("no_data", [])})
    rows.sort(key=lambda r: (-(r["eligible"] > 0), -(r["score"] or 0)))
    return rows


def _semester_why(best: list[Factor], other: list[Factor], sem: str) -> str:
    diffs = [(b.score - o.score, b) for b, o in zip(best, other) if b.score is not None and o.score is not None]
    diffs.sort(key=lambda d: -d[0])
    if not diffs or diffs[0][0] < 1:
        return "Both semesters score about the same."
    return f"{sem} wins on {diffs[0][1].label.lower()}: {diffs[0][1].reason}"


# --- application plan ------------------------------------------------------------------------

def give_up(first: Result, other: Result) -> str:
    """'What you give up versus the 1st choice', pillar by pillar."""
    lost = []
    for k in PILLARS:
        a, b = first.pillars[k].score, other.pillars[k].score
        if a is not None and b is not None and a - b >= 3:
            lost.append(f"{a - b:.0f} pts of {PILLAR_LABEL[k]}")
    if other.est_cost and first.est_cost and other.est_cost - first.est_cost > 30_000:
        lost.append(f"~{other.est_cost - first.est_cost:,.0f} KRW/month more")
    return "You give up " + ", ".join(lost) + "." if lost else "You give up almost nothing on these measures."


def why(r: Result, rank: int, prof: Profile) -> str:
    """Three-sentence explanation: strongest pillar, money, and the weak spot."""
    scored = {k: p for k, p in r.pillars.items() if p.score is not None}
    best = max(scored, key=lambda k: scored[k].score)
    best_f = max((f for f in scored[best].factors if f.score is not None), key=lambda f: f.score)
    weak_f = min((f for p in scored.values() for f in p.factors if f.score is not None), key=lambda f: f.score)
    if best == "budget":  # the cost is already the headline; use the second sentence for lifestyle instead
        life = [f for f in r.pillars["lifestyle"].factors if f.score is not None]
        top = max(life, key=lambda f: f.score) if life else None
        money = f"On lifestyle, its best point is {top.label.lower()}: {top.reason}" if top else ""
    else:
        money = (f"It should cost about {r.est_cost:,.0f} KRW a month against your {prof.monthly_budget_krw:,} budget."
                 if r.est_cost else "There is no price data for this country, so budget is scored neutral.")
    return (f"#{rank} {r.partner.name} scores {r.final:.0f}, led by {PILLAR_LABEL[best]} ({scored[best].score:.0f}): "
            f"{best_f.reason} {money} Weakest point: {weak_f.label.lower()}, {weak_f.reason[0].lower()}{weak_f.reason[1:]}")


def checklist(r: Result, semester: str) -> list[str]:
    """'Verify before applying' items, straight from the partner record."""
    p = r.partner
    d = p.deadlines.get(semester, {})
    items = [f"Website: {p.website or 'not listed'}",
             f"Nomination deadline {d.get('nomination') or '?'}, application deadline {d.get('application') or '?'} (MM/DD)",
             f"Housing: {p.housing_guaranteed or 'not stated'}" + (f", {p.housing_info[:150]}" if p.housing_info else ""),
             f"Available areas: {(p.available_areas or 'not listed')[:200]}",
             f"Restricted areas: {(p.restricted_areas or 'none listed')[:200]}"]
    if p.factsheet:
        items.append(f"Factsheet: {p.factsheet}")
    if p.academic_calendar:
        items.append(f"Academic calendar: {p.academic_calendar}")
    return items + r.warnings


def preference_list(ranked: list[Result], picks: list[Result]) -> list[Result]:
    """Up to 25: the plan picks first, then reach -> match -> safe (each by fit), keeping >= 3 safe options.

    Placement walks down your list, so reaches go high and safes anchor the bottom.
    """
    pool = [r for r in ranked if r not in picks]
    chosen = pool[:config.MAX_LIST - len(picks)]
    safes = [r for r in chosen if r.comp["tier"] == "safe"]
    extra = [r for r in pool[len(chosen):] if r.comp["tier"] == "safe"][:max(0, config.MIN_SAFE - len(safes))]
    for e in extra:  # swap the weakest non-safe entries for safe ones
        victim = next((r for r in reversed(chosen) if r.comp["tier"] != "safe"), None)
        if victim:
            chosen[chosen.index(victim)] = e
    order = {"reach": 0, "match": 1, "safe": 2}
    chosen.sort(key=lambda r: (order[r.comp["tier"]], -(r.final or 0)))
    return picks + chosen


def make_plan(results: list[Result], prof: Profile) -> dict:
    """1st, 2nd (hedged across countries if close), wildcard (best academics), toss-up and full list."""
    ranked = [r for r in results if r.eligible and r.final is not None and r.campus_loaded]
    if len(ranked) < 2:
        return {"picks": ranked, "roles": ["1st choice"][:len(ranked)], "list": ranked, "toss_up": None, "hedged": False}
    first = ranked[0]
    close = [r for r in ranked[1:] if first.final - r.final <= config.HEDGE_WINDOW]
    other_country = [r for r in close if r.partner.country != first.partner.country]
    second = other_country[0] if other_country else ranked[1]
    hedged = second is not ranked[1]
    rest = [r for r in ranked if r not in (first, second)]
    picks, roles = [first, second], ["1st choice", "2nd choice"]
    if rest:
        picks.append(max(rest, key=lambda r: r.pillars["academics"].score or -1))
        roles.append("Wildcard")
    toss = None
    if first.final - second.final < config.TOSS_UP:
        pw = prof.pillar_weights.model_dump()
        gaps = {k: (first.pillars[k].score or 0) - (second.pillars[k].score or 0) for k in PILLARS}
        decider = max(gaps, key=lambda k: abs(gaps[k]) * pw[k])
        toss = (f"Toss-up: only {first.final - second.final:.1f} points apart. The deciding factor is "
                f"{PILLAR_LABEL[decider]} ({'1st' if gaps[decider] > 0 else '2nd'} is stronger by {abs(gaps[decider]):.0f}).")
    return {"picks": picks, "roles": roles, "list": preference_list(ranked, picks), "toss_up": toss,
            "hedged": hedged, "placement": placement(prof)}


# --- what-ifs ------------------------------------------------------------------------------

def sensitivity(world: World, prof: Profile, budget_change_pct: float, top: int = 10) -> list[dict]:
    """Re-rank with a different budget (no API calls) and report rank changes for the top entries."""
    base = [r.partner.slug for r in score_all(world, prof) if r.eligible and r.campus_loaded]
    alt_prof = prof.model_copy(update={"monthly_budget_krw": int(prof.monthly_budget_krw * (1 + budget_change_pct / 100))})
    alt = [r for r in score_all(world, alt_prof) if r.eligible and r.campus_loaded]
    names = {r.partner.slug: r for r in alt}
    out = []
    for new_rank, slug in enumerate([r.partner.slug for r in alt][:top], 1):
        old = base.index(slug) + 1 if slug in base else None
        out.append({"university": names[slug].partner.name, "new_rank": new_rank, "old_rank": old,
                    "change": (old - new_rank) if old else None, "score": names[slug].final})
    return out


def why_not(results: list[Result], query: str) -> str:
    """Answer 'why not X?' with filter reasons, or rank + weakest pillar."""
    q = query.lower().strip()
    hits = [r for r in results if q in r.partner.name.lower()]
    if not q or not hits:
        return "No partner university matches that name."
    r = hits[0]
    if not r.eligible:
        return f"{r.partner.name} is filtered out: " + " ".join(r.reasons)
    ranked = [x for x in results if x.eligible]
    rank = ranked.index(r) + 1
    scored = {k: p.score for k, p in r.pillars.items() if p.score is not None}
    weak = min(scored, key=scored.get) if scored else None
    tail = f" Its weakest pillar is {PILLAR_LABEL[weak]} ({scored[weak]:.0f})." if weak else ""
    note = "" if r.campus_loaded else " (outside the shortlist, so campus data wasn't loaded)"
    return f"{r.partner.name} is eligible and ranked #{rank} of {len(ranked)} with {r.final or 0:.0f}{note}.{tail}"
