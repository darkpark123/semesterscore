"""Step 0: live smoke test of every SemesterScore data source (stdlib only, no install needed).

Run:  python scripts/check_apis.py
Prints HTTP status, latency and one sample field per source, for Japan, the Netherlands
and one real Yonsei partner university in each.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

UA = "SemesterScore/0.1 (Yonsei university class project)"
YONSEI_URL = "https://raw.githubusercontent.com/yonsei-oia/univfinder-data/main/universities-data.json"
MAILTO = os.environ.get("OPENALEX_MAILTO", "")
TODAY = date.today()
rows: list[tuple[str, object, float, str]] = []


def get(url: str, params: dict | None = None, body: bytes | None = None, headers: dict | None = None):
    """Request url -> (status, ms, parsed JSON or error text)."""
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept": "application/json",
                                                          **(headers or {})})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read()
            return r.status, (time.perf_counter() - t0) * 1000, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        return e.code, (time.perf_counter() - t0) * 1000, e.read()[:150].decode(errors="replace")
    except Exception as e:
        return 0, (time.perf_counter() - t0) * 1000, f"{type(e).__name__}: {e}"


def check(name: str, url: str, params=None, sample=lambda d: "ok", **kw):
    status, ms, data = get(url, params, **kw)
    try:
        field = sample(data) if status == 200 else data
    except Exception as e:
        field = f"PARSE FAIL {type(e).__name__}: {e} | {str(data)[:70]}"
    rows.append((name, status, ms, " ".join(str(field).split())[:100]))
    return data if status == 200 else None


# 1. Yonsei partner data --------------------------------------------------------
yon = check("Yonsei partner JSON", YONSEI_URL, None,
            lambda d: f"v{d['schema_version']} gen={d['generated_at']} unis={len(d['universities'])}")
unis = yon["universities"] if yon else []
missing_xy = sum(1 for u in unis if str(u.get("campus_lat") or "").strip() in ("", "None"))
countries = sorted({u["country"] for u in unis})
print(f"Yonsei: {len(unis)} universities, {len(countries)} countries, {missing_xy} without campus coords")
print(f"Countries: {countries}")
print(f"Keys: {sorted(unis[0]) if unis else '-'}\n")


def pick(country: str, prefer: str) -> dict:
    cands = [u for u in unis if u["country"] == country]
    return next((u for u in cands if prefer.lower() in u["university_name"].lower()), cands[0] if cands else {})


samples = {"JP": pick("Japan", "Tokyo"), "NL": pick("Netherlands", "Amsterdam")}
for cc, u in samples.items():
    print(f"Sample {cc}: {u.get('university_name')} lat={u.get('campus_lat')} lng={u.get('campus_lng')} "
          f"quota={u.get('quota')} major={u.get('major_restriction')}")
print()

# 3. Wikidata: name search -> batch entity fetch (SPARQL swapped out: it 429s under load) ----
qids = {}
for cc, u in samples.items():
    srch = check(f"Wikidata search {cc}", "https://www.wikidata.org/w/api.php",
                 {"action": "wbsearchentities", "search": u.get("university_name", ""), "language": "en",
                  "type": "item", "limit": 1, "format": "json"},
                 lambda d: f"{d['search'][0]['id']} {d['search'][0].get('description', '')}")
    if srch and srch.get("search"):
        qids[cc] = srch["search"][0]["id"]
ents = check("Wikidata wbgetentities", "https://www.wikidata.org/w/api.php",
             {"action": "wbgetentities", "ids": "|".join(qids.values()), "props": "claims|sitelinks",
              "sitefilter": "enwiki", "format": "json"}, lambda d: f"{len(d['entities'])} entities in 1 call")


def claim(e: dict, prop: str):
    vals = [c["mainsnak"].get("datavalue", {}).get("value") for c in e.get("claims", {}).get(prop, [])]
    return vals[0] if vals else None


info = {}
for cc, q in qids.items():
    e = (ents or {}).get("entities", {}).get(q, {})
    info[cc] = {"ror": claim(e, "P6782"), "enroll": (claim(e, "P2196") or {}).get("amount"),
                "inception": (claim(e, "P571") or {}).get("time", "")[1:5],
                "city": (claim(e, "P131") or {}).get("id"),
                "enwiki": e.get("sitelinks", {}).get("enwiki", {}).get("title")}
    print(f"  {cc} {q}: {info[cc]}")
cities = [i["city"] for i in info.values() if i["city"]]
check("Wikidata city population", "https://www.wikidata.org/w/api.php",
      {"action": "wbgetentities", "ids": "|".join(cities), "props": "claims", "format": "json"},
      lambda d: {q: (claim(e, "P1082") or {}).get("amount") for q, e in d["entities"].items()})

# 2. OpenAlex: exact match via ROR from Wikidata (name search misses "Vrije University") ----
five_years_ago = (TODAY - timedelta(days=5 * 365)).isoformat()
oa = {"mailto": MAILTO} if MAILTO else {}
rors = {cc: i["ror"] for cc, i in info.items() if i["ror"]}
insts = check("OpenAlex inst by ROR (batch)", "https://api.openalex.org/institutions",
              {"filter": "ror:" + "|".join(rors.values()), "select": "id,display_name,ror", **oa},
              lambda d: [r["display_name"] for r in d["results"]])
for r in (insts or {}).get("results", []):
    iid = r["id"].rsplit("/", 1)[1]
    base = f"institutions.id:{iid},from_publication_date:{five_years_ago}"
    check(f"OpenAlex kw {r['display_name'][:16]}", "https://api.openalex.org/works",
          {"filter": base + ",title_and_abstract.search:biosensor OR tissue engineering", "per_page": 1,
           "select": "id", **oa}, lambda d: f"n_interest(5y)={d['meta']['count']}")
    check(f"OpenAlex all {r['display_name'][:16]}", "https://api.openalex.org/works",
          {"filter": base, "per_page": 1, "select": "id", **oa}, lambda d: f"n_total(5y)={d['meta']['count']}")

# 4. Wikipedia: title from Wikidata's enwiki sitelink (Yonsei names are anglicised) ----------
for cc, i in info.items():
    title = urllib.parse.quote((i["enwiki"] or "").replace(" ", "_"))
    check(f"Wikipedia summary {cc}", f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}", None,
          lambda d: f"'{d.get('description')}' thumb={'yes' if d.get('thumbnail') else 'no'}")

# 5. Countries GraphQL (replaces REST Countries: v1-v4 shut down, v5 needs an API key) --------
check("REST Countries v3.1 (dead)", "https://restcountries.com/v3.1/alpha/JP", {"fields": "name"},
      lambda d: str(d)[:70])
gql = '{ country(code: "NL") { name capital currency emoji continent { name } languages { name } } }'
check("Countries GraphQL NL", "https://countries.trevorblades.com/graphql", None,
      lambda d: d["data"]["country"], body=json.dumps({"query": gql}).encode(),
      headers={"Content-Type": "application/json"})

# 6. World Bank: price level = PPP factor / market FX (PA.NUS.PPPC.RF moved to WDI Archives) --
for cc in ("JP", "NL", "KR", "TW"):
    ppp = check(f"World Bank PA.NUS.PPP {cc}", f"https://api.worldbank.org/v2/country/{cc}/indicator/PA.NUS.PPP",
                {"format": "json", "mrnev": 1}, lambda d: f"{d[1][0]['value']:.3f} ({d[1][0]['date']})"
                if len(d) > 1 and d[1] else "NO DATA -> country_overrides.yaml")
    fxr = check(f"World Bank PA.NUS.FCRF {cc}", f"https://api.worldbank.org/v2/country/{cc}/indicator/PA.NUS.FCRF",
                {"format": "json", "mrnev": 1}, lambda d: f"{d[1][0]['value']:.3f} ({d[1][0]['date']})"
                if len(d) > 1 and d[1] else "NO DATA -> country_overrides.yaml")
    if ppp and fxr and len(ppp) > 1 and ppp[1] and fxr[1]:
        print(f"  {cc} price level ratio = {ppp[1][0]['value'] / fxr[1][0]['value']:.3f}")
    check(f"World Bank VC.IHR.PSRC.P5 {cc}", f"https://api.worldbank.org/v2/country/{cc}/indicator/VC.IHR.PSRC.P5",
          {"format": "json", "mrnev": 1}, lambda d: f"{d[1][0]['value']:.3f}/100k ({d[1][0]['date']})"
          if len(d) > 1 and d[1] else "NO DATA -> country_overrides.yaml")

# 7. Frankfurter ----------------------------------------------------------------
check("Frankfurter latest", "https://api.frankfurter.dev/v1/latest", {"base": "KRW", "symbols": "JPY,EUR"},
      lambda d: f"{d['date']} {d['rates']}")
check("Frankfurter 30d series", f"https://api.frankfurter.dev/v1/{(TODAY - timedelta(days=30)).isoformat()}..",
      {"base": "KRW", "symbols": "EUR"}, lambda d: f"points={len(d['rates'])}")
check("Frankfurter TWD (unsupp.)", "https://api.frankfurter.dev/v1/latest", {"base": "KRW", "symbols": "TWD"},
      lambda d: d["rates"])

# 8. Open-Meteo -----------------------------------------------------------------
lat, lng = 35.71, 139.76  # Tokyo
check("Open-Meteo archive 3y", "https://archive-api.open-meteo.com/v1/archive",
      {"latitude": lat, "longitude": lng, "start_date": f"{TODAY.year - 3}-01-01",
       "end_date": (TODAY - timedelta(days=7)).isoformat(),
       "daily": "temperature_2m_mean,precipitation_sum", "timezone": "auto"},
      lambda d: f"days={len(d['daily']['time'])} first={d['daily']['time'][0]} t={d['daily']['temperature_2m_mean'][0]}")
check("Open-Meteo AQ past 60d", "https://air-quality-api.open-meteo.com/v1/air-quality",
      {"latitude": lat, "longitude": lng, "hourly": "us_aqi", "past_days": 60, "forecast_days": 1},
      lambda d: (lambda v: f"hours={len(v)} mean us_aqi={sum(v) / len(v):.0f}")(
          [x for x in d["hourly"]["us_aqi"] if x is not None]))

# 9. USGS (count endpoint: no event list needed) -----------------------------------
check("USGS count 100km 5y JP", "https://earthquake.usgs.gov/fdsnws/event/1/count",
      {"format": "geojson", "latitude": lat, "longitude": lng, "maxradiuskm": 100, "minmagnitude": 4.5,
       "starttime": five_years_ago}, lambda d: f"M4.5+ events={d['count']}")

# 10. Nager.Date ----------------------------------------------------------------
for cc in ("JP", "NL", "TW"):
    check(f"Nager.Date 2027 {cc}", f"https://date.nager.at/api/v3/PublicHolidays/2027/{cc}", None,
          lambda d: f"holidays={len(d)}" if d else "EMPTY")
avail = check("Nager.Date countries", "https://date.nager.at/api/v3/AvailableCountries", None,
              lambda d: f"{len(d)} countries supported")

# 11. Nominatim -----------------------------------------------------------------
nom_name = next((u["university_name"].replace("(UIC Exclusive)", "").strip() for u in unis
                 if str(u.get("campus_lat") or "").strip() in ("", "None")), "Leiden University")
check("Nominatim (missing coords)", "https://nominatim.openstreetmap.org/search",
      {"q": nom_name, "format": "jsonv2", "limit": 1},
      lambda d: f"'{nom_name[:30]}' -> {d[0]['lat'][:7]},{d[0]['lon'][:7]}" if d else f"NO MATCH '{nom_name}'")

print(f"{'SOURCE':<30}{'HTTP':>5}{'ms':>7}  sample\n" + "-" * 125)
for name, status, ms, field in rows:
    print(f"{name:<30}{status!s:>5}{ms:>7.0f}  {field}")
if avail:
    supported = {c["countryCode"] for c in avail}
    print("\nNager-supported share of Yonsei countries: see country list above;",
          f"TW supported={'TW' in supported}, KR={'KR' in supported}")
