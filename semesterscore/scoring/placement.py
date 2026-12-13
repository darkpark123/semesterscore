"""Yonsei placement score and a rough competitiveness signal (cut-offs are NOT published)."""
from semesterscore import config
from semesterscore.data.partners import Partner
from semesterscore.profile.schema import Profile


def placement(prof: Profile) -> dict:
    """English track: GPA percentile x2 (max 200) + TOEFL (max 120) = 320.
    Non-English track: GPA percentile (max 100) + certificate score (max 40) = 140."""
    if prof.track == "English":
        parts = [("GPA percentile x 2", prof.gpa_percentile * 2, 200), ("TOEFL iBT", prof.toefl_total or 0, 120)]
    else:
        parts = [("GPA percentile", prof.gpa_percentile, 100), ("Certificate score", prof.certificate_score or 0, 40)]
    score = sum(v for _, v, _ in parts)
    top = config.PLACEMENT_MAX[prof.track]
    return {"score": round(score, 1), "max": top, "share": score / top, "parts": parts}


def competitiveness(p: Partner, plc: dict, prof: Profile) -> dict:
    """Tag reach / match / safe from your placement share, the host's quota and TOEFL margin.

    A rough signal only: Yonsei does not publish cut-offs, so this is never a probability.
    """
    signal, notes = plc["share"], [f"your placement {plc['score']:.0f}/{plc['max']}"]
    if p.quota is not None and p.quota >= 4:
        signal += config.QUOTA_BONUS["big"]
        notes.append(f"{p.quota} slots")
    elif p.quota is not None and p.quota <= 1:
        signal += config.QUOTA_BONUS["small"]
        notes.append(f"only {p.quota} slot{'s' if p.quota != 1 else ''}")
    if prof.track == "English" and p.toefl_total and prof.toefl_total:
        margin = min(0.08, max(0.0, (prof.toefl_total - p.toefl_total) * config.TOEFL_MARGIN_PER_PT))
        signal += margin
        if margin:
            notes.append(f"TOEFL {prof.toefl_total - int(p.toefl_total)} above host minimum")
    tier = "safe" if signal >= config.TIER_SAFE else "match" if signal >= config.TIER_MATCH else "reach"
    return {"tier": tier, "signal": round(signal, 2), "reason": "; ".join(notes) + " (rough signal; cut-offs are not published)"}
