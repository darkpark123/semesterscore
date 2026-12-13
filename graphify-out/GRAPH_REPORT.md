# Graph Report - semesterscore  (2026-12-13)

## Corpus Check
- Corpus is ~11,377 words - fits in a single context window. You may not need a graph.

## Summary
- 260 nodes · 452 edges · 21 communities (15 shown, 6 thin omitted)
- Extraction: 73% EXTRACTED · 27% INFERRED · 0% AMBIGUOUS · INFERRED: 123 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- API Fetchers and Fan-out
- CLI, UI and Profile Schema
- Scoring Core and Academics
- Fetch Orchestration
- Partner Data Loading
- Lifestyle Factors
- Wikidata Matching
- World Bank Indicators
- Budget Pillar
- Eligibility Filters
- Placement and Competitiveness
- Countries GraphQL
- Public Holidays
- ROR Name Matching
- Wikipedia Cards
- Config Constants

## God Nodes (most connected - your core abstractions)
1. `Profile` - 28 edges
2. `request_json()` - 20 edges
3. `Factor` - 19 edges
4. `score_all()` - 19 edges
5. `World` - 16 edges
6. `Result` - 14 edges
7. `country_rows()` - 13 edges
8. `main()` - 13 edges
9. `main()` - 12 edges
10. `gather()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `all_countries()` --calls--> `request_json()`  [INFERRED]
  apis/countries.py → http.py
- `public_holidays()` --calls--> `request_json()`  [INFERRED]
  apis/holidays.py → http.py
- `match()` --calls--> `request_json()`  [INFERRED]
  apis/ror.py → http.py
- `_call()` --uses--> `ApiError`  [INFERRED]
  apis/wikidata.py → http.py
- `_call()` --calls--> `request_json()`  [INFERRED]
  apis/wikidata.py → http.py

## Import Cycles
- None detected.

## Communities (21 total, 6 thin omitted)

### Community 0 - "API Fetchers and Fan-out"
Cohesion: 0.07
Nodes (36): Any, mean_aqi(), Open-Meteo: semester climate normals (Archive API) and recent air quality (Air…, Return {"Fall": {"temp_c", "rainy_days"}, "Spring": {...}} over the last 3 full…, Average US AQI over the past 60 days (hourly values)., semester_normals(), Frankfurter (ECB reference rates): KRW vs destination currencies, 30-day trend., Return {currency: {latest, avg30, trend_pct}} for supported currencies (others… (+28 more)

### Community 1 - "CLI, UI and Profile Schema"
Cohesion: 0.09
Nodes (38): BaseModel, cache_resource, fmt(), main(), Terminal version (and stage fallback if the UI breaks). python -m…, Figure, model_validator, Path (+30 more)

### Community 2 - "Scoring Core and Academics"
Cohesion: 0.10
Nodes (32): academic_factors(), Academic pillar: research-strength proxy from OpenAlex. Does NOT confirm course…, counts = {slug: (n_interest, n_total)} for the candidate set. Score = 60%…, budget_factor(), 100 if the estimate fits the budget, falling linearly to 0 at 1.5x budget., combine(), Factor, percentiles() (+24 more)

### Community 3 - "Fetch Orchestration"
Cohesion: 0.14
Nodes (24): overrides(), Country overrides for places the APIs don't cover (Taiwan, 'Other' programmes)., {country name: {code, currency, languages, no_data: [...]}} from…, campus_coords(), campus_data(), country_data(), gather(), match_ids() (+16 more)

### Community 4 - "Partner Data Loading"
Cohesion: 0.16
Nodes (17): fetch_partners(), Yonsei OIA partner list: public JSON on GitHub (never scrape oia.yonsei.ac.kr)., Return the raw JSON document: {generated_at, source, schema_version,…, _from_csv(), load_partners(), num(), Partner, Exception (+9 more)

### Community 5 - "Lifestyle Factors"
Cohesion: 0.13
Nodes (20): clamp(), air_factor(), breaks_factor(), city_band(), city_factor(), climate_factor(), homicide_factor(), language_factor() (+12 more)

### Community 6 - "Wikidata Matching"
Cohesion: 0.17
Nodes (17): _call(), city_info(), _claims(), clean_name(), facts(), _get(), name_variants(), _places() (+9 more)

### Community 7 - "World Bank Indicators"
Cohesion: 0.32
Nodes (7): homicide_rates(), indicator(), price_levels(), World Bank indicators, batched across countries. PA.NUS.PPPC.RF (price level…, Return {ISO2: (most recent non-empty value, year)} for one indicator., Price level ratio = PPP factor / market FX (1.0 = US prices). {ISO2: (ratio,…, Intentional homicides per 100,000 people. {ISO2: (rate, year)}.

### Community 8 - "Budget Pillar"
Cohesion: 0.33
Nodes (5): estimate_cost(), fx_note(), Budget pillar: relative cost-of-living estimate from World Bank price levels., What your usual Seoul spending would cost there: spend x (destination / Korea…, Timing note only (not part of the cost): KRW today vs its 30-day average.

### Community 9 - "Eligibility Filters"
Cohesion: 0.33
Nodes (5): check(), profile_blockers(), Hard filters. Every exclusion records a human-readable reason, so the app can…, Return (reasons this partner is filtered out, warnings to show if it is kept)., Yonsei-wide rules that block every application (not specific to one host).

### Community 10 - "Placement and Competitiveness"
Cohesion: 0.33
Nodes (5): competitiveness(), placement(), Yonsei placement score and a rough competitiveness signal (cut-offs are NOT…, Tag reach / match / safe from your placement share, the host's quota and TOEFL…, English track: GPA percentile x2 (max 200) + TOEFL (max 120) = 320. Non-English…

### Community 11 - "Countries GraphQL"
Cohesion: 0.50
Nodes (3): all_countries(), Countries GraphQL API (countries.trevorblades.com): replaces REST Countries,…, Return {country name: {code, capital, currency, emoji, continent, languages[]}}…

### Community 12 - "Public Holidays"
Cohesion: 0.50
Nodes (3): public_holidays(), Nager.Date public holidays. Unsupported countries (TW, TH, MY ...) return None,…, Return [{"date": "2027-04-29", "name": ...}] of nationwide holidays, or None if…

### Community 13 - "ROR Name Matching"
Cohesion: 0.50
Nodes (3): match(), ROR (Research Organization Registry): match messy university names to a ROR id…, Return {"ror", "qid", "name"} for a confident match, else None.

### Community 14 - "Wikipedia Cards"
Cohesion: 0.50
Nodes (3): Wikipedia REST page summary: description, extract and thumbnail for the…, Title comes from Wikidata's enwiki sitelink, because Yonsei's names are…, summary()

## Knowledge Gaps
- **6 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ApiError` connect `API Fetchers and Fan-out` to `Fetch Orchestration`, `Partner Data Loading`, `Wikidata Matching`?**
  _High betweenness centrality (0.365) - this node is a cross-community bridge._
