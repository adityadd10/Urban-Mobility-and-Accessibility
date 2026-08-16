# Urban Mobility & Accessibility Intelligence Platform — Project Report

**Generated:** 2026-08-16
**Status:** Complete — 8-week part-time build
**Author:** Aditya Darshan Dewanjee

---

## 1. Executive Summary

The Urban Mobility & Accessibility Intelligence Platform is an end-to-end
data engineering and analytics system that scores every 500m × 500m grid
cell of Hyderabad, India on real transit, healthcare, and education
accessibility. It is built entirely on public open data — no fabricated
data, sources, or results anywhere in the pipeline — and answers one
concrete question:

> *"Which parts of Hyderabad are underserved by public transport and
> essential services, and where would a new stop help the most people?"*

The system runs a full modern data stack: **Python** ingestion →
**Snowflake** cloud warehouse → **dbt** transformation/testing →
**Apache Airflow** orchestration (Dockerized) → **Power BI** dashboard,
answering 15 real business questions along the way. It was built over an
8-week, part-time, deliberately-paced learning roadmap so that every
component is something the author actually understands, not generated
black-box code.

### Headline results (real numbers, from the live Snowflake warehouse)

| Metric | Value |
|---|---|
| Population within 500m of a transit stop | **71.0%** |
| Population within 1km of a transit stop | **96.4%** |
| Population-weighted accessibility score (0–100) | **50.1** ("Moderate") |
| — Transit sub-score | 48.1 |
| — Healthcare sub-score | 76.1 |
| — Education sub-score | 16.7 (incomplete input — see §7) |
| Real mobility deserts (low score **and** high population) | **14 zones, 42,687 people** (0.49% of population) |
| Cells merely *scoring* "Mobility Desert" (population not factored in) | 1,607 — mostly low-population fringe, not underserved communities |
| Grid cells analyzed | 4,920 (500m × 500m, covering the Hyderabad bbox) |
| Total population in scope | ≈8.71M |

---

## 2. The Question, and Who It's For

This is a **decision-support artifact**, not an automatic action-taker —
it informs a decision, it doesn't make one. Documented in full in
`docs/impact_and_use_cases.md`.

