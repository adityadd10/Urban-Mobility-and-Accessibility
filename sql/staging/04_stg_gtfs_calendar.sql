-- STAGING.STG_GTFS_CALENDAR
-- Distinguishes weekday vs weekend service — needed for the "scheduled
-- service, weekday vs weekend" business questions in Week 8.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_GTFS_CALENDAR AS
SELECT
    feed_source,
    service_id,
    monday, tuesday, wednesday, thursday, friday, saturday, sunday,
    (monday OR tuesday OR wednesday OR thursday OR friday) AS runs_weekday,
    (saturday OR sunday)                                   AS runs_weekend,
    TRY_TO_DATE(start_date, 'YYYYMMDD') AS start_date,
    TRY_TO_DATE(end_date, 'YYYYMMDD')   AS end_date
FROM URBAN_MOBILITY_DB.RAW.GTFS_CALENDAR
WHERE service_id IS NOT NULL;