- **Why does `load_partners()` connect `Partner Data Loading` to `API Fetchers and Fan-out`, `Fetch Orchestration`?**
  _High betweenness centrality (0.313) - this node is a cross-community bridge._
- **Why does `request_json()` connect `API Fetchers and Fan-out` to `Partner Data Loading`, `Wikidata Matching`, `World Bank Indicators`, `Countries GraphQL`, `Public Holidays`, `ROR Name Matching`, `Wikipedia Cards`?**
  _High betweenness centrality (0.291) - this node is a cross-community bridge._
- **Are the 24 inferred relationships involving `Profile` (e.g. with `gather()` and `budget_factor()`) actually correct?**
  _`Profile` has 24 INFERRED edges - model-reasoned connections that need verification._
- **Are the 14 inferred relationships involving `request_json()` (e.g. with `mean_aqi()` and `semester_normals()`) actually correct?**
  _`request_json()` has 14 INFERRED edges - model-reasoned connections that need verification._
- **Are the 15 inferred relationships involving `Factor` (e.g. with `academic_factors()` and `budget_factor()`) actually correct?**
  _`Factor` has 15 INFERRED edges - model-reasoned connections that need verification._
- **Are the 11 inferred relationships involving `score_all()` (e.g. with `main()` and `gather()`) actually correct?**
  _`score_all()` has 11 INFERRED edges - model-reasoned connections that need verification._