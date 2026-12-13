# SemesterScore (Yonsei edition)

**"Given my budget, academic interests and preferences, which exchange destination should I apply to?"**

SemesterScore takes a Yonsei student's profile, filters Yonsei OIA's 270 partner universities down to the ones you
can actually apply to, scores each on **Budget, Academics and Lifestyle** using 11 keyless public API vendors, and produces
an **application plan**: a 1st choice, a hedged 2nd choice, a wildcard, and a full preference list of up to 25 with
reach/match/safe tags.

> Decision-support proxies from public data, not official rankings. Verify courses, eligibility and costs with Yonsei OIA.
> Partner data from the Yonsei OIA Exchange University Finder, term 27S. Always confirm with OIA.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run semesterscore/ui/app.py                                    # dashboard
python -m semesterscore.cli --profile profiles/frugal_engineer.yaml      # terminal version
python -m semesterscore.cli --profile profiles/culture_seeker.yaml --offline   # no internet needed
pytest -q                                                                # tests (network mocked)
```

Before a presentation: `python scripts/check_apis.py` (live check of every source) and
`python scripts/record_fixtures.py` (refresh the offline fixtures).

## APIs (all keyless)

| Vendor | Used for | Level |
|---|---|---|
| Yonsei OIA partner JSON (GitHub raw) | the 270 partner universities, requirements, deadlines | data |
| Countries GraphQL (trevorblades) | ISO code, currency, languages, flag | country |
| World Bank | price level (PPP ÷ exchange rate), homicides per 100k | country |
| Frankfurter (ECB) | KRW vs destination currency, 30-day trend | country |
| Nager.Date | public holidays → long weekends in the semester | country |
| ROR (Research Organization Registry) | matches Yonsei's anglicised names to a ROR id + Wikidata QID | university |
| Wikidata | QID, ROR id, city population, founding year, coordinates | university |
| OpenAlex | 5-year paper counts, keyword matches (via ROR) | university |
| Wikipedia | summary + thumbnail for the university card | university |
| Open-Meteo (Archive + Air Quality) | semester climate normals, 60-day AQI | campus |
| USGS | M4.5+ earthquakes within 100 km, 5 years | campus |
| Nominatim (OpenStreetMap) | fallback geocoding for campuses with no coordinates | campus |

Swaps found during the Step 0 verification: REST Countries now needs an API key → Countries GraphQL.
`PA.NUS.PPPC.RF` moved to the World Bank archives → computed as `PA.NUS.PPP / PA.NUS.FCRF`.
Wikidata SPARQL rate-limited us → batched `wbgetentities`. Yonsei's anglicised names ("Vrije University
Amsterdam") broke name search → ROR affiliation matching (265/270 matched, committed in `data/wikidata_ids.json`).

**OpenAlex budget:** without a key, OpenAlex gives ~1,000 calls/day per IP (shared with everyone on the same
Wi-Fi). SemesterScore needs ~10 per profile thanks to batching + a 6 h cache, and falls back to recorded fixtures
if the budget is gone. Run `scripts/record_fixtures.py` the morning of the demo.

## How a score is made

- **Hard filters** (with reasons, so "why not X?" works): undergrad/grad acceptance, GPA, TOEFL, semester offered,
  language track, UIC exclusivity, optional over-budget and language toggles. Major restrictions are a *warning*, not a filter.
- **Budget**: `usual spend × destination price level ÷ Korea price level`. 100 if within budget, linear to 0 at 1.5×.
- **Academics**: 60% percentile of keyword papers + 40% percentile of keyword share, within your candidates.
  A research-strength proxy that does **not** confirm course availability.
- **Lifestyle**: 0.6 × campus (climate fit, city size, air, seismic) + 0.4 × country (language, homicide rate, long weekends).
- **Final** = your pillar weights. Missing data → factor skipped, the rest reweighted, "degraded" badge.
- **Placement**: English track `GPA percentile × 2 + TOEFL` (/320); Non-English `GPA percentile + certificate` (/140).
  Reach/match/safe is a rough signal from placement share, quota and TOEFL margin; Yonsei publishes no cut-offs.

All thresholds and weights live in `semesterscore/config.py` with a comment explaining each.

## Layout

```
semesterscore/  config.py  http.py  fetch.py  cli.py
  apis/         one module per vendor
  data/         partners.py (load + coerce + schema check), overrides.py
  profile/      schema.py (pydantic)
  scoring/      eligibility, placement, budget, academics, lifestyle, engine (plan, hedging, toss-up, sensitivity)
  ui/app.py     Streamlit
data/           yonsei_partners_snapshot.json, wikidata_ids.json, country_overrides.yaml
profiles/       three FAKE example profiles
scripts/        check_apis.py, refresh_partners.py, match_wikidata.py, record_fixtures.py
fixtures/       recorded API responses for offline mode
docs/           architecture.md (mermaid API chain)
```

## Screenshots

_(add after the demo run: plan cards, university tab, compare radar, API health)_