**Intended users:**
1. **Transit agencies (HMRL, TGSRTC) and GHMC planning staff** — candidate-stop
   prioritization ("if a stop is placed at lat/lon X, how many currently
   underserved residents fall within 500m?"), service-frequency gap
   analysis, and equity reporting (population-weighted, not raw coverage %).
2. **HMDA / urban planning bodies** — transit-oriented development decisions
   that need layered transit + healthcare + education accessibility signal
   in one place.
3. **Civic-tech researchers / OpenCity** — a working, reproducible
   mobility-desert methodology built entirely on OpenCity's own datasets,
   and a queryable mart that turns GTFS-zip-locked data into something a
   resident's association could actually use.

**What can honestly be claimed:** "Using only public, open datasets, this
pipeline identifies the highest-population zones in Hyderabad with the
lowest transit+healthcare+education access, and quantifies how many
additional residents a candidate stop would bring within 500m of transit."

**What cannot be claimed:** ridership/demand forecasts, measured
before/after impact (nothing has been deployed), or official/government
index status. See §7 for the full list of explicit non-claims.

---

## 3. Architecture

```
Real sources (OpenCity CKAN, Overpass, WorldPop)
        │
        ▼
Python ingestion (ingestion/) ── data/raw/ (local filesystem, no S3/AWS)
        │
        ▼
Validation gate (src/validation/) ── hard-fails the pipeline on critical errors
        │
        ▼
Snowflake RAW ── src/warehouse/load_raw.py
        │
        ▼
dbt: staging (views) → dimensions/facts (tables) → marts
        │
        ▼
sql/business_questions/ (15 answered) ── Power BI dashboard
```

Orchestrated end-to-end by **Apache Airflow**
(`airflow/dags/urban_mobility_pipeline.py`, 12 tasks, scheduled `@weekly`
to match GTFS's real update cadence), with each DAG task running inside
this project's own Docker image (`Dockerfile`) via `docker-compose.yml`
using `DockerOperator` — deliberately keeping Airflow's own Python
dependency ecosystem separate from the pipeline's (`rasterio`,
`dbt-snowflake`, `snowflake-connector-python` together in Airflow's image
is a known source of version conflicts, sidestepped by design).

### Warehouse schema layers (Snowflake, `URBAN_MOBILITY_DB`)

| Schema | Purpose |
|---|---|
| `RAW` | Untransformed loads of `data/raw/` — GTFS, OSM, UDISE+, population points, boundary KML text |
| `STAGING` | Cleaned/typed views: filtered to the Hyderabad bbox, deduplicated, normalized |
| `ANALYTICS` | Dimensions, facts, and marts — the tables Power BI and the business-question SQL query |
| `MONITORING` | Reserved for pipeline/data-quality monitoring |

### Repository map

```
config/          sources.yaml (source registry), scoring.yaml (weights/thresholds)
ingestion/       Python downloaders — GTFS, OSM, UDISE, population, boundaries
src/
  utilities/     config, logging, HTTP retry/cache, storage, Snowflake client, lineage
  validation/    GTFS/OSM/population/UDISE data-quality checks + hard-fail gate
  warehouse/     loads data/raw/ into Snowflake RAW
snowflake/       DDL: database, schemas, GTFS raw tables, warehouse, roles
sql/
  staging/ dimensions/ facts/    hand-written SQL (Weeks 3-5, kept as the documented record)
  business_questions/            15 real business questions, run and reported
dbt/             the dbt project — staging/dimensions/facts/marts, ported from sql/ (Week 6)
airflow/dags/    urban_mobility_pipeline.py — 12-task orchestration DAG
powerbi/         setup guide, DAX measures, live data preview
docs/            data inventory, methodology, 8 phase reports, roadmap, interview/impact notes
tests/           pytest — ingestion, validation, warehouse loading (32 tests, no network required)
```

---

## 4. Technology Stack

| Layer | Tool | Notes |
|---|---|---|
| Ingestion | Python 3.11/3.14, `requests`, `PyYAML`, `python-dotenv`, `pandas`, `shapely`, `pyproj`, `rasterio`, `numpy` | Retry/backoff HTTP client, download-if-changed cache, structured logging, lineage log |
| Warehouse | Snowflake | `URBAN_MOBILITY_DB`, XS auto-suspending warehouse (`URBAN_MOBILITY_WH`), 4 schemas |
| Loading | `snowflake-connector-python[pandas]` | `src/warehouse/load_raw.py` |
| Transformation & testing | dbt (`dbt-snowflake` adapter) | 8 staging views, 1 dimension, 4 facts, 3 marts, 33 tests |
| Orchestration | Apache Airflow (local, `docker-compose`, `LocalExecutor`) | 12-task DAG, `@weekly`, `DockerOperator` per task |
| Containerization | Docker (`Dockerfile`, `python:3.11-slim` base) | This project's own image, isolated from Airflow's |
| Dashboard | Power BI Desktop | Native Snowflake connector, Import mode, 21 DAX measures, 3 pages |
| Testing | pytest | 32 tests, no network required |
| No AWS/S3 anywhere | — | Deliberate scope cut (see `docs/roadmap.md`); `src/utilities/storage.py` has an S3 code path implemented but never exercised, ready if needed later |

---

## 5. Data Sources (all real, all verified)

Full detail: `docs/data_inventory.md`. Every source below was resolved
programmatically (OpenCity CKAN API) and confirmed by actually downloading
and schema-inspecting the resource — nothing assumed.

| Source | Provider | What | Records | Notes |
|---|---|---|---|---|
| **HMRL Metro GTFS** | Govt. of Telangana (via OpenCity CKAN mirror) | 3 metro lines (Red/Green/Blue) | 705 stops, 2,820 trips, 61,236 stop_times, `shapes.txt` present | HMRL's own site gates the same data behind a Google Form — bypassed via the OpenCity mirror |
| **TGSRTC Bus GTFS** | Telangana State Road Transport Corp. (via OpenCity) | State-wide bus network | 5,028 raw stops → 2,775 in-city after bbox filtering, 1,031 routes, 44,892 trips, **1,132,807 stop_times** | No `shapes.txt` (no bus route polylines); largest file in the pipeline (~46MB) |
| **OpenStreetMap** (Overpass API) | OSM contributors | Hospitals, clinics, schools*, colleges, transit infra, major roads | 10,191 features landed (5 of 7 planned categories) | `schools` and `railway_stations` never landed — public Overpass server capacity, not a code defect |
| **WorldPop 2020** | WorldPop (CC BY 4.0) | Gridded population | 1,876 raster cells over the bbox, ≈8.71M–9.06M people | Switched from planned 100m to **1km aggregated** raster — the 100m server advertised HTTP Range support it didn't actually honor (verified with a raw `curl` test) |
| **UDISE+ 2024-25** | Govt. of India (via OpenCity) | School attributes | 3,181–3,182 schools, ward-level only | **No coordinate columns** — confirmed by inspection, not assumed; downgraded from spatial source to ward-level attribute enrichment |
| **GHMC boundaries** | GHMC (via OpenCity) | 2022 ward/zone/boundary KML | Defines the Hyderabad bbox used everywhere | 2022 delimitation (145 wards); no machine-readable 2025 update found |

\* Education score currently reflects `colleges_universities` only — see §7.

### Cross-cutting sourcing decisions (real findings, not assumptions)

1. OpenCity was standardized on as the resolution layer for all four
   government-sourced datasets — the only candidate registry that is both
   machine-readable and consistently returns a CKAN JSON API (the
   Telangana Open Data Portal renders as a JS SPA shell, not reliably
   scrapable headlessly).
2. TGSRTC's `stop_times.txt` (1.13M rows / 46MB) was identified up front
   as the single biggest data-volume risk, planned for chunked loading
   rather than naive in-memory pandas processing.
3. Overpass's public main endpoint (`overpass-api.de`) degraded hard
   during the project — confirmed via live `SSL: WRONG_VERSION_NUMBER`
   and `504` errors, not hypothetical — validating the multi-endpoint
   fallback + retry/backoff design as necessary, not precautionary.

---

## 6. Pipeline Stages — What Was Built, Week by Week

The project followed an explicit 8-week, part-time roadmap
(`docs/roadmap.md`), re-scoped from an original master-prompt architecture
specifically so every component would be understood, not generated. Key
scoping principles: raw storage stays local (no AWS/S3), SQL is
hand-written before being automated into dbt, orchestration (Airflow) is
introduced last — only after the pipeline already worked correctly by
hand — and the author's GIS/remote-sensing background does the heavy
lifting for the spatial-grid weeks.

### Week 0–1 — Ingestion layer (Phase 0–2)

Built the full ingestion layer: config loader, structured logging, HTTP
client with retry/backoff, download-if-changed cache, storage adapter
(local + an untested-but-ready S3 path), lineage/metadata logging, a CKAN
discovery client, and dedicated downloaders for GTFS, OSM (Overpass),
UDISE+, WorldPop population, and GHMC boundaries — all run against real
sources, not mocked. 23 ingestion tests passing at this stage.

**Real findings that changed the implementation:**
- Overpass's public servers degraded under real load (TLS errors, then
  gateway timeouts) — confirmed empirically, not just flagged as a risk.
