-- MART_MOBILITY_DASHBOARD — the single wide table Power BI's City Overview
-- and Transit Performance pages read from. One row per 500m grid cell
-- ("zone" throughout this project — see docs/methodology.md for why ward-
-- level zones aren't used: parsing GHMC's ward KML into real polygons was
-- out of scope, documented rather than faked).

SELECT
    g.grid_id,
    g.row_idx,
    g.col_idx,
    g.centroid_lat,
    g.centroid_lon,
    g.centroid_geog,
    g.population_estimate,

    s.nearest_stop_id,
    s.nearest_stop_name,
    s.nearest_stop_mode,
    ROUND(s.nearest_stop_distance_m, 1) AS nearest_stop_distance_m,
    s.stops_within_500m,
    s.stops_within_1000m,
    s.metro_stops_within_500m,
    s.bus_stops_within_500m,
    s.covered_500m,
    s.covered_1000m,

    h.nearest_facility_name  AS nearest_hospital_name,
    ROUND(h.nearest_facility_distance_m, 1) AS nearest_hospital_distance_m,
    h.facilities_within_radius AS hospitals_within_2000m,

    e.nearest_facility_name  AS nearest_school_name,
    ROUND(e.nearest_facility_distance_m, 1) AS nearest_school_distance_m,
    e.facilities_within_radius AS schools_within_1000m,

    a.transit_score,
    a.healthcare_score,
    a.education_score,
    a.score_weight_coverage,
    a.overall_accessibility_score,
    a.accessibility_class,
    a.is_mobility_desert

FROM {{ ref('dim_grid') }} g
LEFT JOIN {{ ref('fact_stop_accessibility') }}         s USING (grid_id)
LEFT JOIN {{ ref('fact_healthcare_accessibility') }}   h USING (grid_id)
LEFT JOIN {{ ref('fact_education_accessibility') }}    e USING (grid_id)
LEFT JOIN {{ ref('fact_accessibility_score') }}        a USING (grid_id)
