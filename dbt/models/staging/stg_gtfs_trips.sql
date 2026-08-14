-- Ported from sql/staging/03_stg_gtfs_trips.sql.

SELECT
    feed_source || '_' || trip_id AS trip_key,
    feed_source,
    trip_id,
    route_id,
    service_id,
    direction_id::INT                  AS direction_id,
    COALESCE(trip_headsign, trip_short_name) AS trip_label,
    shape_id
FROM {{ source('raw', 'gtfs_trips') }}
WHERE trip_id IS NOT NULL
  AND route_id IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, trip_id ORDER BY loaded_at DESC) = 1