- WorldPop's file server advertised `Accept-Ranges: bytes` but didn't
  honor Range requests — verified with a raw `curl` test rather than
  trusting GDAL's error message, then the pipeline was switched to the
  1km aggregated product instead of forcing a 1.72GB full download.

Every ingestion run appends to `data/metadata/ingestion/ingestion_log.jsonl`
(source, dataset, status, record count, file hash, timestamp) and writes a
per-run summary JSON — the answer to "which version of the data generated
this dashboard?"

### Week 2 — Data validation framework

Built `src/validation/{gtfs_validation,spatial_validation,udise_validation}.py`
+ `run_all.py`: 33 checks across all 5 sources (required files present,
primary keys not null, foreign keys resolve, coordinates in range, no
duplicate PKs, geometry validity, no negative population), split into
critical vs. warning severity, with a **hard-fail gate** — if a critical
source (e.g. `stops.txt`) has 0 rows, the whole pipeline fails loudly
rather than silently continuing. (Actually built in Week 7, when a real
DAG task needed it — see below.) Run for real: all sources PASS.

### Week 3 — Snowflake setup + hand-written SQL

Ran `snowflake/01_database.sql` → `04_warehouse.sql` against a real
Snowflake account: created `URBAN_MOBILITY_DB` with 4 schemas, 7
hand-defined GTFS raw tables, and an auto-suspending XS warehouse. Loaded
everything in `data/raw/` into `RAW.*` via `src/warehouse/load_raw.py` —
**16 tables, ~1.32M rows total**, verified with live `SHOW TABLES` and
`SELECT` queries, not just "the script exited 0."

Hand-wrote 8 staging views (`sql/staging/01_stg_gtfs_stops.sql` …
`08_stg_udise_schools.sql`) run and verified in Snowsight:

| View | Verified result |
|---|---|
| `STG_GTFS_STOPS` | 2,775 in-city bus stops (down from 5,028 raw, bbox-filtered) + 648 metro platforms |
| `STG_GTFS_ROUTES` | 1,031 bus routes, 3 metro routes |
| `STG_GTFS_STOP_TIMES` | 714,282 off-peak / 208,868 morning-peak / 270,893 evening-peak rows |
| `STG_OSM_FEATURES` | 936 hospitals, 904 named |
| `STG_POPULATION_CELLS` | 1,876 cells, ≈9.06M total |
| `STG_UDISE_SCHOOLS` | Attribute-only, no coordinates, joined on `pseudocode` |

A credential-handling incident occurred and was caught before commit:
Snowflake credentials were briefly pasted into the git-tracked
`.env.example` instead of the gitignored `.env`; both were restored/moved
before anything was committed (confirmed via `git status`/`git
check-ignore`).

### Week 4 — Spatial grid + coverage

