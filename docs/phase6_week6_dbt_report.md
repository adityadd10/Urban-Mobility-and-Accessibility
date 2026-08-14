# Week 6 — dbt: Report

Generated: 2026-08-14

## What was built and run (real `dbt build`, not simulated)

A full dbt project (`dbt/`), targeting the same Snowflake database used
since Week 3 — no new infrastructure, just organizing the SQL that already
existed:

- `dbt/dbt_project.yml`, `dbt/profiles.yml` (safe to commit — credentials
  come from `env_var()` reading `.env`, never hardcoded), a custom
  `generate_schema_name` macro (so `+schema: ANALYTICS` lands exactly there,
  not `STAGING_ANALYTICS`)
- 8 staging models (ported from `sql/staging/`), 1 dimension
  (`dim_grid`), 4 facts (ported from `sql/facts/`) — same SQL logic,
  `{{ source() }}`/`{{ ref() }}` instead of hardcoded schema paths
- Peak-hour boundaries moved from hardcoded values into real dbt vars
  (`dbt_project.yml`), fulfilling the promise made back in the Week 3 SQL
  comment
- 33 tests: `not_null`/`unique`/`accepted_values`/`relationships` (dbt
  core generics), 2 hand-written generic tests (`non_negative`, `in_range`
  — skipped the `dbt_utils` package dependency for a couple of one-line
  checks, see `dbt/macros/generic_tests.sql`), 1 singular regression test
  guarding the Hyderabad bbox filter

`scripts/run_dbt.sh` wraps loading `.env` + the `--project-dir`/
`--profiles-dir` flags dbt needs since this isn't a top-level dbt project.

## Real run result

```
scripts/run_dbt.sh build
...
Finished running 5 table models, 33 data tests, 8 view models in 28.57 seconds
Done. PASS=46 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=46
```

**Verified the port is a faithful refactor, not a rewrite**: queried the
dbt-built `ANALYTICS.FACT_ACCESSIBILITY_SCORE` directly and got the exact
same numbers as Week 5's hand-written SQL — 4,920 cells, population-weighted
score 50.1, 14 real mobility-desert cells covering 42,687 people. Same
logic, same result, now dbt-managed.

## What's still hand-SQL, not ported

`sql/dimensions/dim_grid.sql` and `sql/facts/*.sql` remain in place as the
"Week 3-5, run by hand" record — not deleted, since they're the documented
history of catching the population-conservation bug (Week 4) and the
education-score data gap (Week 5). The dbt versions in `dbt/models/` are
what actually runs going forward.

## Next

Week 7: Snowflake is already fully wired (no swap needed, per the
simplified roadmap) — so Week 7 is just Airflow, wrapping
ingest → validate → load-to-Snowflake → `dbt build` → `dbt test` into one
DAG on a weekly schedule.
