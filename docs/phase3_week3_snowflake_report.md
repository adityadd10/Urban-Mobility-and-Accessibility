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

## Next: Week 3's actual point — hand-written staging SQL

The infrastructure and raw load are just plumbing. The real Week 3 work is
next: writing `sql/staging/stg_gtfs_stops.sql` etc. by hand in a Snowflake
worksheet, so every staged column is something you wrote and can explain.