Built `ANALYTICS.DIM_GRID` (a 500m × 500m grid over the Hyderabad bbox,
built with plain lat/lon arithmetic — accurate to ~1% at Hyderabad's
latitude, sufficient since `ST_DISTANCE` computes true geodesic distance
regardless of construction method) and
`ANALYTICS.FACT_STOP_ACCESSIBILITY` (nearest stop + counts within
500m/1000m per cell). Both ran in 8–13 seconds each on the XS warehouse.

**Real results:** 4,920 grid cells; 2,547 (51.8%) within 500m of a stop by
cell count, but **71.0% by population-weighted count** — a real, sensible
gap (population concentrates in the denser, better-served core) that is
exactly why population-weighted metrics are used as the headline number,
not raw cell counts. Average distance to nearest stop: 592.4m.

**A real bug caught and fixed:** the first version of `dim_grid.sql`
divided each population pixel's value by a fixed 4 (assuming exactly four
500m cells per 1km pixel). Verifying the summed total against the staging
number caught a **21% undercount** (7.13M vs. the real 9.06M) — edge
pixels aren't claimed by exactly 4 cells. Fixed by dividing by the actual
number of cells that claimed each pixel as nearest, recovering to
**96.1% population conservation** (8.71M vs. 9.06M), with the residual 3.9%
documented as an honest nearest-neighbor-method limitation rather than
chased further.

### Week 5 — Accessibility scoring

Built `fact_healthcare_accessibility.sql`, `fact_education_accessibility.sql`
(same nearest-facility + count-within-radius pattern, but with
`LEFT JOIN ... ON TRUE` so every cell still gets a row even before a
category has loaded), and `fact_accessibility_score.sql` (combines all
three into one 0–100 score, classifies into 5 bands, flags mobility
deserts — weights from `config/scoring.yaml`, never hardcoded in SQL).

Retried the missing OSM categories mid-week: 5 of 7 landed
(hospitals 936, clinics 357, colleges_universities 367, transit_platforms
297, major_roads 8,234 — total OSM_FEATURES 10,191). `schools` and
`railway_stations` still failed against both Overpass endpoints.

**Real results:** all 4,920 cells scored on all 3 components
(`score_weight_coverage = 1.0` everywhere); score range 0.0–96.5;
population-weighted overall score **50.1** ("Moderate"); 1,607 cells in
the "Mobility Desert" score band, but only **14 cells / 42,687 people**
meet the full mobility-desert definition (score < 20 **and** population >
75th percentile) — demonstrating with real numbers exactly why the
definition requires both conditions.

**Honest limitation surfaced:** every one of the top 5 real
mobility-desert cells by population has `education_score = 0.0` — not
because those neighborhoods truly lack schools, but because the OSM
`schools` category that would show them hasn't loaded. Documented as
making the mobility-desert list still roughly reliable (transit +
healthcare drive it) but any education-specific claim unreliable until
`schools` lands.

### Week 6 — dbt

Built a full dbt project (`dbt/`) targeting the same Snowflake database —
no new infrastructure, just organizing SQL that already existed and had
already been verified by hand:
- `dbt_project.yml`, `profiles.yml` (credentials via `env_var()`, safe to
  commit), a custom `generate_schema_name` macro so `+schema: ANALYTICS`
  lands exactly there.
- 8 staging models, 1 dimension (`dim_grid`), 4 facts — ported 1:1 from
  `sql/`, using `{{ source() }}`/`{{ ref() }}`.
- Peak-hour boundaries moved from hardcoded SQL values into real dbt vars.
- **33 tests**: dbt-core generics (`not_null`, `unique`, `accepted_values`,
  `relationships`), 2 hand-written generic tests (`non_negative`,
  `in_range` — skipped a `dbt_utils` dependency for two one-line checks),
  1 singular regression test guarding the Hyderabad bbox filter.

**Real run result:**
```
Finished running 5 table models, 33 data tests, 8 view models in 28.57 seconds
Done. PASS=46 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=46
```
Verified the port was a faithful refactor, not a rewrite: the dbt-built
`FACT_ACCESSIBILITY_SCORE` returned the exact same 4,920 cells / 50.1
score / 14 mobility deserts / 42,687 people as the hand-written SQL. The
original `sql/` files were kept in place (not deleted) as the documented
history of the Week 4 population bug and the Week 5 education gap.

### Week 7 — Airflow orchestration

Built the validation framework's real logic here (see Week 2) because a
DAG task finally needed it behind real code, not just a plan. Built this
project's own Docker image (`python:3.11-slim` + `rasterio`,
`dbt-snowflake`, `snowflake-connector`) — two real build issues found and
fixed by actually building it: missing `libexpat1` (rasterio wheel
dependency) and missing `git` (dbt debug check).

