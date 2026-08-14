-- BUSINESS QUESTION: Which zones have the highest number of distinct
-- routes serving them (route diversity at each zone's nearest stop)?

WITH stop_routes AS (
    SELECT st.stop_id, COUNT(DISTINCT t.route_id) AS distinct_routes
    FROM URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES st
    JOIN URBAN_MOBILITY_DB.STAGING.STG_GTFS_TRIPS t
        ON t.trip_id = st.trip_id AND t.feed_source = st.feed_source
    GROUP BY st.stop_id
)
SELECT
    m.grid_id, ROUND(m.population_estimate) AS population,
    m.nearest_stop_name, m.nearest_stop_mode,
    COALESCE(sr.distinct_routes, 0) AS routes_at_nearest_stop
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD m
LEFT JOIN stop_routes sr ON sr.stop_id = m.nearest_stop_id
ORDER BY routes_at_nearest_stop DESC
LIMIT 20;
