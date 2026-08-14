-- STAGING.STG_GTFS_TRIPS
-- Thin cleanup — mainly exists so downstream models join against a
-- de-duplicated, typed trips table rather than RAW directly.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_GTFS_TRIPS AS
SELECT
    feed_source,
    trip_id,
    route_id,
    service_id,
    direction_id::INT                  AS direction_id,
    COALESCE(trip_headsign, trip_short_name) AS trip_label,
    shape_id
FROM URBAN_MOBILITY_DB.RAW.GTFS_TRIPS
WHERE trip_id IS NOT NULL
  AND route_id IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, trip_id ORDER BY loaded_at DESC) = 1;