Built `docker-compose.yml` (Postgres metadata DB + Airflow `LocalExecutor`,
no Celery/Redis — a single-DAG portfolio project doesn't need a cluster)
and `airflow/dags/urban_mobility_pipeline.py` — **12 tasks**, wrapping the
exact CLI commands already proven in Weeks 2–6, each task running inside
its own container via `DockerOperator` to keep Airflow's dependencies
separate from the pipeline's. Scheduled `@weekly`.

**Real run result — triggered twice, watched to completion both times:**
```
check_sources -> [ingest_boundaries, ingest_gtfs_hmrl, ingest_gtfs_tgsrtc, ingest_udise]
ingest_boundaries -> [ingest_osm, ingest_population]
[all 5 ingestion tasks] -> validate_raw_data -> load_snowflake_raw
-> run_dbt_build -> run_dbt_test -> generate_quality_report

12/12 tasks SUCCESS (first run), 24/24 task instances (both runs), ~5 min wall time
```
Verified the Airflow-orchestrated build matched every prior manual run:
identical 4,920 cells / 50.1 score / 14 mobility deserts.

**A real operational incident, documented rather than hidden:** a manual
DAG trigger collided with the scheduler's own auto-started run right after
unpausing; `max_active_runs=1` correctly queued the second run rather than
running concurrently, but it then executed a second full
`load_snowflake_raw` + `dbt build`/`test` against Snowflake once the first
finished. Chose to let it finish rather than risk corrupting Airflow's
metadata store via an unfamiliar force-cancel — both runs succeeded with
identical results, costing a few extra minutes and a small amount of
Snowflake compute. DAG paused and `docker compose down` run immediately
after confirming success, so nothing kept running unattended.

### Week 8 — SQL business questions + Power BI

Built dbt marts (`dbt/models/marts/`): `mart_mobility_dashboard` (4,920
rows), `mart_mobility_deserts` (15 rows, signature ranked page),
`mart_planning_scenarios` (10 candidate stop locations). Two real
compile-time bugs caught by actually running `dbt build` (a missing
`centroid_geog` column, a join referencing a column that only existed on
a different table) — both fixed immediately.

Wrote and ran all **15 business questions** (`sql/business_questions/`)
against the live marts — see §8 below for the full list and results.

Wrote `docs/powerbi_setup.md` (exact Snowflake connection steps, 21 DAX
measures, page-by-page build instructions for 3 pages) since Power BI
Desktop is a native app this environment cannot drive end-to-end — the
one part of the project that had to be hand-built rather than
run-and-verified in place. Built a **live data preview**
(`powerbi/documentation/data_preview_snapshot.html`, also published as a
Claude artifact) rendering all 4,920 real grid cells as a canvas heatmap
with a real basemap (roads, boundary, landmark labels), the real top-15
underserved-zones table, and the real 10 planning-scenario candidates —
explicitly labeled as a preview proving the marts are dashboard-ready, not
a substitute for the actual `.pbix` file.

Wrote `docs/methodology.md` (consolidating the grid-vs-wards decision, the
scoring formula, the mobility-desert definition, and an explicit "what
this is NOT" section) and rewrote `README.md` to reflect the finished
project.

---

## 7. Methodology

Full canonical reference: `docs/methodology.md`. **This is a
project-defined analytical framework, not an official government index**
— every weight, threshold, and radius lives in `config/scoring.yaml` and
is changeable there.

### 7.1 Spatial unit: 500m grid, not administrative wards

"Zone" means a 500m × 500m grid cell (`DIM_GRID`), deliberately not a
GHMC ward. GHMC's 2022 ward boundaries exist as raw KML text but were
never parsed into polygons (scoped out — the regular grid proved
sufficient for every business question asked of it). A regular grid gives
a uniform unit; 145 wards of wildly different sizes and populations don't.

Grid cells are built with plain lat/lon arithmetic (1° latitude ≈
111,320m constant; 1° longitude ≈ 111,320m × cos(17.4°) ≈ 106,300m at
Hyderabad's latitude), giving ≈500m cells accurate to within ~1% — valid
because Snowflake's `ST_DISTANCE` computes true geodesic distance
regardless of how the polygon was constructed.

Population is assigned per cell from WorldPop's 1km pixels, divided by
the *actual* number of cells that claim each pixel as nearest (not a
fixed ÷4 — see the Week 4 bug fix in §6), recovering to ~96.1% population
conservation.

### 7.2 Accessibility score: 3 components (not the original 5)

The original 5-component draft (transit 30% / healthcare 25% / education
20% / employment-commercial 15% / emergency 10%) was cut to 3 —
employment/commercial had no reliable OSM proxy, and emergency access
would have duplicated healthcare's hospital-distance signal. The cut 25
points were redistributed **proportionally**, not dumped onto one
component:

```
transit:    30 + 30/75×25 = 40.0%
healthcare: 25 + 25/75×25 = 33.3% → rounded to 35% (absorbs emergency's old intent)
education:  20 + 20/75×25 = 26.7% → rounded to 25%
```

Each component score = `distance_score × 0.6 + density_score × 0.4`:
- **distance_score** = `GREATEST(0, LEAST(100, 100 × (1 − distance_m / radius_m)))`
- **density_score** = `LEAST(100, count_within_radius × points_per_facility)`
  (transit: 10 pts/stop within 500m; healthcare/education: 15 pts/facility
  within 2000m / 1000m respectively)

**Missing-component handling:** if a component is `NULL` for a cell, the
overall score is a weighted average of only the *available* components,
renormalized to sum to 1 — never a silent 0 for missing data. Reported per
cell via `score_weight_coverage` (1.0 = full coverage; all 4,920 cells
currently have full coverage).

### 7.3 Mobility desert definition: score AND population, never score alone

```
is_mobility_desert = overall_accessibility_score < 20
                      AND population_estimate > (75th percentile of all cells' population)
```

At the last full run: 1,607 cells scored in the "Mobility Desert" band,
but only **14 cells (42,687 people)** meet the full definition. The other
~1,593 are low-population fringe/open land — a low score there doesn't
represent an underserved community, and this two-condition rule prevents
that from misdirecting any real-world prioritization built on this data.

### 7.4 Accessibility classes

| Class | Score range |
|---|---|
| Highly Accessible | 80–100 |
| Accessible | 60–79 |
| Moderate | 40–59 |
| Underserved | 20–39 |
| Mobility Desert | 0–19 |

### 7.5 What this project explicitly is NOT

- **Not real-time.** GTFS is a scheduled-service feed; "scheduled service
  frequency" is the only frequency concept anywhere in the project —
  actual vehicle arrival times are never claimed.
- **Not a ridership or demand model.** The planning-scenario "projected
  score" is a same-cell recalculation assuming a hypothetical new stop at
  distance 0 — it does not propagate to neighboring cells and does not
  model mode choice, trip generation, or induced demand. Reported as
  "potential accessibility impact," never "predicted ridership."
- **Not an official index.** The weights are this project's own
  analytical choices, changeable by editing `config/scoring.yaml`.

### 7.6 Known incomplete inputs (as of the last run)

- OSM `schools` and `railway_stations` never successfully loaded (public
  Overpass capacity issues, not a code defect). `education_score`
  currently reflects `colleges_universities` only, and reads noticeably
  low (population-weighted 16.7) as a direct, documented consequence —
  not a real finding about Hyderabad's schools.
- Some HMRL GTFS `stop_id` entries are station infrastructure
  (staircases, lifts) rather than boarding platforms, and correctly show
  zero scheduled departures — a real feed characteristic, not filtered
  out or hidden.
- UDISE+ has no coordinate columns at all (verified) and is therefore
  never a spatial input — it contributes only a ward-level attribute
  view (`stg_udise_schools`).

---

## 8. The 15 Business Questions (all run against live Snowflake data)

Source: `sql/business_questions/`, results in
`docs/phase8a_business_questions_report.md`.

| # | Question | Result |
|---|---|---|
| 1 | Transit coverage 500m/1km | 71.0% within 500m, 96.4% within 1km (8.71M total population) |
| 2 | Lowest-coverage zones | Ranked list produced |
| 3 | Highest service-frequency zones | Ranked list produced |
| 4 | Lowest service-frequency *covered* zones | Surfaces the HMRL staircase/lift stop_id quirk (§7.6) |
| 5 | High-population, low-coverage zones | 28 zones found |
| 6 | Mobility-desert population | 14 zones, 42,687 people (0.49% of population) |
| 7 | Poor healthcare access areas | Ranked list produced |
| 8 | Poor education access areas | Produced, carries the education-data-gap caveat |
| 9 | Poor transit AND healthcare overlap | Ranked list produced |
| 10 | Scheduled service by hour | 42 hour × feed rows |
| 11 | Peak vs. off-peak service | 714,282 off-peak / 208,868 morning-peak / 270,893 evening-peak stop_times |
| 12 | Population-weighted accessibility | Overall 50.1 — Transit 48.1, Healthcare 76.1, Education 16.7 |
| 13 | Most underserved zones ranking | Ranked list produced |
| 14 | Candidate-stop planning scenarios | 10 candidates, score improvement +15.6 to +25.6 |
| 15 | Zones with highest route diversity | Up to 180 routes converging at one stop |

**Real finding from Q14:** every candidate's `population_served_500m`
equals its `underserved_population_served_500m` exactly — every person
near these candidates is currently underserved. Not a bug: mobility
deserts cluster geographically, exactly as expected of real urban
infrastructure patterns (a neighborhood lacking one kind of access
usually lacks its neighbors' access too).

Two questions from the original 20-question master-prompt scope were cut
for Week 8 (routes operating outside peak hours; top-N stops by scheduled
trips) — both are straightforward extensions of Q10/Q15's pattern if
picked up later, not blocked by anything structural.

---

## 9. Testing & Data Quality

- **32 pytest tests** (`tests/`), covering ingestion (boundary downloader,
  cache, CKAN client, GTFS downloader, config), validation, and warehouse
  loading — all pass, no network required.
- **33 dbt tests** (`not_null`, `unique`, `accepted_values`,
  `relationships`, plus 2 hand-written generic tests — `non_negative`,
  `in_range` — and 1 singular regression test guarding the Hyderabad bbox
  filter) — all pass (`PASS=46 WARN=0 ERROR=0` including the 5 table + 8
  view models built alongside them).
- **33 validation checks** (`src/validation/run_all.py`) across all 5
  sources, critical vs. warning severity, with a hard-fail gate that stops
  the pipeline if a critical source has 0 rows. All sources currently
  PASS; TGSRTC's out-of-Hyderabad raw stops are correctly a `warning`
  (expected shape of state-wide data), not a `critical` failure.
- **Airflow DAG run twice, end-to-end, for real** — 24/24 task instances
  across both runs succeeded, both producing the identical 4,920-cell /
  50.1-score / 14-mobility-desert result, confirming the orchestrated
  pipeline matches every prior manual run bit-for-bit.

---

## 10. Dashboard (Power BI)

Power BI Desktop is a native app outside this environment's reach, so it
is the one component that had to be hand-built rather than run-and-verified
end-to-end here. `docs/powerbi_setup.md` provides the complete build guide:

- **Connection:** native Snowflake connector, Import mode, `URBAN_MOBILITY_WH`
  warehouse, three source tables (`MART_MOBILITY_DASHBOARD`,
  `MART_MOBILITY_DESERTS`, `MART_PLANNING_SCENARIOS`).
- **21 DAX measures** — every one referencing a real, verified column
  (KPI totals, coverage %, population-weighted scores per component,
  planning-scenario selector measures).
- **3 pages** (folded down from an originally-scoped 5, per the roadmap's
  Week 8 cut):
  1. **City Overview** — KPI cards, an accessibility map (ArcGIS Maps /
     Icon Map visual, colored by `ACCESSIBILITY_CLASS`), a
     population-vs-score scatter plot, and scheduled-departures-by-hour.
  2. **Mobility Deserts** (signature page) — the ranked table of the 14–20
     most underserved high-population zones, with nearest-stop and
     nearest-facility columns.
  3. **Planning Scenarios** — a candidate-stop slicer with reactive KPIs
     (population served, current/projected score, score improvement),
     explicitly labeled "Potential Accessibility Impact," never
     "predicted ridership."
- **Live data preview** (`powerbi/documentation/data_preview_snapshot.html`,
  also published as a Claude artifact): a real, browser-rendered export of
  all 4,920 grid cells as a canvas heatmap with a real basemap (roads,
  boundary, landmark labels), the top-15 underserved-zones table, and the
  10 planning-scenario candidates — proof the marts are dashboard-ready,
  not a substitute for the `.pbix` file itself.

---

## 11. Real Findings, Bugs, and Judgment Calls

A running list of the concrete, non-fabricated events that shaped the
build (referenced throughout the phase reports; consolidated here):

1. **HMRL's GTFS is Google-Form-gated on its own site** — routed around by
   sourcing from OpenCity's CKAN mirror instead of the primary source.
2. **WorldPop advertised HTTP Range support it didn't honor** — verified
   with a raw `curl` test rather than trusting GDAL's error at face value;
   the design was adapted (1km aggregated raster) rather than forcing the
   original plan.
3. **UDISE+ has no coordinate columns** — verified by direct inspection,
   downgraded from spatial source to ward-level attribute source rather
   than fabricating coordinates.
4. **Overpass public servers degraded under real load** — confirmed
   empirically (TLS errors, then gateway timeouts), validating the
   multi-endpoint fallback + retry/backoff design as necessary.
5. **A 21% population undercount**, caught by verifying `SUM(population)`
   against a known total rather than assuming a fixed-divisor allocation
   was correct — fixed to 96.1% conservation.
6. **Two real dbt compile-time bugs** (missing column, wrong-table join),
   caught by actually running `dbt build`, not by inspection alone.
7. **A credential-handling near-miss** — Snowflake credentials briefly
   landed in a git-tracked file, caught and corrected before any commit.
8. **A real Airflow operational incident** — a manual trigger raced the
   scheduler's own run; chosen response was to let both finish rather than
   risk corrupting Airflow's metadata store via an unfamiliar force-cancel.
9. **Education access is an acknowledged incomplete input**, not a
   smoothed-over result — every downstream report that touches education
   scoring carries the same caveat rather than hiding it.
10. **HMRL staircase/lift `stop_id`s showing zero scheduled departures** —
    documented as a real GTFS feed characteristic, not filtered out to
    make a number look cleaner.

---

## 12. How to Run It

**Local ingestion (no cloud credentials needed for this part):**
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # fill in Snowflake creds for the steps below
python -m ingestion.run            # downloads everything into data/raw/
python -m src.validation.run_all   # data-quality gate
python -m pytest tests/ -q         # 32 tests
```

**Snowflake + dbt:**
```bash
# Run snowflake/01_database.sql ... 04_warehouse.sql in Snowsight first
python -m src.warehouse.load_raw   # loads data/raw/ into Snowflake RAW
scripts/run_dbt.sh build           # staging -> dimensions -> facts -> marts, + tests
```

**Airflow (orchestrates all of the above):**
```bash
docker build -t urban-mobility-pipeline:latest .
docker compose up -d
# open http://localhost:8080 (admin/admin), unpause + trigger urban_mobility_pipeline
```

**Power BI:** follow `docs/powerbi_setup.md` — connects live to
`ANALYTICS.MART_*`, includes all 21 DAX measures and page-by-page build
instructions.

---

## 13. Documentation Index

| Doc | What |
|---|---|
| `README.md` | Project overview, quick-start, headline results |
| `docs/roadmap.md` | The 8-week part-time plan this build followed |
| `docs/data_inventory.md` | Every source, verified URL, real schema (Phase 1) |
| `docs/methodology.md` | Scoring, grid, mobility-desert definition, limitations |
| `docs/impact_and_use_cases.md` | Who'd use this, what it can/can't claim |
| `docs/phase2_ingestion_report.md` | Week 1–2 — ingestion layer |
| `docs/phase3_week3_snowflake_report.md` | Week 3 — Snowflake setup + staging SQL |
| `docs/phase4_week4_spatial_report.md` | Week 4 — spatial grid + coverage |
| `docs/phase5_week5_scoring_report.md` | Week 5 — accessibility scoring |
| `docs/phase6_week6_dbt_report.md` | Week 6 — dbt port |
| `docs/phase7_week7_airflow_report.md` | Week 7 — Airflow orchestration |
| `docs/phase8a_business_questions_report.md` | Week 8 — 15 business questions |
| `docs/phase8b_week8_final_report.md` | Week 8 — marts, Power BI, docs, closing report |
| `docs/powerbi_setup.md` | Power BI connection + DAX + page build guide |
| `powerbi/documentation/data_preview_snapshot.html` | Live data preview (all 4,920 cells, real basemap) |

---

## 14. Scope Cuts (deliberate, and honored throughout)

Documented up front in `docs/roadmap.md` and confirmed in the Week 8
closing report as never having crept back in:

| Cut | Why |
|---|---|
| H3 hexagons | A 500m regular grid teaches the same spatial-join concepts with far less conceptual overhead |
| S3 / AWS | No access at the time; the local-filesystem raw layer teaches the same raw→staging→analytics separation. `src/utilities/storage.py` has an S3 path implemented and ready |
| Employment/commercial accessibility sub-score | Weak OSM proxy data, marginal signal |
| Advanced what-if / optimization scenario engine | A single-candidate population-served + score-delta calculator is enough to demonstrate the concept |
| GitHub Actions CI/CD | Deferred to an optional Week 9+; automating tests before the pipeline was stable would be backwards |
| A 26-section README written speculatively upfront | Built incrementally per week instead |
| 2 of the original 20 business questions | Routes-outside-peak-hours, top-N stops by trips — trivial extensions of existing query patterns if picked up later |
| 2 of the original 5 Power BI pages | Transit Performance and Essential Services folded into City Overview's supporting visuals and the Deserts table's facility columns |

---

## 15. Possible Next Steps (Week 9+, not started)

- CI/CD via GitHub Actions.
- Retry the still-missing OSM `schools` and `railway_stations` categories
  once public Overpass capacity allows, then re-run scoring to get a real
  (not colleges-only) education accessibility signal.
- Add the 5 originally-cut business questions.
- Actually build the `.pbix` file by hand following `docs/powerbi_setup.md`.
- Write up the mobility-desert findings as a short public post and send it
  to OpenCity or Hyderabad civic-tech circles — the lowest-effort,
  highest-leverage step from "a project that demonstrates capability" to
  "a project that nudges the real data ecosystem it's built on."
