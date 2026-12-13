"""Tiny builders for fake partners, profiles and results (no network)."""
from semesterscore.data.partners import to_partner
from semesterscore.profile.schema import Profile
from semesterscore.scoring.common import Factor
from semesterscore.scoring.engine import Pillar, Result


def partner(**kw):
    row = {"slug": "x", "university_name": "Test University", "country": "Japan", "accepts_undergrad": "Y",
           "accepts_grad": "Y", "gpa_required": 3.0, "toefl_total": 80, "quota": "3", "fall_one_semester": "Y",
           "spring_one_semester": "Y", "major_restriction": "Open", "language_of_instruction_1": "English",
           "campus_lat": 35.0, "campus_lng": 139.0}
    row.update(kw)
    return to_partner(row)


def profile(**kw):
    base = dict(gpa_4_3=3.8, gpa_percentile=80, toefl_total=100, monthly_budget_krw=1_500_000,
                interest_keywords=["biosensor"], semester="Spring")
    base.update(kw)
    return Profile(**base)


def result(name, country, final, budget=50, acad=50, life=50, tier="match"):
    p = partner(slug=name, university_name=name, country=country)
    pillars = {k: Pillar(v, [Factor(k, k, v, "r", "test")]) for k, v in
               (("budget", budget), ("academics", acad), ("lifestyle", life))}
    return Result(p, {}, [], [], pillars, final, 1_000_000, {"tier": tier, "signal": 0.7, "reason": ""}, True)
