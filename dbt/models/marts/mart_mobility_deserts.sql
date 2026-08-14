-- MART_MOBILITY_DESERTS — the signature Power BI page. Every zone classed
-- as underserved-or-worse, ranked by population served worst — directly
-- answers master-prompt business question "rank the top 20 underserved
-- high-population areas," extended to every qualifying zone (not just 20)
-- so Power BI's own table visual can page/filter it.

SELECT
    grid_id,
    centroid_lat,
    centroid_lon,
    ROUND(population_estimate) AS population,
    overall_accessibility_score,
    accessibility_class,
    is_mobility_desert,
    transit_score,
    nearest_stop_name,
    nearest_stop_distance_m,
    healthcare_score,
    nearest_hospital_name,
    nearest_hospital_distance_m,
    education_score,
    nearest_school_name,
    nearest_school_distance_m,
    RANK() OVER (ORDER BY population_estimate DESC) AS rank_by_population
FROM {{ ref('mart_mobility_dashboard') }}
WHERE accessibility_class IN ('Mobility Desert', 'Underserved')
ORDER BY population_estimate DESC
