-- BUSINESS QUESTION: How does scheduled service vary by hour?

SELECT
    scheduled_hour,
    feed_source,
    COUNT(*)                    AS scheduled_departures,
    COUNT(DISTINCT trip_id)     AS distinct_trips
FROM URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES
GROUP BY scheduled_hour, feed_source
ORDER BY scheduled_hour, feed_source;
