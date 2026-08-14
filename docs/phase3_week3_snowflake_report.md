# Week 3 — Snowflake Setup + Raw Load: Report

Generated: 2026-08-14

## What actually ran (against a real Snowflake account, not simulated)

`snowflake/01_database.sql` → `04_warehouse.sql` executed successfully:
`URBAN_MOBILITY_DB` created, 4 schemas (`RAW`/`STAGING`/`ANALYTICS`/`MONITORING`),
7 hand-defined GTFS tables, `URBAN_MOBILITY_WH` (XS, auto-suspend). Ran using
the account's default `ACCOUNTADMIN` role — `05_roles.sql` (dedicated
least-privilege role) is written but not applied yet; optional, do it later
if you want the hygiene practice.

`python -m src.warehouse.load_raw` then loaded everything in `data/raw/`
into `RAW`:

| Table | Rows |
|---|---|
| GTFS_STOPS | 5,733 (5,028 tgsrtc + 705 hmrl — verified with a `GROUP BY feed_source` query) |
| GTFS_ROUTES | 1,034 |
| GTFS_TRIPS | 47,712 |
| GTFS_STOP_TIMES | 1,194,043 |
| GTFS_CALENDAR | 4 |
| GTFS_AGENCY | 2 |
| GTFS_SHAPES | 2,450 (hmrl only) |
| OSM_FEATURES | 936 (hospitals only — remaining categories still pending, see `docs/phase2_ingestion_report.md`) |
| UDISE_PROFILE_1/2, FACILITIES, TEACHERS | 3,181 each |
| UDISE_ENROLMENT_1 | 22,250 |
| UDISE_ENROLMENT_2 | 35,016 |
| POPULATION_GRID_CELLS | 1,876 |
| GHMC_BOUNDARIES_RAW | 3 (one row per KML resource, raw text) |

16 tables, ~1.32M rows total, all verified with `SHOW TABLES` and a direct
`SELECT` against Snowflake — not just "the script exited 0."

## A credential-handling note, for the record

Snowflake credentials were briefly pasted into chat, then into the
git-tracked `.env.example` (instead of the gitignored `.env`). Both were
caught before anything got committed: `.env.example` was restored to blank
placeholders, and the real values now live only in `.env` (gitignored,
confirmed with `git status`/`git check-ignore`). The password has not been
independently confirmed rotated since it was first exposed in chat — worth
doing whenever convenient, since this is a real credential even if the
account is low-stakes.

## Staging SQL — the actual Week 3 work

Eight hand-written views (`sql/staging/01_stg_gtfs_stops.sql` … `08_stg_udise_schools.sql`),
run and verified against Snowflake, not just written:

| View | What it does | Verified result |
|---|---|---|
| `STG_GTFS_STOPS` | Unions hmrl+tgsrtc, filters to the real Hyderabad bbox, drops HMRL parent-station rows | **2,775 bus stops** (down from 5,028 raw — confirms TGSRTC's state-wide stops needed exactly the filtering flagged in Phase 2) + 648 metro platforms |
| `STG_GTFS_ROUTES` | Adds a readable `mode` label from the GTFS `route_type` code | 1,031 bus routes, 3 metro routes |
| `STG_GTFS_TRIPS` | Dedup + typed | spot-checked, looks correct |
| `STG_GTFS_CALENDAR` | Weekday/weekend flags | 4 service patterns (hmrl: WK/SA/SU, tgsrtc: all-week) |
| `STG_GTFS_STOP_TIMES` | Normalizes GTFS's past-midnight hour notation, tags peak/off-peak | 714,282 off-peak / 208,868 morning-peak / 270,893 evening-peak (sums to the full 1.194M) |
| `STG_OSM_FEATURES` | Parses the JSON tags column, pulls out `name` | 936 hospitals, 904 named |
| `STG_POPULATION_CELLS` | Adds a geography point per cell | 1,876 cells, ≈9.06M total — matches Phase 2's ingestion-time number exactly |
| `STG_UDISE_SCHOOLS` | Joins profile+facilities+teachers on `pseudocode`; explicitly attribute-only, no coordinates | spot-checked against 3 real ward names |

Peak-hour boundaries (7-10, 17-20) are hardcoded in the SQL for now with a
pointer comment to `config/scoring.yaml`'s `peak_hours` block — becomes a
real dbt var in Week 6 instead of living in two places.

All verification queries were `GROUP BY`/`LIMIT`-scoped, not full scans —
per the free-trial-credits note above.

## Next

Week 4: the 500m spatial grid + distance/coverage joins, using
`STG_GTFS_STOPS` and `STG_POPULATION_CELLS` as inputs.
