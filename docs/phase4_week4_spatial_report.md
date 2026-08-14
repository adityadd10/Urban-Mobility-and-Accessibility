# Week 4 — Spatial Grid + Coverage: Report

Generated: 2026-08-14

## What was built and run (against real Snowflake, verified)

`sql/dimensions/dim_grid.sql` → `ANALYTICS.DIM_GRID`: a 500m × 500m grid
over the Hyderabad bbox, built with plain arithmetic (not a projected CRS —
Snowflake's `ST_DISTANCE` computes true geodesic distance regardless of how
the cells were constructed, so the grid only needs edges *close to* 500m;
full reasoning is in the SQL file's header comment).

`sql/facts/fact_stop_accessibility.sql` → `ANALYTICS.FACT_STOP_ACCESSIBILITY`:
nearest transit stop + stop counts within 500m/1000m, one row per grid cell.

Both ran in ~8–13 seconds each on the XSMALL warehouse — cheap.

## Real results

| Metric | Value |
|---|---|
| Grid cells | 4,920 |
| Cells with a stop within 500m | 2,547 (51.8%) |
| Cells with a stop within 1000m | 4,207 (85.5%) |
| Average distance to nearest stop | 592.4m |
| **Population-weighted** 500m coverage | **71.0%** |

The gap between cell-count coverage (51.8%) and population-weighted coverage
(71.0%) is a real, sensible finding, not noise: population is concentrated
in the denser, better-served core, while a lot of the *geographic area*
(especially toward the bbox edges) is sparser and less covered. This is
exactly why the project uses population-weighted metrics as the headline
number, not raw cell counts.

**Sanity check:** querying for the nearest stops to Miyapur metro station's
real coordinates (17.4965452, 78.3730262) returns `MYP Arm B Combined
Staircase & Escalator` at 54.6m — a real HMRL platform-level stop name from
the actual GTFS feed, not a fabricated result.

## A real mistake, caught and fixed

The first version of `dim_grid.sql` assigned each grid cell its nearest
1km-resolution population pixel's value **divided by a fixed 4** (since
~four 500m cells fit inside one 1km pixel). Verifying `SUM(population_estimate)`
against the staging total caught this immediately: **7.13M vs the real
9.06M — a 21% undercount**, because pixels near the bbox edge get claimed by
fewer than 4 cells (some by more, some by fewer, some by none).

Fixed by dividing each pixel's population by the *actual* number of grid
cells that claimed it as nearest, rather than assuming a fixed 4. This
recovered most of the gap: **8.71M vs 9.06M, ~96.1% conserved.** The
remaining ~3.9% is pixels near the very edge of the bbox that no grid
cell's centroid ever picks as nearest (always beaten by a closer pixel) —
an honest residual of the nearest-neighbor method, documented in the SQL
file rather than chased further or hidden.

This is the exact kind of thing "verify, don't assume" is supposed to catch
— worth remembering as a concrete example when Week 6 asks the same
question of every dbt model.

## Next

Week 5: accessibility scoring — turn `FACT_STOP_ACCESSIBILITY` (transit)
plus healthcare/education distance (from `STG_OSM_FEATURES`, once more OSM
categories land) into the 0–100 component scores and the mobility-desert
classification, using the weights already defined in `config/scoring.yaml`.
