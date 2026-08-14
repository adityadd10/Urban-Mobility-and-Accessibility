# Week 7 — Airflow: Report

Generated: 2026-08-14

## What was built and run (real Docker + Airflow, not simulated)

**Week 2's validation framework got built here, not on its original
schedule** — a `validate_raw_data` DAG task needs real logic behind it, and
it didn't exist yet. `src/validation/{gtfs_validation,spatial_validation,udise_validation}.py`
+ `run_all.py`: 33 checks across all 5 sources, critical vs. warning
severity, a hard-fail gate (`if GTFS stops = 0, PIPELINE FAILED` in code, not
just in the master prompt). Run for real against the actual data: **all
sources PASS**. Caught one genuine edge case along the way: TGSRTC's raw
stops legitimately include out-of-Hyderabad stops (it's a state-wide
operator, documented since Phase 1) — that's a `warning`, not a `critical`
failure, specifically because raw validation shouldn't punish an expected
shape of data that staging already handles.

**This project's own Docker image** (`Dockerfile`, repo root): Python 3.11-slim
+ this project's `requirements.txt` (rasterio, dbt-snowflake,
snowflake-connector). Two real build issues, found and fixed by actually
building and running the image, not assumed:
- `libexpat.so.1: cannot open shared object file` — rasterio's wheel needs
  `libexpat1`, not present in `python:3.11-slim`. Added via `apt-get`.
- `dbt debug` failed one check (`git` not found) — added `git` too.

**Airflow, local, `docker-compose.yml`**: Postgres metadata DB + LocalExecutor
webserver/scheduler — no Celery/Redis, this is a single-DAG portfolio
project, not a cluster. Deliberately does **not** install this project's
dependencies into the Airflow image itself; each DAG task runs in its own
`urban-mobility-pipeline` container via `DockerOperator` instead, keeping
Airflow's own dependency ecosystem completely separate from this project's
(rasterio + dbt-snowflake + snowflake-connector installed together into
Airflow's image is a well-known source of version conflicts — sidestepped
entirely, not fought).

**`airflow/dags/urban_mobility_pipeline.py`**: 12 tasks, wraps the exact
same CLI commands already proven in Weeks 2-6
(`python -m ingestion.run --only <step>`, `python -m src.validation.run_all`,
`python -m src.warehouse.load_raw`, `dbt run`/`dbt test`) — no new pipeline
logic invented for Airflow, only orchestration. Scheduled `@weekly`,
matching GTFS's real update cadence (not claiming real-time — see
docs/data_inventory.md).

## Real run result

Triggered for real, watched to completion:

```
check_sources -> [ingest_boundaries, ingest_gtfs_hmrl, ingest_gtfs_tgsrtc, ingest_udise]
ingest_boundaries -> [ingest_osm, ingest_population]
[all 5 ingestion tasks] -> validate_raw_data -> load_snowflake_raw
-> run_dbt_build -> run_dbt_test -> generate_quality_report

12/12 tasks SUCCESS, ~5 minutes wall time (12:59:53 -> 13:04:57 UTC)
```

Per-task detail: GTFS/UDISE ingestion tasks finished in 1-3s each (cache
correctly recognized unchanged sources — real evidence the Phase 2 caching
design works across container boundaries, not just in one Python process).
`ingest_osm` took ~2 minutes (re-attempting the still-blocked `schools`/
`railway_stations` categories against Overpass, as expected).
`load_snowflake_raw` took ~2m11s (slower than the ~35s bare-metal run,
network reachability confirmed fine mid-run — attributed to
container/bridge-network overhead plus warehouse auto-resume, not a hang).
`run_dbt_build` + `run_dbt_test` together took under a minute.

**Verified, not assumed, that the Airflow-orchestrated build matches
Weeks 4-6**: queried `ANALYTICS.FACT_ACCESSIBILITY_SCORE` after the DAG run
and got the identical 4,920 cells / 50.1 population-weighted score / 14
mobility-desert cells as every prior manual run.

## A real operational mistake, left visible rather than hidden

Triggered a manual DAG run to test on-demand execution right as the
scheduler had already auto-started the most recent `@weekly` interval
(expected `catchup=False` behavior once unpaused, not a bug) —
`max_active_runs=1` correctly queued the manual run behind it rather than
running both concurrently, but once the first run finished, the second
started anyway and re-executed the full pipeline a second time (cache-hit-fast
ingestion, but a second real `load_snowflake_raw` + `dbt run`/`dbt test`
against Snowflake). Chose to let it finish rather than force-cancel
mid-flight via unfamiliar Airflow CLI internals — the risk of corrupting
Airflow's metadata store outweighed the small extra Snowflake compute on an
auto-suspending XS warehouse. **Both runs finished successfully — 24/24
task instances across the two runs, both producing the identical
4,920-cell / 50.1 / 14-mobility-desert result** — so the "mistake" cost a
few extra minutes and a small amount of Snowflake compute, nothing more.
Lesson for next time: don't manually trigger right after unpausing a DAG
with a past `start_date` — check `airflow dags list-runs` first. Paused the
DAG and ran `docker compose down` immediately after confirming both runs
succeeded, so nothing keeps running unattended or fires again on schedule.

## Next

Week 8: the last one — SQL business questions and Power BI. The DAG,
image, and docker-compose stack built here are also what Week 8's
recurring/scheduled refresh would run against, so no further orchestration
work is needed after this week.
