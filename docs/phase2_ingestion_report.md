# Phase 2 — Ingestion: Implementation Report

Generated: 2026-08-13

## What was built

| Module | File(s) | Status |
|---|---|---|
| Config loader | `src/utilities/config.py` | done |
| Structured logging | `src/utilities/logging_config.py` | done |
| HTTP session (retry/backoff) | `src/utilities/http_client.py` | done |
| Download-if-changed cache | `src/utilities/cache.py` | done |
| Storage adapter (local + S3) | `src/utilities/storage.py` | done — local proven; S3 path implemented but untested (no AWS creds available) |
| Lineage/metadata logging | `src/utilities/lineage.py` | done |
| CKAN discovery client | `ingestion/opencity/ckan_client.py` | done |
| GHMC boundary + bbox | `ingestion/opencity/boundary_downloader.py` | done, run against real data |
| GTFS downloader (generic) | `ingestion/gtfs/gtfs_downloader.py` | done, run against real HMRL + TGSRTC |
| UDISE+ downloader | `ingestion/udise/udise_downloader.py` | done, run against real data |
| Overpass client + extractor | `ingestion/osm/overpass_client.py`, `ingestion/osm/extract_osm.py` | done; partially run (see below) |
| WorldPop population clipper | `ingestion/population/worldpop_downloader.py` | done, rebuilt mid-phase (see finding #2), run against real data |
| Orchestrator CLI | `ingestion/run.py` | done, run end-to-end |
| Tests | `tests/ingestion/*` | 23 tests, all passing, no network required |

Run it yourself: `source .venv/bin/activate && python -m ingestion.run` (or `--only <step>`, `--check-sources`, `--force`).

## Real results from this run (not fabricated)

| Source | Result |
|---|---|
| GHMC boundary | bbox derived: lon 78.2387–78.6224, lat 17.2916–17.5608 |
| HMRL GTFS | 705 stops, 3 routes, 2,820 trips, 61,236 stop_times — all core files present |
| TGSRTC GTFS | 5,028 stops, 1,031 routes, 44,892 trips, 1,132,807 stop_times — all core files present |
| UDISE+ | 7 resources downloaded (6 CSV + schema PDF), ~35,016 rows in the largest (enrolment) file |
| Population (WorldPop, 1km) | 1,876 grid cells over the bbox, **estimated population ≈ 9.06M** — closely matches Greater Hyderabad's known metro population, a strong sanity check that bbox + raster + clip logic are all correct |
| OSM | 1 of 7 categories landed live (**hospitals: 936 nodes**); remaining 6 blocked by live third-party server issues this session (see below) |

Every run appends to `data/metadata/ingestion/ingestion_log.jsonl` (source, dataset, status, record count, file hash, timestamp) and writes a per-run summary JSON — this is the answer to "which version of the data generated this dashboard?" required by the master prompt.

## Two real findings that changed the implementation mid-phase

**1. Overpass public servers are more than "occasionally busy" — they degraded hard during this session.**
`overpass-api.de` failed every attempt with a TLS-level error (`SSL: WRONG_VERSION_NUMBER`), consistent with an anti-abuse block triggered by the volume of test queries run during Phase 1 discovery. The `overpass.kumi.systems` mirror worked once (936 hospital nodes, cached — future runs skip re-fetching it) but then returned `504` gateway timeouts for the rest, meaning its own backend was overloaded. This is exactly the risk flagged in `docs/data_inventory.md` during Phase 1 — now confirmed empirically rather than just inferred from one flaky request. The extractor's fallback, retry/backoff, and cache-skip logic all worked correctly; the remaining 6 categories (clinics, schools, colleges/universities, railway stations, transit platforms, major roads) will be picked up automatically — no code change needed — the next time `python -m ingestion.run --only osm` is run once these public servers recover. OSM is registered as `should_have` criticality in `config/sources.yaml`, so this did not block the rest of the pipeline.

**2. WorldPop's file server advertises HTTP Range support it doesn't actually provide.**
The original design (window-read the 1.72GB 100m raster remotely via GDAL `/vsicurl/`) failed immediately: `data.worldpop.org` sends `Accept-Ranges: bytes`, but a live `Range: bytes=0-1023` request still returns a full `200 OK` with the entire `Content-Length` — verified with a direct `curl` test, not just GDAL's error message. GDAL correctly refuses to proceed. Rather than force a 1.72GB full download over a slow connection, the pipeline was switched to WorldPop's **1km aggregated** product (`ind_ppp_2020_1km_Aggregated.tif`, ~19MB), which downloads and clips in under a minute. This is a real resolution trade-off (1km cells instead of 100m) — documented in `config/sources.yaml` and here, not hidden. `config/scoring.yaml`'s 500m grid will need population values disaggregated/resampled from 1km source cells in the spatial engine phase (Phase 8) — an averaging/proportional-allocation step, not a fabrication.

## Known gaps going into the next phase

- OSM: 6/7 categories not yet fetched (infrastructure-blocked, not code-blocked — see above).
- No validation framework yet — ingestion does only lightweight sanity checks (required GTFS files present, non-zero stops/routes). The full GTFS FK/coordinate/duplicate validation framework, spatial checks, and the hard data-quality gate described in the master prompt are Phase 4, not built yet.
- S3 mode (`storage.py`) is implemented but has never been exercised against a real bucket — the user currently has Snowflake access but not AWS/S3, so `DATA_STORAGE_MODE` stays `local` until that changes.
- Snowflake loading, Airflow DAG, dbt models, spatial grid, accessibility scoring, scenario engine, SQL analytics, and Power BI are all not started — this report covers ingestion (Phase 2) only, per the incremental-phase rule.
