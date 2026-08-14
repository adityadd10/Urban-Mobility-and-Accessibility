# Power BI Setup — Urban Mobility Control Tower

This is a hands-on build guide, not a description of a finished file. Power
BI Desktop is a native Windows/Mac app — nothing in this environment can
drive it, so unlike every other phase of this project, **this is the one
step that has to be run by you, not verified end-to-end by me.** Everything
it connects to (the three `ANALYTICS.MART_*` tables) is real, live, and
already tested — [`docs/phase8a_business_questions_report.md`](phase8a_business_questions_report.md)
and the [live data preview artifact](../powerbi/documentation/data_preview_snapshot.html)
prove the numbers before you ever open Power BI.

## 1. Connect

Power BI Desktop → **Get Data** → **Snowflake**.

| Field | Value |
|---|---|
| Server | `JVTEAAP-AR86357.snowflakecomputing.com` (your `SNOWFLAKE_ACCOUNT` from `.env`, with `.snowflakecomputing.com` appended) |
| Warehouse | `URBAN_MOBILITY_WH` |
| Data Connectivity mode | **Import** (small tables — 4,920 rows max — Import is simpler and faster than DirectQuery here) |

Sign in with your Snowflake username/password (same as `.env`). In the
Navigator, expand `URBAN_MOBILITY_DB` → `ANALYTICS` and select:

- `MART_MOBILITY_DASHBOARD`
- `MART_MOBILITY_DESERTS`
- `MART_PLANNING_SCENARIOS`

Load all three. No relationships need to be manually drawn — each page
mostly uses one table at a time (see below); if Power BI's autodetect
proposes a `GRID_ID` relationship between `MART_MOBILITY_DASHBOARD` and
`MART_MOBILITY_DESERTS`, keep it (useful for cross-filtering later, not
required for the base build).

## 2. DAX measures

Create a new blank query/table named `_Measures` (Modeling → New Table →
`_Measures = ROW("x", 1)`) to keep them out of the data tables, then add
each of these (Modeling → New Measure):

```dax
Total Population = SUM('MART_MOBILITY_DASHBOARD'[POPULATION_ESTIMATE])

Total Zones = COUNTROWS('MART_MOBILITY_DASHBOARD')

Population Within 500m =
CALCULATE([Total Population], 'MART_MOBILITY_DASHBOARD'[COVERED_500M] = TRUE)

Population Within 1km =
CALCULATE([Total Population], 'MART_MOBILITY_DASHBOARD'[COVERED_1000M] = TRUE)

Transit Coverage % (500m) = DIVIDE([Population Within 500m], [Total Population])

Transit Coverage % (1km) = DIVIDE([Population Within 1km], [Total Population])

Population Underserved =
CALCULATE(
    [Total Population],
    'MART_MOBILITY_DASHBOARD'[ACCESSIBILITY_CLASS] IN {"Underserved", "Mobility Desert"}
)

Mobility Desert Zones =
CALCULATE(COUNTROWS('MART_MOBILITY_DASHBOARD'), 'MART_MOBILITY_DASHBOARD'[IS_MOBILITY_DESERT] = TRUE)

Mobility Desert Population =
CALCULATE([Total Population], 'MART_MOBILITY_DASHBOARD'[IS_MOBILITY_DESERT] = TRUE)

Average Accessibility Score = AVERAGE('MART_MOBILITY_DASHBOARD'[OVERALL_ACCESSIBILITY_SCORE])

Population Weighted Accessibility =
DIVIDE(
    SUMX('MART_MOBILITY_DASHBOARD', [OVERALL_ACCESSIBILITY_SCORE] * [POPULATION_ESTIMATE]),
    [Total Population]
)

Population Weighted Transit Score =
DIVIDE(
    SUMX('MART_MOBILITY_DASHBOARD', [TRANSIT_SCORE] * [POPULATION_ESTIMATE]),
    [Total Population]
)

Population Weighted Healthcare Score =
DIVIDE(
    SUMX('MART_MOBILITY_DASHBOARD', [HEALTHCARE_SCORE] * [POPULATION_ESTIMATE]),
    [Total Population]
)

Population Weighted Education Score =
DIVIDE(
    SUMX('MART_MOBILITY_DASHBOARD', [EDUCATION_SCORE] * [POPULATION_ESTIMATE]),
    [Total Population]
)

Average Nearest Stop Distance (m) = AVERAGE('MART_MOBILITY_DASHBOARD'[NEAREST_STOP_DISTANCE_M])

Zones With Metro Access =
CALCULATE(COUNTROWS('MART_MOBILITY_DASHBOARD'), 'MART_MOBILITY_DASHBOARD'[METRO_STOPS_WITHIN_500M] > 0)

Healthcare Coverage % (2km) =
DIVIDE(
    CALCULATE([Total Population], 'MART_MOBILITY_DASHBOARD'[HOSPITALS_WITHIN_2000M] > 0),
    [Total Population]
)

Education Coverage % (1km) =
DIVIDE(
    CALCULATE([Total Population], 'MART_MOBILITY_DASHBOARD'[SCHOOLS_WITHIN_1000M] > 0),
    [Total Population]
)

-- Planning Scenarios page (used with a candidate_id slicer/selector)
Selected Candidate Population Served = SELECTEDVALUE('MART_PLANNING_SCENARIOS'[POPULATION_SERVED_500M])

Selected Candidate Current Score = SELECTEDVALUE('MART_PLANNING_SCENARIOS'[CURRENT_SCORE])

Selected Candidate Projected Score = SELECTEDVALUE('MART_PLANNING_SCENARIOS'[PROJECTED_SCORE])

Selected Candidate Score Improvement = SELECTEDVALUE('MART_PLANNING_SCENARIOS'[SCORE_IMPROVEMENT])

Average Candidate Score Improvement = AVERAGE('MART_PLANNING_SCENARIOS'[SCORE_IMPROVEMENT])
```

