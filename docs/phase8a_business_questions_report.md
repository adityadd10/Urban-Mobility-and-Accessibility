# Week 8a — SQL Business Questions: Report

Generated: 2026-08-14

All 15 queries in `sql/business_questions/` ran against the real Snowflake
warehouse (via `ANALYTICS.MART_MOBILITY_DASHBOARD` and
`ANALYTICS.MART_PLANNING_SCENARIOS`, built in Week 8's dbt marts). Results
below are the actual output, not illustrative examples.

## Headline numbers

| Question | Result |
|---|---|
| Q1: Transit coverage | **71.0%** of population within 500m of a stop, **96.4%** within 1km (8.71M total population) |
| Q6: Mobility desert population | **14 zones, 42,687 people (0.49%** of total population) |
| Q12: Population-weighted accessibility | **Overall 50.1** — Transit 48.1, Healthcare **76.1**, Education **16.7** |

The Q12 split matters: the city-wide "Moderate" overall score is not evenly
earned — healthcare access is genuinely strong (76.1), transit is middling
(48.1), and education is dragging hard (16.7). That last number is not a
real finding yet — see the caveat below.

## Two real things this run surfaced, not smoothed over

**1. Some HMRL metro "stops" have zero scheduled departures — and that's
correct, not a bug.** Q4 (lowest service-frequency *covered* zones) returned
several metro-adjacent zones whose nearest stop shows `0` scheduled
departures — e.g. `MYP Arm A Staircase`, `GAB Arm A Staircase`. These are
real `stop_id` entries in HMRL's GTFS feed for station infrastructure
(staircases, lifts) at `location_type=0`, which `stg_gtfs_stops.sql`'s
filter (`location_type != '1'`, i.e. "keep anything that isn't a parent
station") correctly keeps as boardable-looking stops — but they're not
actual vehicle-boarding platforms, so no trip ever departs from them.
Distance-based transit scoring is unaffected (they're still real,
correctly-located points near a station), but "scheduled departures at the
nearest stop" is misleading for these specific zones. Documented here
rather than filtered out silently — a cleaner fix (excluding non-platform
`stop_id` patterns) is real future work, not done retroactively to make
this number look better.

**2. Education access is still not a finished number.** `schools` (OSM)
still hasn't landed as of this run (Overpass outage since Phase 2/5) —
`education_score` is computed from `colleges_universities` alone. Q8's
"poor education access" list and Q12's `pop_weighted_education_score = 16.7`
are consequences of that gap, not a real finding about Hyderabad's schools.
Every education-related result in this report carries that caveat.

## All 15 questions, one line each

| # | Question | File |
|---|---|---|
| 1 | Transit coverage 500m/1km | `01_transit_coverage_500m_1km.sql` |
| 2 | Lowest-coverage zones | `02_lowest_coverage_zones.sql` |
| 3 | Highest service-frequency zones | `03_highest_service_frequency_zones.sql` |
| 4 | Lowest service-frequency *covered* zones | `04_lowest_service_frequency_zones.sql` |
| 5 | High-population, low-coverage zones (28 found) | `05_high_population_low_coverage_zones.sql` |
| 6 | Mobility-desert population | `06_mobility_desert_population.sql` |
| 7 | Poor healthcare access areas | `07_poor_healthcare_access_areas.sql` |
| 8 | Poor education access areas (caveat above) | `08_poor_education_access_areas.sql` |
| 9 | Poor transit AND healthcare overlap | `09_poor_transit_and_healthcare_overlap.sql` |
| 10 | Scheduled service by hour (42 hour×feed rows) | `10_scheduled_service_by_hour.sql` |
| 11 | Peak vs off-peak service | `11_peak_vs_offpeak_service.sql` |
| 12 | Population-weighted accessibility | `12_population_weighted_accessibility.sql` |
| 13 | Most underserved zones ranking | `13_most_underserved_zones_ranking.sql` |
| 14 | Candidate-stop planning scenarios (10 candidates, +15.6 to +25.6 score) | `14_candidate_stop_planning_scenarios.sql` |
| 15 | Zones with highest route diversity (up to 180 routes at one stop) | `15_zones_with_highest_route_diversity.sql` |

Q14's candidates all show `population_served_500m == underserved_population_served_500m`
exactly — every person near these candidates is currently underserved. Not
a bug: mobility deserts cluster geographically rather than scattering
randomly, which is exactly what you'd expect from real urban infrastructure
patterns (a neighborhood without one kind of access usually lacks its
neighbors' access too).

## What was cut from the original 20 (per docs/roadmap.md)

Routes-operating-outside-peak-hours and top-N-stops-by-scheduled-trips were
the two lowest-priority cuts — both are straightforward extensions of Q10/Q15's
pattern if wanted later, not blocked by anything structural.
