"""Hard filters. Every exclusion records a human-readable reason, so the app can answer 'why not X?'."""
from semesterscore import config
from semesterscore.data.partners import Partner
from semesterscore.profile.schema import Profile


def profile_blockers(prof: Profile) -> list[str]:
    """Yonsei-wide rules that block every application (not specific to one host)."""
    out = []
    if prof.completed_semesters < config.MIN_SEMESTERS:
        out.append(f"Yonsei requires {config.MIN_SEMESTERS} completed semesters (you have {prof.completed_semesters}).")
    if prof.student_type == "Undergraduate" and prof.gpa_4_3 < config.MIN_CGPA:
        out.append(f"Yonsei requires CGPA >= {config.MIN_CGPA}/4.3 (you have {prof.gpa_4_3}).")
    if prof.track == "English":
        group = "graduate" if prof.student_type == "Graduate" else prof.college_group
        need = config.TOEFL_MIN[group]
        if (prof.toefl_total or 0) < need:
            out.append(f"Yonsei's English-track minimum for your group is TOEFL {need} (you have {prof.toefl_total}).")
    return out


def check(p: Partner, prof: Profile, languages: list[str], est_cost: float | None) -> tuple[list[str], list[str]]:
    """Return (reasons this partner is filtered out, warnings to show if it is kept)."""
    reasons, warnings = [], []
    ok_langs = {l.lower() for l in prof.preferences.languages_ok}
    if p.uic_only and not prof.is_uic:
        reasons.append("UIC-exclusive exchange (your profile is not UIC).")
    if prof.student_type == "Undergraduate" and p.accepts_undergrad is False:
        reasons.append("Does not accept undergraduate exchange students.")
    if prof.student_type == "Graduate":
        if p.accepts_grad is False:
            reasons.append("Does not accept graduate exchange students.")
        elif p.accepts_grad is None:
            warnings.append("Graduate acceptance is not listed; ask OIA.")
    if not p.offers(prof.semester):
        reasons.append(f"No one-semester exchange in {prof.semester}.")
    if p.gpa_required is not None and prof.gpa_4_3 < p.gpa_required:
        reasons.append(f"Host requires GPA {p.gpa_required} (you have {prof.gpa_4_3}).")
    if prof.track == "English":
        if (p.lang1 or "").lower() != "english":
            reasons.append("No English-taught track listed.")
        if p.toefl_total is not None and (prof.toefl_total or 0) < p.toefl_total:
            reasons.append(f"Host requires TOEFL {int(p.toefl_total)} (you have {prof.toefl_total}).")
    else:
        if not p.lang2:
            reasons.append("No non-English track listed.")
        elif p.lang2.lower() not in ok_langs:
            reasons.append(f"Non-English track is in {p.lang2}, not one of your languages.")
    if prof.exclude_over_budget and est_cost is not None and est_cost > prof.monthly_budget_krw:
        reasons.append(f"Estimated {est_cost:,.0f} KRW/month is over your {prof.monthly_budget_krw:,} budget.")
    if prof.require_language_match and not ok_langs & {l.lower() for l in languages}:
        reasons.append(f"Daily-life language ({', '.join(languages) or 'unknown'}) is not one of yours.")
    if p.major_restriction in ("Restricted", "Specific majors only"):
        note = p.major_note or p.restricted_areas or "see the factsheet"
        warnings.append(f"Check your major ({p.major_restriction}): {note[:220]}")
    if p.quota == 0:
        warnings.append("Quota is listed as 0 for this term; confirm availability with OIA.")
    return reasons, warnings