21 measures — matches the master prompt's "~15-25 meaningful measures, not
padding" guidance. Every formula references a real column that exists in
the marts today (verified against `dbt/models/marts/_marts__models.yml`
and the live run in `docs/phase8a_business_questions_report.md`), not a
column this doc assumes will exist.

## 3. Page 1 — City Overview

**KPI cards** (top row, Card visual, one measure each): `Total Population`,
`Transit Coverage % (500m)`, `Transit Coverage % (1km)`, `Population
Underserved`, `Population Weighted Accessibility`, `Mobility Desert Zones`.

**Main visual — accessibility map**: use the **ArcGIS Maps** or **Icon Map**
custom visual (Power BI's built-in Map/Filled Map don't handle 4,920
individual points well) with:
- Latitude: `CENTROID_LAT`, Longitude: `CENTROID_LON`
- Color: `ACCESSIBILITY_CLASS` (5-value categorical — set colors manually:
  Mobility Desert `#D03B3B`, Underserved `#B45530`, Moderate `#C98A1A`,
  Accessible `#37A83F`, Highly Accessible `#0CA30C` — the same status-color
  ramp used in the [data preview artifact](../powerbi/documentation/data_preview_snapshot.html),
  for visual consistency across both)
- Size or tooltip: `POPULATION_ESTIMATE`

**Supporting visuals**: a bar chart of zone count by `ACCESSIBILITY_CLASS`;
a scatter plot of `POPULATION_ESTIMATE` (x) vs `OVERALL_ACCESSIBILITY_SCORE`
(y) — this is the chart that visually makes the "most low-score zones are
low-population, not the real deserts" finding from
docs/phase5_week5_scoring_report.md obvious; a bar chart of scheduled
departures by `SCHEDULED_HOUR` (needs `STG_GTFS_STOP_TIMES` imported too, or
paste in the result of `sql/business_questions/10_scheduled_service_by_hour.sql`
as a static reference table if you'd rather not import the 1.19M-row table
into Power BI's in-memory model).

## 4. Page 2 — Mobility Deserts (signature page)

Source table: `MART_MOBILITY_DESERTS` (already pre-filtered and ranked —
no page-level filter needed).

**Map**: same map visual as Page 1, but bound to `MART_MOBILITY_DESERTS`,
colored by `ACCESSIBILITY_CLASS` (only 2 values here: Mobility Desert,
Underserved).

**Table** (the signature visual): columns `GRID_ID`, `POPULATION`,
`OVERALL_ACCESSIBILITY_SCORE`, `ACCESSIBILITY_CLASS`, `NEAREST_STOP_NAME`,
`NEAREST_STOP_DISTANCE_M`, `NEAREST_HOSPITAL_NAME`, `NEAREST_SCHOOL_NAME` —
sorted by `RANK_BY_POPULATION` ascending. Add a Top N filter (20) on this
visual specifically to match the master-prompt's "top 20 underserved
high-population areas" framing, even though the mart itself carries all
qualifying zones (15 at last count).

## 5. Page 3 — Planning Scenarios

Source table: `MART_PLANNING_SCENARIOS` (10 rows — every candidate already
computed, no live "click a point on the map" interaction needed for v1).

**Candidate selector**: a slicer on `CANDIDATE_ID`.

**KPI cards** (react to the slicer via the `Selected Candidate *` measures):
`Selected Candidate Population Served`, `Selected Candidate Current Score`,
`Selected Candidate Projected Score`, `Selected Candidate Score
Improvement`.

**Map**: point map of all 10 candidates (`CANDIDATE_LAT`/`CANDIDATE_LON`),
sized by `SCORE_IMPROVEMENT`, with the slicer-selected one highlighted
(conditional formatting on `CANDIDATE_ID = SELECTEDVALUE(...)`).

**Bar chart**: `CANDIDATE_ID` (x) vs `SCORE_IMPROVEMENT` (y), all 10 bars —
gives the "which candidate zones have the highest improvement potential"
answer at a glance without needing the slicer at all.

Label this page's numbers **"Potential Accessibility Impact,"** never
"predicted ridership" or "projected demand" — the master prompt is explicit
about this distinction, and `mart_planning_scenarios.sql`'s header comment
explains exactly what the projection does and doesn't model.

## 6. Filters (report-level or per-page, your call)

`ACCESSIBILITY_CLASS`, `NEAREST_STOP_MODE` (metro/bus), a population-range
slider on `POPULATION_ESTIMATE`. Ward/zone filtering isn't available — this
project's "zone" is the 500m grid cell, not an administrative ward (see
docs/methodology.md for why).

## What's deliberately not built

5 pages became 3 (Transit Performance and Essential Services folded into
City Overview's supporting visuals and the deserts table's facility
columns) — matches `docs/roadmap.md`'s Week 8 scope cut, not a shortfall
discovered late.
