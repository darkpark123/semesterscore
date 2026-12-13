from datetime import date

import pytest

from semesterscore.data.partners import num, text, yes
from semesterscore.scoring.academics import academic_factors
from semesterscore.scoring.budget import budget_factor
from semesterscore.scoring.common import Factor, combine, percentiles
from semesterscore.scoring.eligibility import check, profile_blockers
from semesterscore.scoring.engine import make_plan
from semesterscore.scoring.lifestyle import long_weekends
from semesterscore.scoring.placement import competitiveness, placement
from tests.helpers import partner, profile, result


# --- data coercion -------------------------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [("", None), ("None", None), (None, None), ("  x ", "x"), ("null", None)])
def test_text_treats_blanks_as_missing(raw, expected):
    assert text(raw) == expected


def test_num_and_yes_coerce_strings():
    assert num("3.4") == 3.4 and num("abc") is None and num("") is None
    assert yes("Y") is True and yes("N") is False and yes("") is None


def test_partner_coercion_and_uic():
    p = partner(gpa_required="None", toefl_total="", quota="2", university_name="(UIC Exclusive) Leiden University")
    assert p.gpa_required is None and p.toefl_total is None and p.quota == 2 and p.uic_only


# --- placement -----------------------------------------------------------------------------
def test_placement_english_and_non_english():
    assert placement(profile(gpa_percentile=88, toefl_total=102))["score"] == 278
    non = placement(profile(track="Non-English", gpa_percentile=90, certificate_score=35))
    assert (non["score"], non["max"]) == (125, 140)


def test_competitiveness_quota_moves_tier():
    prof = profile(gpa_percentile=70, toefl_total=95)  # 235/320 = 0.73
    plc = placement(prof)
    assert competitiveness(partner(quota="6", toefl_total=95), plc, prof)["tier"] == "safe"   # 0.73 + 0.08
    assert competitiveness(partner(quota="1", toefl_total=95), plc, prof)["tier"] == "match"  # 0.73 - 0.08


# --- eligibility ---------------------------------------------------------------------------
def test_filters_record_reasons():
    prof = profile(gpa_4_3=3.2, toefl_total=85)
    reasons, _ = check(partner(gpa_required=3.5, toefl_total=90, spring_one_semester="N"), prof, ["Japanese"], None)
    joined = " ".join(reasons)
    assert "GPA 3.5" in joined and "TOEFL 90" in joined and "Spring" in joined


def test_uic_and_major_warning():
    reasons, warnings = check(partner(university_name="(UIC Exclusive) X", major_restriction="Restricted",
                                      major_restriction_note="No medicine"), profile(), [], None)
    assert any("UIC" in r for r in reasons) and any("No medicine" in w for w in warnings)
    assert not check(partner(university_name="(UIC Exclusive) X"), profile(is_uic=True), [], None)[0]


def test_toggles_over_budget_and_language():
    prof = profile(exclude_over_budget=True, require_language_match=True)
    reasons, _ = check(partner(), prof, ["Japanese"], 2_000_000)
    assert len(reasons) == 2


def test_profile_blockers():
    assert profile_blockers(profile(gpa_4_3=2.5))
    assert profile_blockers(profile(toefl_total=70, college_group="humanities_social"))   # needs 79
    assert not profile_blockers(profile(toefl_total=70, college_group="science_engineering_other"))  # needs 68


# --- budget --------------------------------------------------------------------------------
def test_budget_linear_to_zero_at_one_and_half():
    prof = profile(monthly_budget_krw=1_000_000)
    kr = (0.5, "2025")
    assert budget_factor(prof, (0.5, "2025"), kr)[0].score == 100           # same prices
    f, cost = budget_factor(prof, (0.625, "2025"), kr)                       # 1.25x -> 50
    assert round(cost) == 1_250_000 and f.score == 50
    assert budget_factor(prof, (0.75, "2025"), kr)[0].score == 0             # 1.5x -> 0
    assert budget_factor(prof, None, kr)[0].score == 50                      # no data -> neutral


