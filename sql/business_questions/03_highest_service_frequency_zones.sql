-- BUSINESS QUESTION: Which zones have the highest scheduled service
-- frequency? (scheduled departures at each zone's nearest stop — SCHEDULED
-- service, not real-time/actual vehicle frequency, see docs/data_inventory.md)

WITH stop_departures AS (
    SELECT stop_id, COUNT(*) AS scheduled_departures
    FROM URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES
    GROUP BY stop_id
)
SELECT
    m.grid_id, ROUND(m.population_estimate) AS population,
    m.nearest_stop_name, m.nearest_stop_mode,
    COALESCE(sd.scheduled_departures, 0) AS nearest_stop_scheduled_departures
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD m
LEFT JOIN stop_departures sd ON sd.stop_id = m.nearest_stop_id
ORDER BY nearest_stop_scheduled_departures DESC
LIMIT 20;
