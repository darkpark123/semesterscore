"""Frankfurter (ECB reference rates): KRW vs destination currencies, 30-day trend."""
from datetime import timedelta

from semesterscore.http import request_json, today

API = "Frankfurter"
BASE = "https://api.frankfurter.dev/v1"


def trends(home: str, symbols: list[str]) -> dict[str, dict]:
    """Return {currency: {latest, avg30, trend_pct}} for supported currencies (others are absent).

    trend_pct > 0 means 1 unit of home currency buys more than its 30-day average (good time to exchange).
    """
    supported = request_json(API, f"{BASE}/currencies")
    wanted = sorted({s for s in symbols if s in supported and s != home})
    if not wanted:
        return {}
    start = (today() - timedelta(days=30)).isoformat()
    data = request_json(API, f"{BASE}/{start}..", {"base": home, "symbols": ",".join(wanted)})
    days = sorted(data["rates"])
    out = {}
    for cur in wanted:
        series = [data["rates"][d][cur] for d in days if cur in data["rates"][d]]
        if series:
            avg = sum(series) / len(series)
            out[cur] = {"latest": series[-1], "avg30": avg, "trend_pct": (series[-1] / avg - 1) * 100,
                        "date": days[-1]}
    return out
