-- BUSINESS QUESTION: What is peak vs off-peak scheduled service?
-- (morning_peak/evening_peak/off_peak per config/scoring.yaml peak_hours)

SELECT
    time_period,
    feed_source,
    COUNT(*) AS scheduled_departures,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY feed_source), 1) AS pct_of_feed_departures
FROM URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES
GROUP BY time_period, feed_source
ORDER BY feed_source, time_period;
