"""Every tunable number in SemesterScore lives here, with the reason it was chosen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SNAPSHOT = DATA_DIR / "yonsei_partners_snapshot.json"   # committed copy; the app runs from this alone
BACKUP_CSV = DATA_DIR / "partners_yonsei.csv"            # optional user-provided backup source
WIKIDATA_IDS = DATA_DIR / "wikidata_ids.json"            # name -> QID map built by scripts/match_wikidata.py
OVERRIDES = DATA_DIR / "country_overrides.yaml"          # Taiwan + "Other": no World Bank / Nager data
FIXTURE_DIR = ROOT / "fixtures"                          # recorded API responses for --offline
CACHE_PATH = ROOT / "semesterscore" / "cache" / "http_cache"

# --- HTTP -------------------------------------------------------------------------
USER_AGENT = "SemesterScore/1.0 (Yonsei university class project; python-requests)"
TIMEOUT_S = 8            # spec: one slow vendor must not freeze the demo
RETRIES = 2              # spec: retry transient 429/5xx twice, then degrade
CACHE_TTL_S = 6 * 3600   # spec: 6 h; World Bank / Wikidata / climate normals change slowly
NOMINATIM_GAP_S = 1.1    # Nominatim policy: max 1 request/second (+0.1 s margin)
WIKIMEDIA_WORKERS = 4    # be polite to Wikidata; it 429s on bursts
FANOUT_WORKERS = 8       # Open-Meteo / USGS / Nager handle parallel calls fine
BATCH = 50               # Wikidata and OpenAlex both accept 50 ids per call

# --- Yonsei data ----------------------------------------------------------------------
YONSEI_URL = "https://raw.githubusercontent.com/yonsei-oia/univfinder-data/main/universities-data.json"
SCHEMA_VERSION = 1
REQUIRED_KEYS = {"slug", "university_name", "country", "accepts_undergrad", "gpa_required", "toefl_total",
                 "quota", "fall_one_semester", "spring_one_semester", "major_restriction"}
TERM = "27S"
ATTRIBUTION = "Partner data from the Yonsei OIA Exchange University Finder, term 27S. Always confirm with OIA."
DISCLAIMER = ("Decision-support proxies from public data, not official rankings. "
              "Verify courses, eligibility and costs with Yonsei OIA.")

# Every vendor and what it feeds (API health panel + README). Names match each module's API constant.
VENDORS = {
    "Yonsei partners (GitHub)": "partner list (snapshot unless 'live partner list' is on)",
    "Countries GraphQL": "currency, languages, flag",
    "World Bank": "price level, homicide rate",
    "Frankfurter": "KRW 30-day trend",
    "Nager.Date": "public holidays -> long weekends",
    "ROR": "name matching (scripts/match_wikidata.py, live only for new partners)",
    "Wikidata": "ROR id, city population, founding, coordinates",
    "OpenAlex": "5-year papers, keyword matches",
    "Wikipedia": "university card",
    "Open-Meteo Archive": "semester climate normals",
    "Open-Meteo Air": "60-day air quality",
    "USGS": "earthquakes within 100 km",
    "Nominatim": "fallback geocoding (only when no coordinates exist)",
}

# --- Semesters (month numbers) ----------------------------------------------------------
SEMESTERS = {"Fall": (9, 12), "Spring": (2, 6)}   # spec: Fall = Sep-Dec, Spring = Feb-Jun
SEMESTER_YEAR = 2027                               # term 27S -> holidays for 2027
CLIMATE_YEARS = 3                                  # normals over the last 3 full years
AQ_PAST_DAYS = 60
QUAKE_RADIUS_KM = 100
QUAKE_YEARS = 5
QUAKE_MIN_MAG = 4.5
ACADEMIC_YEARS = 5                                 # OpenAlex window: this year and the 4 before

# --- Yonsei eligibility (OIA outbound page, per spec; re-verify each term) -----------------
MIN_SEMESTERS = 2
MIN_CGPA = 2.8                                     # out of 4.3
TOEFL_MIN = {"humanities_social": 79, "science_engineering_other": 68, "graduate": 100}
PLACEMENT_MAX = {"English": 320, "Non-English": 140}  # GPA pct x2 + TOEFL / GPA pct + certificate

# --- Competitiveness (rough signal; cut-offs are not published) ----------------------------
TIER_SAFE = 0.80          # placement share at or above this -> "safe"
TIER_MATCH = 0.62         # at or above this -> "match"; below -> "reach"
QUOTA_BONUS = {"big": 0.08, "small": -0.08}  # quota >= 4 is easier, quota <= 1 is harder
TOEFL_MARGIN_PER_PT = 0.004                  # each TOEFL point above the host minimum, max +0.08

# --- Budget pillar ---------------------------------------------------------------------
BUDGET_ZERO_AT = 1.5      # spec: 100 at <= budget, linear to 0 at 1.5x budget

# --- Academic pillar -------------------------------------------------------------------
ACADEMIC_SPLIT = (0.6, 0.4)  # spec: 60% percentile of keyword papers, 40% percentile of share

# --- Lifestyle pillar ------------------------------------------------------------------
TEMP_PENALTY_PER_C = 7.0     # each degree from your ideal costs 7 points (14 C off = 0)
RAIN_FREE_DAYS = 8           # up to 8 rainy days a month is normal
RAIN_PENALTY_PER_DAY = 2.0
RAINY_DAY_MM = 1.0           # WMO convention: >= 1 mm counts as a rainy day
CITY_BANDS = (200_000, 1_000_000)  # small < 200k <= medium < 1M <= big
CITY_FIT = {0: 100, 1: 55, 2: 15}  # score by how many size bands away you are
LANG_MISMATCH = 35           # daily life in a language you don't speak
HOMICIDE_PENALTY = 12.0      # per homicide per 100k (8.3+ -> 0)
QUAKE_LOG_PENALTY = 25.0     # 100 - 25*log10(1 + count): 0 -> 100, 10 -> 74, 100 -> 50
AQI_GOOD, AQI_ZERO = 50, 150
BREAKS_BASE, BREAKS_PER_LONG_WEEKEND = 30, 15
CAMPUS_COUNTRY_SPLIT = (0.6, 0.4)  # spec: university = 0.6 campus factors + 0.4 country factors
NEUTRAL = 50.0               # score used for "no data" entries from country_overrides.yaml

# --- Plan --------------------------------------------------------------------------------
SHORTLIST = 30               # campus-level APIs run only for the top 30 by cheap factors
HEDGE_WINDOW = 10            # 2nd choice prefers another country if within 10 points of 1st
TOSS_UP = 5                  # 1st vs 2nd gap under 5 points = toss-up
MAX_LIST = 25                # Yonsei preference list holds 1-25 universities
MIN_SAFE = 3                 # keep at least 3 "safe" entries in the list when possible
