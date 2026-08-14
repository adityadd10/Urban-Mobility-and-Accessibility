-- BUSINESS QUESTION: Which zones have the lowest transit coverage?
-- (worst-served populated zones, by distance to nearest stop)

SELECT
    grid_id, centroid_lat, centroid_lon,
    ROUND(population_estimate) AS population,
    nearest_stop_name, ROUND(nearest_stop_distance_m) AS nearest_stop_distance_m
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE population_estimate > 0
ORDER BY nearest_stop_distance_m DESC
LIMIT 20;
