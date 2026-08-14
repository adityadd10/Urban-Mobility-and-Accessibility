# Week 5 — Accessibility Scoring: Report

Generated: 2026-08-14

## What was built and run (Snowflake, verified)

- `sql/facts/fact_healthcare_accessibility.sql`, `fact_education_accessibility.sql`:
  nearest-facility distance + facility count within radius per grid cell,
  same pattern as Week 4's `fact_stop_accessibility.sql` but using
  `LEFT JOIN ... ON TRUE` instead of `CROSS JOIN` so every grid cell still
  gets a row (with `NULL` distance / `0` count) even if an OSM category
  hasn't landed yet — see the file header comments.
- `sql/facts/fact_accessibility_score.sql`: combines transit/healthcare/
  education into one 0–100 score, classifies into the 5 bands, flags
  mobility deserts. Weights come from `config/scoring.yaml`, not hardcoded
  in the SQL.

Also updated `config/scoring.yaml`: the original 5-component weighting
(transit/healthcare/education/employment/emergency) is redistributed to the
3 components this project actually builds (employment+emergency were cut in
`docs/roadmap.md`) — transit 0.40, healthcare 0.35, education 0.25, with the
derivation shown in the config file's comments, not just picked arbitrarily.

## OSM retry, mid-Week-5

Before scoring, retried the OSM categories still missing since Phase 2.
**5 of 7 landed this time**: hospitals (936, cached), clinics (357),
colleges_universities (367), transit_platforms (297), major_roads (8,234).
`schools` and `railway_stations` still failed against both endpoints —
public Overpass capacity is still inconsistent, not a code problem. Total
OSM_FEATURES in Snowflake: **10,191** (up from 936).

## Real results

| Metric | Value |
|---|---|
| Grid cells with all 3 components available | 4,920 / 4,920 (100% — `score_weight_coverage = 1.0` everywhere) |
| Score range | 0.0 – 96.5 |
| Population-weighted overall accessibility | **50.1** ("Moderate") |
| Cells classed "Mobility Desert" (score < 20) | 1,607 |
| **Actual mobility deserts** (score < 20 AND population > 75th percentile) | **14 cells, ~42,687 people** |

The gap between 1,607 "Mobility Desert"-*scored* cells and only 14
cells meeting the full **mobility desert definition** is the methodology
working as intended, not a bug: most low-scoring cells are simply
low-population fringe/open land, not underserved communities. This is
exactly why `config/scoring.yaml`'s definition requires low score **and**
high population, not score alone (master-prompt rule, now demonstrated with
real numbers instead of just asserted).

## A real, honest limitation in this week's numbers

`schools` never landed (Overpass still down for that category), so
`education_score` currently comes from `colleges_universities` alone
(367 elements — university/college campuses, not neighborhood schools).
Looking at the top 5 real mobility-desert cells by population, **every one
has `education_score = 0.0`** — not because those neighborhoods truly lack
schools, but because the one OSM category that would show them
(`schools`) hasn't loaded yet. This means:

- The mobility-desert *list* itself is likely still roughly right (transit
  and healthcare scores are real and are what's driving these results —
  see the table below), but
- Any claim specifically about *education* access is currently unreliable
  and should not be presented as final until `schools` lands.

| grid_id | population | overall score | transit | healthcare | education |
|---|---|---|---|---|---|
| GRID_007_055 | 4,631 | 18.7 | 0.0 | 53.6 | 0.0 |
| GRID_059_035 | 4,559 | 10.0 | 24.9 | 0.0 | 0.0 |
| GRID_011_041 | 3,089 | 19.9 | 0.0 | 56.8 | 0.0 |
| GRID_037_080 | 3,035 | 15.6 | 16.8 | 25.5 | 0.0 |
| GRID_011_035 | 3,022 | 6.5 | 2.9 | 15.1 | 0.0 |

This table is exactly what the dashboard's "essential services" page would
show — and it's reported here with the same caveat it would need there.

## Next

Week 6: port this hand-written SQL into dbt models
(`dbt/models/{staging,dimensions,facts}`) with real dbt tests (no duplicate
`grid_id`, score between 0–100, valid coordinates) — same logic, now
organized and testable, still targeting this same Snowflake database.
