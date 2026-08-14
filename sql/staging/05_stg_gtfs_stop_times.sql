-- STAGING.STG_GTFS_STOP_TIMES
--
-- The biggest raw table (1.19M rows) — this is a VIEW on purpose, not a
-- TABLE: querying it (e.g. GROUP BY hour) scans data on demand rather than
-- paying to materialize+store a 1M+ row copy on a trial-credit account.
--
-- GTFS allows arrival/departure times past "24:00:00" for trips that run
-- into the next service day (e.g. "25:14:00" = 1:14 AM the next day). We
-- keep the raw text AND a normalized 0-23 hour-of-day column
-- (scheduled_hour) for "service by hour" analysis, plus a flag for whether
-- the original hour value rolled past midnight.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOP_TIMES AS
SELECT
    feed_source,
    trip_id,
    stop_id,
    stop_sequence::INT                  AS stop_sequence,
    arrival_time,
    departure_time,
    TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT) AS raw_hour,
    MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) AS scheduled_hour,
    TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT) >= 24    AS is_next_day_service,
    CASE
        WHEN MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) BETWEEN 7 AND 10  THEN 'morning_peak'
        WHEN MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) BETWEEN 17 AND 20 THEN 'evening_peak'
        ELSE 'off_peak'
    END                                  AS time_period
FROM URBAN_MOBILITY_DB.RAW.GTFS_STOP_TIMES
WHERE trip_id IS NOT NULL
  AND stop_id IS NOT NULL
  AND departure_time IS NOT NULL;
