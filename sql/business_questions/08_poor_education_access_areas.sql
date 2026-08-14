-- BUSINESS QUESTION: Which areas have poor access to schools?
--
-- CAVEAT (see docs/phase5_week5_scoring_report.md): the OSM `schools`
-- category has not successfully loaded as of this query (Overpass outage,
-- Phase 2/5) — education_score currently reflects `colleges_universities`
-- only. Treat this result as illustrative of the methodology, not a final
-- education-access finding, until `schools` lands.

SELECT
    grid_id, centroid_lat, centroid_lon,
    ROUND(population_estimate) AS population,
    education_score, nearest_school_name, ROUND(nearest_school_distance_m) AS nearest_school_distance_m
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE education_score < 20 AND population_estimate > 0
ORDER BY population_estimate DESC
LIMIT 20;
