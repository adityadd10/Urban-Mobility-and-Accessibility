-- BUSINESS QUESTION: Which COVERED zones (a stop exists within 1km) have
-- the lowest scheduled service frequency? Distinguishes "no stop nearby"
-- (question 02) from "a stop exists but barely gets served."

WITH stop_departures AS (
    SELECT stop_id, COUNT(*) AS scheduled_departures
    FROM URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES
    GROUP BY stop_id
)
SELECT
    m.grid_id, ROUND(m.population_estimate) AS population,
    m.nearest_stop_name, m.nearest_stop_mode,
    ROUND(m.nearest_stop_distance_m) AS nearest_stop_distance_m,
    COALESCE(sd.scheduled_departures, 0) AS nearest_stop_scheduled_departures
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD m
LEFT JOIN stop_departures sd ON sd.stop_id = m.nearest_stop_id
WHERE m.covered_1000m AND m.population_estimate > 0
ORDER BY nearest_stop_scheduled_departures ASC
LIMIT 20;