# --- academics / percentiles ------------------------------------------------------------------
def test_percentiles_and_ties():
    assert percentiles({"a": 1, "b": 2, "c": 3}) == {"a": 0.0, "b": 50.0, "c": 100.0}
    assert percentiles({"a": 5, "b": 5}) == {"a": 50.0, "b": 50.0}


def test_academic_score_mixes_count_and_share():
    out = academic_factors({"big": (100, 50_000), "focused": (60, 1_000), "none": (0, 2_000), "unmatched": (None, None)},
                           ["biosensor"])
    assert out["unmatched"].score is None
    assert out["big"].score == 0.6 * 100 + 0.4 * 50 and out["focused"].score == 0.6 * 50 + 0.4 * 100
    assert out["none"].score == 0


def test_combine_reweights_missing():
    fs = [Factor("a", "a", 80, "", ""), Factor("b", "b", None, "", ""), Factor("c", "c", 40, "", "")]
    assert combine(fs, {"a": 3, "c": 1}) == 70.0


# --- lifestyle -------------------------------------------------------------------------------
def test_long_weekends():
    hol = [{"date": "2027-04-30"},   # Fri -> weekend of May 1
           {"date": "2027-05-03"},   # Mon -> same weekend (Sat May 1): counted once
           {"date": "2027-05-13"},   # Thu -> bridge to 4-day weekend
           {"date": "2027-05-16"},   # Sun -> no extra day
           {"date": "2027-08-02"}]   # Mon, outside window
    assert long_weekends(hol, date(2027, 2, 1), date(2027, 6, 30)) == ["2027-05-01", "2027-05-15"]


# --- plan --------------------------------------------------------------------------------------
def test_second_choice_hedges_to_other_country():
    rs = [result("A", "Japan", 80), result("B", "Japan", 78), result("C", "Netherlands", 75, acad=90)]
    plan = make_plan(rs, profile())
    assert [r.partner.name for r in plan["picks"][:2]] == ["A", "C"] and plan["hedged"]


def test_no_hedge_when_gap_is_large():
    rs = [result("A", "Japan", 90), result("B", "Japan", 85), result("C", "Netherlands", 70)]
    assert make_plan(rs, profile())["picks"][1].partner.name == "B"


def test_toss_up_and_wildcard():
    rs = [result("A", "Japan", 80, acad=60), result("B", "France", 77, acad=40), result("C", "Spain", 60, acad=95),
          result("D", "Italy", 59, acad=50)]
    plan = make_plan(rs, profile())
    assert plan["toss_up"] and "Academics" in plan["toss_up"]
    assert plan["picks"][2].partner.name == "C"


def test_preference_list_orders_tiers_and_keeps_safes():
    rs = [result(f"U{i}", "Japan", 90 - i, tier="reach" if i % 2 else "match") for i in range(30)]
    rs += [result(f"S{i}", "Japan", 30 - i, tier="safe") for i in range(3)]
    lst = make_plan(rs, profile())["list"]
    assert len(lst) == 25 and sum(r.comp["tier"] == "safe" for r in lst) == 3
    tiers = [r.comp["tier"] for r in lst[3:]]
    assert tiers == sorted(tiers, key=["reach", "match", "safe"].index)


def test_failed_keyword_lookup_is_no_data_not_zero():
    out = academic_factors({"a": (10, 100), "b": (None, 500), "c": (0, 50)}, ["x"])
    assert out["b"].score is None and out["c"].score is not None


def test_missing_academics_pillar_is_neutral_not_a_bonus():
    from semesterscore.scoring.engine import World, score_all
    world = World(partners=[partner(slug="a")], meta={}, countries={}, kr_level=None, keywords=("x",))
    r = score_all(world, profile())[0]
    assert r.pillars["academics"].score == 50 and r.degraded


def test_estimated_keyword_count_is_labelled():
    out = academic_factors({"a": (40, 1000), "b": (5, 800)}, ["x"], {"b": 10})
    assert "fewer than 10" in out["b"].reason and out["b"].raw["estimated_below"] == 10
