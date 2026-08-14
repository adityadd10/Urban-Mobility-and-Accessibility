-- Ported from sql/staging/01_stg_gtfs_stops.sql (Week 3) — same logic,
-- now a dbt model. See that file's original header for the full reasoning;
-- summarized here:
--   1. TGSRTC is state-wide — filtered to the real Hyderabad bbox (padded
--      ~2km) derived from the actual GHMC boundary, not a guessed box.
--   2. HMRL's stops.txt has a station/platform hierarchy — parent-station
--      rows (location_type='1') are dropped so a metro station isn't
--      double-counted as both "the station" and "each platform."

SELECT
    feed_source || '_' || stop_id AS stop_key,   -- surrogate key: stop_id alone isn't unique across feeds
    feed_source,
    stop_id,
    TRIM(stop_name)                                AS stop_name,
    stop_lat::FLOAT                                AS stop_lat,
    stop_lon::FLOAT                                AS stop_lon,
    ST_MAKEPOINT(stop_lon::FLOAT, stop_lat::FLOAT)  AS stop_geog,
    zone_id,
    parent_station,
    CASE feed_source
        WHEN 'hmrl'   THEN 'metro'
        WHEN 'tgsrtc' THEN 'bus'
    END                                             AS mode
FROM {{ source('raw', 'gtfs_stops') }}
WHERE stop_lat IS NOT NULL
  AND stop_lon IS NOT NULL
  AND stop_lat BETWEEN 17.2916377 - 0.02 AND 17.5608321 + 0.02
  AND stop_lon BETWEEN 78.2387067 - 0.02 AND 78.6223912 + 0.02
  AND COALESCE(location_type, '0') != '1'
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, stop_id ORDER BY loaded_at DESC) = 1
