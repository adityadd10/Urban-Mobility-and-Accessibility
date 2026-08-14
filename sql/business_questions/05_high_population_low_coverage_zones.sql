-- BUSINESS QUESTION: Which high-population zones have poor transit
-- coverage? (top quartile population, no stop within 1km)

WITH pop_p75 AS (
    SELECT PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY population_estimate) AS p75
    FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
)
SELECT
    m.grid_id, m.centroid_lat, m.centroid_lon,
    ROUND(m.population_estimate) AS population,
    ROUND(m.nearest_stop_distance_m) AS nearest_stop_distance_m
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD m, pop_p75
WHERE m.population_estimate > pop_p75.p75
  AND NOT m.covered_1000m
ORDER BY m.population_estimate DESC;
