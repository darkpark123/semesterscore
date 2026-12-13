"""Academic pillar: research-strength proxy from OpenAlex. Does NOT confirm course availability."""
from semesterscore import config
from semesterscore.scoring.common import Factor, percentiles

LABEL = "research-strength proxy; does NOT confirm course availability"


def academic_factors(counts: dict[str, tuple[int | None, int | None]], keywords: list[str],
                     estimated: dict[str, int | None] | None = None) -> dict[str, Factor]:
    """counts = {slug: (n_interest, n_total)} for the candidate set.

    Score = 60% percentile of n_interest + 40% percentile of share (n_interest / n_total).
    With no keywords, fall back to the percentile of total research volume.
    """
    # with keywords, a failed keyword lookup (n_interest None) is "no data", never "0 papers"
    known = {s: c for s, c in counts.items() if c[1] and (c[0] is not None or not keywords)}
    out = {s: Factor("research", "Research fit", None, "No OpenAlex match for this university.", "OpenAlex")
           for s in counts if s not in known}
    if not keywords:
        pct = percentiles({s: c[1] for s, c in known.items()})
        for s, (_, total) in known.items():
            out[s] = Factor("research", "Research volume", pct[s],
                            f"{total:,} papers in {config.ACADEMIC_YEARS} years (top {100 - pct[s]:.0f}% of your candidates); "
                            "add interest keywords for a personal fit.", "OpenAlex", {"n_total": total})
        return out
    n_pct = percentiles({s: c[0] or 0 for s, c in known.items()})
    share_pct = percentiles({s: (c[0] or 0) / c[1] for s, c in known.items()})
    a, b = config.ACADEMIC_SPLIT
    for s, (n, total) in known.items():
        score = round(a * n_pct[s] + b * share_pct[s], 1)
        below = (estimated or {}).get(s)
        what = (f"fewer than {below:,} of {total:,} papers (estimated ~{n:,})" if below else
                f"{n or 0:,} of {total:,} papers ({100 * (n or 0) / total:.1f}%)")
        out[s] = Factor("research", "Research fit", score,
                        f"{what} in {config.ACADEMIC_YEARS} years match your keywords.", "OpenAlex",
                        {"n_interest": n or 0, "n_total": total, **({"estimated_below": below} if below else {})})
    return out
