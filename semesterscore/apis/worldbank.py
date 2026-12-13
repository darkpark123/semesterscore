"""World Bank indicators, batched across countries.

PA.NUS.PPPC.RF (price level ratio) moved to the WDI Archives, so it is computed with the same
definition from two current WDI series: PPP conversion factor / market exchange rate.
"""
from semesterscore.http import request_json

API = "World Bank"
URL = "https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}"
PPP, FX, HOMICIDE = "PA.NUS.PPP", "PA.NUS.FCRF", "VC.IHR.PSRC.P5"


def indicator(code: str, iso2: list[str]) -> dict[str, tuple[float, str]]:
    """Return {ISO2: (most recent non-empty value, year)} for one indicator."""
    data = request_json(API, URL.format(codes=";".join(sorted(iso2)), indicator=code),
                        {"format": "json", "mrnev": 1, "per_page": 400})
    rows = data[1] if len(data) > 1 and data[1] else []
    return {r["country"]["id"]: (r["value"], r["date"]) for r in rows if r["value"] is not None}


def price_levels(iso2: list[str]) -> dict[str, tuple[float, str]]:
    """Price level ratio = PPP factor / market FX (1.0 = US prices). {ISO2: (ratio, year)}."""
    ppp, fx = indicator(PPP, iso2), indicator(FX, iso2)
    return {c: (ppp[c][0] / fx[c][0], ppp[c][1]) for c in ppp if c in fx and fx[c][0]}


def homicide_rates(iso2: list[str]) -> dict[str, tuple[float, str]]:
    """Intentional homicides per 100,000 people. {ISO2: (rate, year)}."""
    return indicator(HOMICIDE, iso2)
