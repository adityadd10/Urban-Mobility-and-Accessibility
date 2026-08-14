# Week 8 — SQL Analytics + Power BI: Final Report

Generated: 2026-08-14

This closes out the 8-week roadmap. Summary of what shipped this week (SQL
business questions were substantial enough to get their own report —
[`docs/phase8a_business_questions_report.md`](phase8a_business_questions_report.md)
— this one covers everything else).

## dbt marts (real, tested, run against Snowflake)

`dbt/models/marts/`: `mart_mobility_dashboard` (wide grid table, 4,920
rows), `mart_mobility_deserts` (signature ranked page, 15 rows),
`mart_planning_scenarios` (10 candidate stop locations). Two real bugs
caught by actually running `dbt build`, not by inspection:
- `mart_planning_scenarios` referenced `centroid_geog` from
  `mart_mobility_dashboard` before that column existed there — fixed by
  adding it.
- A join in the same model referenced `dim_grid.accessibility_class`, a
  column that only exists on the dashboard mart, not the dimension table —
  fixed by joining the right table.

Both were compile-time errors, caught immediately, fixed in the next `dbt
build` — the kind of thing "run it, don't just write it" is supposed to
catch.

## Power BI

Power BI Desktop is a native app this environment cannot drive — the one
part of this project that has to be hand-built, not verified end-to-end
here. What *is* done:
- [`docs/powerbi_setup.md`](powerbi_setup.md): exact Snowflake connection
  steps, all 21 DAX measures (every one referencing a real column verified
  against the live marts), and page-by-page build instructions for the 3
  pages the roadmap scoped (City Overview, Mobility Deserts, Planning
  Scenarios — 5 pages folded to 3 per `docs/roadmap.md`).
- A **live data preview** — published as a Claude artifact and saved to
  `powerbi/documentation/data_preview_snapshot.html` — rendering all 4,920
  real grid cells (canvas heatmap, hover tooltips), the real top-15
  underserved zones table, and the real 10 planning-scenario candidates,
  built directly from a Snowflake export. This is explicitly labeled as a
  preview proving the marts are dashboard-ready, not a substitute for the
  actual .pbix file.

## Documentation

- `docs/methodology.md` — written for the first time this week, even
  though it's been referenced as "see docs/methodology.md" in SQL comments
  since Week 4. Consolidates the grid-vs-wards decision, the full scoring
  formula, the mobility-desert definition, and an explicit "what this is
  NOT" section (not real-time, not a ridership model, not an official
  index).
- `README.md` — rewritten to reflect the finished project rather than the
  Phase 0/1/2 stub it was through Week 2.

## Closing the loop on the roadmap's own scope cuts

Every cut documented in `docs/roadmap.md` (H3, S3/AWS, employment/commercial
score component, advanced optimization, CI/CD, the speculative 26-section
README) stayed cut — none crept back in. The two real, unplanned gaps that
did surface along the way (OSM `schools` never loading; the HMRL
staircase/lift stop_id quirk) are documented in `docs/methodology.md` and
`docs/phase8a_business_questions_report.md` rather than fixed retroactively
to make the numbers look cleaner.

## What a Week 9+ would look like, if it happens

From `docs/roadmap.md`'s original list: CI/CD (GitHub Actions), the 5
originally-cut business questions, retrying the `schools`/`railway_stations`
OSM categories again, and actually building the `.pbix` file by hand
following this week's setup guide.
