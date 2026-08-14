# Urban Mobility & Accessibility Intelligence Platform

A Snowflake + dbt + Airflow + Power BI decision-support system that scores
every 500m of Hyderabad, India on real transit, healthcare, and education
accessibility — built entirely on public open data (OpenCity/HMRL/TGSRTC
GTFS, OpenStreetMap, WorldPop), with no fabricated data, sources, or results
anywhere in the pipeline.

**Status: complete**, 8-week part-time build (see [`docs/roadmap.md`](docs/roadmap.md)
for the week-by-week plan this followed). Every number quoted below came
from an actual query against the live Snowflake warehouse — see the phase
reports linked throughout for the receipts.

## The question this answers

*"Which parts of Hyderabad are underserved by public transport and
essential services, and where would a new stop help the most people?"*

See [`docs/impact_and_use_cases.md`](docs/impact_and_use_cases.md) for who
would actually use this and what it can (and can't) honestly claim.

## Live data preview

**[Mobility Control Tower — live data preview](powerbi/documentation/data_preview_snapshot.html)**
(also published as a Claude artifact) — a browser-rendered proof that the
Snowflake marts are dashboard-ready, built from a real export of all 4,920
grid cells. This is not the Power BI dashboard itself (Power BI Desktop is
a native app outside this environment's reach) — see
[`docs/powerbi_setup.md`](docs/powerbi_setup.md) to build that.

## Headline results (real, from the last full pipeline run)

| Metric | Value |
|---|---|
| Population within 500m of a transit stop | **71.0%** |
| Population within 1km | **96.4%** |
| Population-weighted accessibility (0-100) | **50.1** ("Moderate") |
| Real mobility deserts (score<20 **and** high population) | **14 zones, 42,687 people** |
| Cells merely *scoring* "Mobility Desert" (population not factored in) | 1,607 — most are low-population fringe, not underserved communities |

Full breakdown: [`docs/phase8a_business_questions_report.md`](docs/phase8a_business_questions_report.md).

## Architecture

```
Real sources (OpenCity CKAN, Overpass, WorldPop)
        │
        ▼
Python ingestion (ingestion/) ── data/raw/ (local, no S3/AWS)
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
sql/business_questions/ (15 answered) ── Power BI (docs/powerbi_setup.md)
```

Orchestrated end-to-end by Airflow (`airflow/dags/urban_mobility_pipeline.py`,
12 tasks, `@weekly`) running each step inside this project's own Docker
image (`Dockerfile`) via `docker-compose.yml` — run twice for real in
Week 7, 24/24 task instances succeeded both times.

## Data sources (all real, all verified — see `docs/data_inventory.md`)

| Source | What | Records |
|---|---|---|
| HMRL Metro GTFS (via OpenCity) | 3 metro lines | 705 stops, 61,236 stop_times |
| TGSRTC Bus GTFS (via OpenCity) | State-wide bus network, filtered to Hyderabad | 5,028 raw → 2,775 in-city stops, 1.19M stop_times |
| OpenStreetMap (Overpass) | Hospitals, clinics, schools*, colleges, transit infra | 10,191 features (5/7 categories; `schools`/`railway_stations` blocked by public server capacity) |
| WorldPop 2020 | Population, 1km resolution (switched from planned 100m — see `docs/data_inventory.md` for why) | 1,876 pixels, ≈8.71M people in bbox |
| UDISE+ 2024-25 (via OpenCity) | School attributes, **no coordinates** | 3,181 schools, ward-level only |
| GHMC boundaries (via OpenCity) | 2022 ward/zone/boundary KML | derives the Hyderabad bbox used everywhere |

\* still pending — see the education-access caveat in `docs/methodology.md`.

## Repo map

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

## Run it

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
# Run snowflake/01_database.sql ... 04_warehouse.sql in Snowsight first (see docs/phase3_week3_snowflake_report.md)
python -m src.warehouse.load_raw   # loads data/raw/ into Snowflake RAW
scripts/run_dbt.sh build           # staging -> dimensions -> facts -> marts, + tests
```

**Airflow (orchestrates all of the above):**
```bash
docker build -t urban-mobility-pipeline:latest .
docker compose up -d
# open http://localhost:8080 (admin/admin), unpause + trigger urban_mobility_pipeline
```

**Power BI:** follow [`docs/powerbi_setup.md`](docs/powerbi_setup.md) — connects
live to `ANALYTICS.MART_*`, includes all 21 DAX measures and page-by-page
build instructions.

## Methodology, limitations, and what this is NOT

[`docs/methodology.md`](docs/methodology.md) is the canonical reference:
the 500m-grid-not-wards choice, the accessibility scoring formula (and the
real population-conservation bug caught and fixed in Week 4), the mobility
desert definition, and — importantly — an explicit list of what this
project does not claim: not real-time, not a ridership/demand model, not an
official index.

## Documentation index

| Doc | What |
|---|---|
| `docs/data_inventory.md` | Every source, verified URL, real schema (Phase 1) |
| `docs/roadmap.md` | The 8-week plan this build followed |
| `docs/methodology.md` | Scoring, grid, mobility-desert definition, limitations |
| `docs/impact_and_use_cases.md` | Who'd use this, what it can/can't claim |
| `docs/phase2_ingestion_report.md` … `phase8a_business_questions_report.md` | Per-week reports with real run results |
| `docs/powerbi_setup.md` | Power BI connection + DAX + page build guide |

## Stack

Python (ingestion, validation, warehouse loading) · Snowflake (warehouse) ·
dbt (transformation + tests) · Apache Airflow (orchestration, local via
Docker Compose) · Power BI (dashboard) · pytest (32 tests). No AWS/S3
anywhere — raw storage is local filesystem throughout, a deliberate scope
cut (`docs/roadmap.md`), not a limitation of the design (`src/utilities/storage.py`
has an S3 path ready if that ever changes).
