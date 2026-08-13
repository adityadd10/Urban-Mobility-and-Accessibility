# 8-Week Learning Roadmap — Urban Mobility & Accessibility Intelligence Platform

Re-scoped from the original master-prompt architecture for **part-time, ~2-month
delivery alongside other commitments**, with the explicit goal that every piece
built is something you actually understand, not generated magic. Pacing assumes
a handful of focused sessions per week, not full-time work.

**Update (2026-08-13):** confirmed stack — no AWS/S3 anywhere, Snowflake is
the one and only warehouse, SQL/dbt do the transformation work, Power BI is
the dashboard. That removes a step from the original version of this plan
(there's no more "DuckDB first, then swap to Snowflake later" detour) —
Snowflake shows up from Week 3 onward, since you already have access and
it's the tool that's actually resume-relevant here.

## Principles used to cut scope

1. **Raw storage local, warehouse is Snowflake — no AWS/S3 anywhere.** The
   `data/raw/` filesystem layer you already have stays exactly as it is
   (that's what "local-first" meant, and it isn't changing). What's cut is
   the idea of a *separate local warehouse* (DuckDB) before Snowflake —
   since you already have Snowflake access, every SQL step from Week 3
   onward runs there directly. One fewer tool to learn, and the SQL you
   write is immediately the SQL that ends up in the portfolio.
2. **Hand-write SQL before automating it.** dbt is introduced only after you've
   written the staging/fact/mart SQL yourself by hand, in a Snowflake
   worksheet, and understand why each query looks the way it does. dbt then
   becomes "a tool that organizes SQL I already understand," not a black box.
3. **Orchestration last, not first.** Airflow is introduced only after the
   pipeline already runs correctly step-by-step from the command line — you're
   learning to *schedule and monitor* known-good logic, not debugging Airflow
   and the pipeline at the same time.
4. **Your GIS background does the heavy lifting in Weeks 4–5.** Grids, distance
   joins, and coverage analysis are things you already understand conceptually
   from remote sensing / spatial analysis — Snowflake's `GEOGRAPHY` type and
   `ST_DISTANCE`/`ST_DWITHIN` functions are the same ideas you already know,
   just expressed in SQL instead of a desktop GIS tool.
5. **No cloud storage (S3).** You don't have AWS access, and adding it
   wouldn't teach you anything the local-filesystem raw layer doesn't already
   teach. `src/utilities/storage.py` already has the S3 path built and ready
   to switch on if that ever changes — nothing to redo later.

## Explicitly cut / deferred (not because they're unimportant, but because they add complexity without adding learning for you right now)

| Cut | Why |
|---|---|
| H3 hexagons | 500m regular grid teaches the same spatial-join concepts with far less conceptual overhead |
| S3 / AWS | No current access; local filesystem raw layer teaches the same "raw → staging → analytics" separation |
| Employment/commercial accessibility sub-score | Weak OSM proxy data, marginal signal, not worth the extra week |
| Advanced what-if / optimization scenario engine | A single-candidate "population served + score delta" calculator is enough to demonstrate the concept |
| GitHub Actions CI/CD | Optional Week 9+ add-on once the pipeline is stable — automating tests before the tests exist is backwards |
| Full 26-section README | Built incrementally per week, not written speculatively upfront |

---

## Full end-to-end flow (target state, Week 8)

```
REAL SOURCES (OpenCity CKAN, Overpass, WorldPop)
        │
        ▼  [Weeks 1-2 — DONE / hardening]
Python ingestion (ingestion/*)  →  data/raw/ (local filesystem, no S3)
        →  validation gate (src/validation/*)
        │
        ▼  [Week 3]
Snowflake URBAN_MOBILITY_DB.RAW  ←── Python loader (raw files → RAW tables)
        ←── hand-written SQL (sql/staging/*.sql, run in a Snowflake worksheet)
        →  URBAN_MOBILITY_DB.STAGING
        │
        ▼  [Week 4-5]
Spatial grid (500m, built with Snowflake GEOGRAPHY/ST_ functions)  →
distance/coverage joins  →  accessibility scores (config/scoring.yaml)  →
mobility desert flags  →  URBAN_MOBILITY_DB.ANALYTICS
        │
        ▼  [Week 6]
Same logic, refactored into dbt models (dbt/models/{staging,dimensions,facts,marts})
target = Snowflake (one target throughout, no swap needed)
        │
        ▼  [Week 7]
Airflow DAG wraps ingest → validate → load-to-Snowflake → dbt run → dbt test
(local Airflow via docker-compose, scheduled weekly)
        │
        ▼  [Week 8]
sql/business_questions/ (the ~15 business questions you'll actually build, see below)
        │
        ▼
Power BI: 3 pages (City Overview, Mobility Deserts, Planning Scenario) reading
directly from Snowflake's ANALYTICS schema via the native Power BI Snowflake connector
```

---

## Week-by-week

### Week 0 — already done (Phases 0–2)
Repository scaffold, verified data source inventory (`docs/data_inventory.md`),
and the full ingestion layer — real GTFS/UDISE/boundary/population downloads,
caching, retry/backoff, lineage logging, 23 passing tests. Nothing to do here
except **read through `ingestion/run.py` and the modules it calls until you
could explain each one to someone else** — that's the real Week 0 task now
that the code exists.

### Week 1 — Finish ingestion, understand it deeply
- Re-run `python -m ingestion.run --only osm` to pick up the remaining OSM
  categories (blocked by a public-server outage last session, not by code).
- Read `src/utilities/cache.py` and `ingestion/opencity/ckan_client.py`
  line-by-line — these two files carry the two ideas ("don't re-download
  unchanged data," "discover URLs instead of hard-coding them") that matter
  most for a data-engineering portfolio.
- **Deliverable:** all 7 OSM categories present in `data/raw/osm/`, and you
  can explain the discovery→cache→lineage flow without looking at the code.

### Week 2 — Data validation framework (Phase 4)
- Learn: why "pipeline succeeded" (file downloaded) is not the same as "data
  is usable" (schema correct, foreign keys resolve, coordinates in range).
- Build `src/validation/gtfs_validation.py`: required files present,
  `stop_id`/`route_id`/`trip_id` not null, `stop_times.stop_id` exists in
  `stops.stop_id`, coordinates fall inside the Hyderabad bbox, no duplicate
  primary keys.
- Build `src/validation/spatial_validation.py` and
  `src/validation/population_validation.py` (simpler — geometry validity,
  no negative population).
- Wire a hard-fail gate into `ingestion/run.py`: if `stops.txt` has 0 rows,
  the whole run fails loudly — this is the "do not silently continue" rule
  in practice.
- **Deliverable:** `python -m src.validation.run_all` produces a pass/fail
  report per source; a deliberately corrupted test fixture proves the gate
  actually stops the pipeline.

### Week 3 — Snowflake setup + hand-written SQL
- Learn: RAW vs STAGING vs ANALYTICS as a concept (why you don't transform
  data in place), basic dimensional modeling (facts vs dimensions), and
  Snowflake fundamentals (databases, schemas, warehouses = compute, roles).
- Run `snowflake/01_database.sql` … `05_roles.sql` (already written) against
  your account: creates `URBAN_MOBILITY_DB` with `RAW`/`STAGING`/`ANALYTICS`/
  `MONITORING` schemas, an auto-suspending XS warehouse, and the raw tables.
- Run the Python loader (`src/warehouse/load_raw.py`, already written) to
  push the validated local `data/raw/` files into `RAW.*` tables — GTFS,
  OSM, UDISE, population-as-points, boundaries-as-raw-KML-text.
- Hand-write `sql/staging/stg_gtfs_stops.sql`, `stg_gtfs_trips.sql`,
  `stg_osm_hospitals.sql`, etc. — plain `CREATE VIEW` statements you run
  manually in a Snowflake worksheet.
- **Deliverable:** you can log into Snowsight and manually query staged,
  cleaned tables. You understand every column in every table because you
  wrote the query that produced it.

### Week 4 — Spatial grid + coverage (leans on your GIS background)
- Learn: Snowflake's `GEOGRAPHY` type and `ST_DISTANCE` / `ST_DWITHIN` /
  `ST_MAKEPOINT` — the same point-in-polygon and distance ideas you already
  know from GIS, just expressed as SQL functions instead of a desktop tool.
- Build the 500m grid over the Hyderabad bbox as a Snowflake table
  (`sql/staging/build_grid.sql` — generate grid cells, store as `GEOGRAPHY`
  polygons), assign population per cell (from the clipped WorldPop raster,
  converted to points and resampled from 1km to the 500m grid — a real,
  explainable proportional-allocation step, not a black box).
- Compute distance-to-nearest-stop and stop-count-within-500m per grid cell
  with `ST_DISTANCE` joins.
- **Deliverable:** export the grid table and plot it (matplotlib or QGIS,
  both tools you already know) — it should visibly show metro-line corridors
  as high-coverage strips, a satisfying "the SQL result matches spatial
  intuition" checkpoint.

### Week 5 — Accessibility scoring
- Learn: normalizing several factors (distance, frequency, density) onto a
  common 0–100 scale, then a configurable weighted sum
  (`config/scoring.yaml` — you already have this file from Phase 1).
- Build `src/accessibility/transit_score.py`,
  `healthcare_score.py`, `education_score.py`, then combine into
  `overall_score.py` and classify into the 5 bands + mobility-desert flag
  (score below threshold **and** population above a percentile — both
  conditions, not just one).
- **Deliverable:** a ranked list of the 20 most underserved high-population
  grid cells in Hyderabad, computed from real data, that you can sanity-check
  against your own knowledge of the city's geography.

### Week 6 — dbt (refactor, don't rewrite)
- Learn: dbt's `ref()`, materializations (`view` vs `table`), and
  `schema.yml` tests (`not_null`, `unique`, `relationships`).
- Port the Week 3–5 hand-written SQL into
  `dbt/models/{staging,dimensions,facts,marts}/*.sql` — same logic, now
  organized and testable. Target = Snowflake (`dbt-snowflake` adapter) — the
  same warehouse you've been querying by hand since Week 3, so nothing about
  the data or the connection changes, only how the SQL is organized.
- Add dbt tests: no duplicate `grid_id`, score between 0–100, valid
  coordinates.
- **Deliverable:** `dbt build` runs clean, `dbt test` passes, and you can
  explain what each dbt model does because you wrote it as raw SQL first.

### Week 7 — Airflow orchestration
- Learn: Airflow tasks, dependencies (`>>`), and scheduling — you're
  automating a pipeline you already know works end-to-end by hand, not
  debugging Airflow and the pipeline logic simultaneously.
- Build a lightweight Airflow DAG (local `docker-compose`, no cloud Airflow)
  that runs: ingest → validate → load-to-Snowflake → `dbt build` → `dbt test`,
  on a weekly schedule (matches GTFS's real update cadence — no pretending
  this is real-time).
- **Deliverable:** `docker compose up`, trigger the DAG from the Airflow UI,
  watch it go green end-to-end against Snowflake.

### Week 8 — SQL analytics + Power BI
- Write ~15 of the master prompt's 20 business questions as saved queries in
  `sql/business_questions/` (cut from 20 to keep this achievable — the
  cut list is in the appendix below; add the rest later if you want).
- Build 3 Power BI pages (not 5): **City Overview** (KPIs + accessibility
  map), **Mobility Deserts** (the signature ranked table + map), **Planning
  Scenario** (candidate-stop population-served calculator).
- **Deliverable:** a working Power BI file connected directly to Snowflake's
  ANALYTICS schema (native Power BI Snowflake connector), plus
  `docs/methodology.md` and a filled-in README.

### Optional Week 9+ (only if you want to keep going)
CI/CD (GitHub Actions), the remaining 5 business questions, Essential
Services and Transit Performance dashboard pages, resume bullets +
interview-prep docs.

---

## The ~15 business questions for Week 8 (cut from the original 20)

Kept: transit coverage 500m/1km, lowest-coverage zones, highest/lowest
service-frequency zones, high-population/low-coverage zones, mobility-desert
population count, poor-healthcare-access areas, poor-transit-and-healthcare
overlap, scheduled service by hour, peak vs off-peak, population-weighted
accessibility, most-underserved-zones ranking, candidate-stop population
served, score-improvement from a candidate stop.

Cut for Week 8 (add later if useful): poor-education-access areas (folds
into the healthcare query pattern — same code, different facility table, so
low marginal effort once you want it), routes operating outside peak hours,
top-N stops by scheduled trips.
