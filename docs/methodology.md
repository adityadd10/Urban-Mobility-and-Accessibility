# Methodology

Referenced throughout the codebase (`config/scoring.yaml`, every SQL model
in `sql/dimensions/`, `sql/facts/`, `dbt/models/dimensions/`,
`dbt/models/facts/`) as "see docs/methodology.md" — this is that file,
consolidated in one place rather than scattered across comments.

**This is a project-defined analytical framework, not an official
government index.** Every weight, threshold, and radius below lives in
`config/scoring.yaml` and can be changed there — nothing is hardcoded
redundantly in SQL beyond what's noted.

## 1. The spatial unit: 500m grid, not administrative wards

"Zone" throughout this project means a 500m × 500m grid cell
(`ANALYTICS.DIM_GRID`), **not** a GHMC ward or any administrative boundary.

This was a deliberate choice, not a shortfall:
- GHMC's real ward boundaries exist as raw KML text
  (`RAW.GHMC_BOUNDARIES_RAW`) but were never parsed into proper polygons —
  that parsing (KML → WKT → `GEOGRAPHY`) was scoped out as a Week 3/4 raw-load
  decision (see `snowflake/03_raw_tables.sql`'s comment) and never revisited,
  since the regular grid turned out sufficient for every business question
  asked of it.
- A regular grid has a uniform, well-understood unit (every zone is exactly
  the same size and shape) that a ward map — 145 wards of wildly different
  areas and populations — doesn't give you for free.

**Grid construction** (`sql/dimensions/dim_grid.sql` /
`dbt/models/dimensions/dim_grid.sql`): cell edges are built with plain
lat/lon arithmetic, not a projected CRS. At Hyderabad's latitude (~17.4°N),
1° latitude ≈ 111,320m (constant everywhere) and 1° longitude ≈ 111,320m ×
cos(17.4°) ≈ 106,300m, giving step sizes of ≈0.0044917° and ≈0.0047037° for
~500m cells — accurate to within ~1% across one compact city. This works
because Snowflake's `ST_DISTANCE` computes true geodesic distance regardless
of how the polygon was constructed; a full UTM reprojection (EPSG:32644,
noted as the "if needed" alternative in `config/scoring.yaml`) would only
matter if the grid itself needed to be metrically precise, which it doesn't
for stop/facility distance joins.

**Population assignment**: WorldPop's source pixels are 1km, the grid is
500m (~4 grid cells per pixel). Each cell is assigned its nearest
population pixel's value, divided by however many cells actually claimed
that pixel as nearest — not a fixed ÷4. A fixed ÷4 was tried first and
undercounted total population by 21% (edge pixels aren't claimed by exactly
4 cells); the actual-claim-count approach recovers to ~96.1% conservation.
Full story: `docs/phase4_week4_spatial_report.md`.

## 2. Accessibility score: 3 components, not 5

The original draft weighted 5 components (transit 30% / healthcare 25% /
education 20% / employment-commercial 15% / emergency 10%). Two were cut —
employment/commercial had no reliable OSM proxy, and emergency access would
have just duplicated healthcare's hospital-distance signal as a separately
weighted copy. The cut 25 points were redistributed **proportionally**
across the remaining three, not dumped onto one:

```
transit:    30 + 30/75×25 = 40.0%
healthcare: 25 + 25/75×25 = 33.3% -> rounded to 35% (absorbs emergency's old intent)
education:  20 + 20/75×25 = 26.7% -> rounded to 25%
```

Each component score is `distance_score × 0.6 + density_score × 0.4`:

- **distance_score** = `GREATEST(0, LEAST(100, 100 × (1 - distance_m / radius_m)))`
  — 0m away scores 100, at-or-beyond the radius scores 0, linear between.
- **density_score** = `LEAST(100, count_within_radius × points_per_facility)`
  — transit: 10 points per stop within 500m; healthcare/education: 15
  points per facility within their radius (2000m / 1000m respectively).

Sub-weights (0.6/0.4) are currently identical across all three components
for simplicity — a real deployment might tune these independently per
component; documented as a simplification, not hidden.

**Missing-component handling**: if a component is `NULL` for a cell (e.g.
education_score before any OSM education category had loaded), the overall
score is a weighted average of only the *available* components, with their
weights renormalized to sum to 1 — a cell scored on 2 of 3 components isn't
penalized as if the missing one were 0. See `fact_accessibility_score.sql`'s
`score_weight_coverage` column, which reports how much of the weight was
actually available for each cell (1.0 = full coverage).

## 3. Mobility desert: score AND population, never score alone

```
is_mobility_desert = overall_accessibility_score < 20
                      AND population_estimate > (75th percentile of all cells' population)
```

Both conditions, per `config/scoring.yaml`'s
`mobility_desert_definition`. This matters in practice, not just in
principle: at last run, **1,607 cells** scored in the "Mobility Desert"
*band* (score < 20), but only **14 cells** (42,687 people) meet the full
definition once population is factored in. The other ~1,593 are simply
low-population fringe/open land — a low score there doesn't represent an
underserved community, and treating it as one would misdirect any
real-world prioritization built on this data. Full numbers:
`docs/phase5_week5_scoring_report.md`.

## 4. What this explicitly is NOT

- **Not real-time.** GTFS is a scheduled-service feed. "Scheduled service
  frequency" is the only frequency concept anywhere in this project —
  actual vehicle arrival times are never claimed.
- **Not a ridership or demand model.** `mart_planning_scenarios.sql`'s
  "projected_score" is a same-cell recalculation assuming a hypothetical
  new stop at distance 0 — it does not propagate to neighboring cells and
  does not model mode choice, trip generation, or induced demand. Reported
  as "potential accessibility impact," never "predicted ridership."
- **Not an official index.** The weights in `config/scoring.yaml` are this
  project's own analytical choices, changeable by editing one file.

## 5. Known incomplete inputs (as of this writing)

- OSM `schools` and `railway_stations` categories have not successfully
  loaded (public Overpass capacity issues, not a code defect — see
  `docs/phase2_ingestion_report.md` and `docs/phase5_week5_scoring_report.md`).
  `education_score` currently reflects `colleges_universities` only, and
  reads noticeably low (population-weighted 16.7) as a direct consequence —
  not a real finding about Hyderabad's schools.
- Some HMRL GTFS `stop_id` entries are station infrastructure (staircases,
  lifts) rather than vehicle-boarding platforms, and correctly show zero
  scheduled departures — a real feed characteristic, documented in
  `docs/phase8a_business_questions_report.md`, not filtered out.
- UDISE+ has no coordinate columns at all (verified, not assumed — see
  `docs/data_inventory.md`) and is therefore never a spatial input; it
  contributes only the ward-level attribute view `stg_udise_schools`.
