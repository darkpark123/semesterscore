"""Budget pillar: relative cost-of-living estimate from World Bank price levels."""
from semesterscore import config
from semesterscore.profile.schema import Profile
from semesterscore.scoring.common import Factor, clamp

LABEL = "relative cost-of-living estimate; excludes housing specifics and tuition"


def estimate_cost(prof: Profile, dest_level: float, kr_level: float) -> float:
    """What your usual Seoul spending would cost there: spend x (destination / Korea price level)."""
    return prof.usual_monthly_spend_krw * dest_level / kr_level


def budget_factor(prof: Profile, dest: tuple[float, str] | None, kr: tuple[float, str] | None) -> tuple[Factor, float | None]:
    """100 if the estimate fits the budget, falling linearly to 0 at 1.5x budget."""
    if not dest or not kr:
        return Factor("cost", "Cost of living", config.NEUTRAL, "No World Bank price data for this country; neutral score.",
                      "World Bank", None), None
    cost = estimate_cost(prof, dest[0], kr[0])
    budget = prof.monthly_budget_krw
    score = 100.0 if cost <= budget else clamp(100 * (config.BUDGET_ZERO_AT * budget - cost) / ((config.BUDGET_ZERO_AT - 1) * budget))
    pct = (dest[0] / kr[0] - 1) * 100
    reason = (f"Prices are {abs(pct):.0f}% {'higher' if pct > 0 else 'lower'} than Korea ({dest[1]}), so your usual spend "
              f"becomes ~{cost:,.0f} KRW/month vs your {budget:,} budget.")
    return Factor("cost", "Cost of living", round(score, 1), reason, "World Bank",
                  {"price_level": round(dest[0], 3), "korea": round(kr[0], 3), "est_krw": round(cost)}), cost


def fx_note(currency: str | None, fx: dict | None) -> str:
    """Timing note only (not part of the cost): KRW today vs its 30-day average."""
    if not currency or not fx:
        return f"No FX data for {currency or 'this destination'} (Frankfurter/ECB doesn't publish it)."
    t = fx["trend_pct"]
    mood = "a slightly better" if t > 0.5 else "a slightly worse" if t < -0.5 else "an average"
    return f"KRW buys {abs(t):.1f}% {'more' if t >= 0 else 'less'} {currency} than its 30-day average: {mood} time to exchange."
