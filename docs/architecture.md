# SemesterScore architecture

## API chain (one slide)

```mermaid
flowchart LR
    P[Student profile<br/>YAML or sidebar] --> E{Hard filters<br/>eligibility.py}
    Y[(Yonsei OIA partner JSON<br/>GitHub raw · snapshot)] --> E

    subgraph Country["Once per country (~32)"]
        CG[Countries GraphQL<br/>currency · languages · flag]
        WB[World Bank<br/>price level · homicides]
        FX[Frankfurter<br/>KRW 30-day trend]
        ND[Nager.Date<br/>holidays → long weekends]
    end

    subgraph Uni["Per eligible university (batched 50/call)"]
        RR[ROR<br/>messy name → ROR id + QID<br/>pre-matched, committed]
        WD[Wikidata<br/>QID · ROR · city pop · coords]
        OA[OpenAlex<br/>5-yr papers · keyword matches]
    end

    subgraph Campus["Shortlist only (top 30, parallel)"]
        OM[Open-Meteo Archive<br/>semester climate]
        AQ[Open-Meteo Air<br/>60-day AQI]
        US[USGS<br/>M4.5+ within 100 km]
        NM[Nominatim<br/>fallback geocoding]
    end

    E --> Country --> S1[Cheap ranking]
    E --> Uni --> S1
    RR --> WD
    RR -- ROR id --> OA
    S1 --> Campus --> S2[Pillars<br/>Budget · Academics · Lifestyle]
    S2 --> PL[Application plan<br/>1st · 2nd hedge · wildcard · list of 25]
    PL --> UI[Streamlit / CLI]
    WD -- enwiki title --> WP[Wikipedia<br/>card + thumbnail]
    WP --> UI
```

## Layers

| Layer | Files | Touches the network? |
|---|---|---|
| HTTP | `semesterscore/http.py`: 6 h cache, 8 s timeout, 2 retries, health log, fixture record/replay | yes (only place) |
| APIs | `semesterscore/apis/*.py`: one small module per vendor | through `http.py` |
| Data | `semesterscore/data/partners.py` (load, coerce, schema check), `overrides.py` | snapshot file |
| Profile | `semesterscore/profile/schema.py` (pydantic + YAML) | no |
| Fetch | `semesterscore/fetch.py`: cheap-first fan-out, builds a `World` | yes |
| Scoring | `semesterscore/scoring/*.py`: pure functions of `World` + `Profile` | **no**, so sliders are instant |
| UI | `semesterscore/cli.py`, `semesterscore/ui/app.py` | no (reads `World`) |

## Scoring in one paragraph

Hard filters remove universities you can't apply to and record why. Every remaining university gets three pillars.
**Budget** (country-level): your usual Seoul spend × (destination price level ÷ Korea's) vs your budget.
**Academics** (university-level): the percentile of keyword papers (60%) plus the percentile of keyword share (40%) among your candidates.
**Lifestyle**: 0.6 × campus factors (climate, city size, air, seismic) + 0.4 × country factors (language, homicide rate, long weekends).
Final = your pillar weights. Any missing input becomes "no data": the factor is skipped and the rest reweighted, and the card shows a *degraded* badge.

## Resilience

1. Live call fails → the last recorded fixture for that exact request is used (health panel shows `fixture`).
2. No fixture either → the factor is `None` → reweighted away, badge shown.
3. `--offline` / sidebar toggle → never touches the network; dates are pinned to the recording day so fixture keys match.
4. Partner JSON schema changes → clear message, fall back to the committed snapshot, then `data/partners_yonsei.csv`.
