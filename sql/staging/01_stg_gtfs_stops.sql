-- STAGING.STG_GTFS_STOPS
--
-- Cleans + unions RAW.GTFS_STOPS (hmrl + tgsrtc, already combined via
-- feed_source in the raw load). Two real problems get fixed here, both
-- found during Phase 1/2 data discovery (docs/data_inventory.md):
--
-- 1. TGSRTC is a STATE-WIDE operator — its stops extend well outside
--    Greater Hyderabad. We filter to the real GHMC bbox (derived from the
--    actual boundary KML, data/raw/boundaries/hyderabad_bbox.json — not a
--    guessed box) with a small pad, or every zone-level metric downstream
--    would be diluted by out-of-city stops.
-- 2. HMRL's stops.txt has a station/platform hierarchy (location_type=1 is
--    a parent station, location_type=0/blank is a boarding platform under
--    it). We keep only boardable stops (location_type != '1') so a single
--    metro station doesn't get double-counted as "the station" AND "each
--    platform" in coverage/distance calculations.
--
-- A VIEW, not a TABLE — no storage cost, recomputed on demand (see the
-- Snowflake-free-trial memory: avoid unnecessary storage/compute on a trial
-- account).

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOPS AS
SELECT
    feed_source,
    stop_id,
    TRIM(stop_name)                    AS stop_name,
    stop_lat::FLOAT                    AS stop_lat,
    stop_lon::FLOAT                    AS stop_lon,
    ST_MAKEPOINT(stop_lon::FLOAT, stop_lat::FLOAT) AS stop_geog,
    zone_id,
    parent_station,
    CASE feed_source
        WHEN 'hmrl'   THEN 'metro'
        WHEN 'tgsrtc' THEN 'bus'
    END                                 AS mode
FROM URBAN_MOBILITY_DB.RAW.GTFS_STOPS
WHERE stop_lat IS NOT NULL
  AND stop_lon IS NOT NULL
  -- real Hyderabad bbox (data/raw/boundaries/hyderabad_bbox.json), padded ~2km
  AND stop_lat BETWEEN 17.2916377 - 0.02 AND 17.5608321 + 0.02
  AND stop_lon BETWEEN 78.2387067 - 0.02 AND 78.6223912 + 0.02
  AND COALESCE(location_type, '0') != '1'   -- drop HMRL parent-station rows, keep boardable platforms
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, stop_id ORDER BY loaded_at DESC) = 1;
