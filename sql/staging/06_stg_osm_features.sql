-- STAGING.STG_OSM_FEATURES
--
-- RAW.OSM_FEATURES is one generic table for every OSM category (hospitals,
-- clinics, schools, ...) with tags stored as a JSON string
-- (see ingestion/osm/extract_osm.py + src/warehouse/load_raw.py). This view
-- parses the JSON once and pulls out `name`, so downstream models don't
-- each re-parse it. Only `hospitals` has real rows right now (the other 6
-- OSM categories are still pending — see docs/phase2_ingestion_report.md);
-- this view works unchanged once they land, no code change needed.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_OSM_FEATURES AS
SELECT
    category,
    osm_id,
    element_type,
    lat,
    lon,
    ST_MAKEPOINT(lon, lat)                          AS geog,
    PARSE_JSON(tags_json):"name"::STRING            AS name,
    PARSE_JSON(tags_json):"amenity"::STRING         AS amenity_tag,
    tags_json
FROM URBAN_MOBILITY_DB.RAW.OSM_FEATURES
WHERE lat IS NOT NULL
  AND lon IS NOT NULL
  -- real Hyderabad bbox, same pad as stg_gtfs_stops — OSM queries were
  -- already bbox-scoped at extraction time (ingestion/osm/extract_osm.py),
  -- this is a defensive re-check, not the primary filter.
  AND lat BETWEEN 17.2916377 - 0.02 AND 17.5608321 + 0.02
  AND lon BETWEEN 78.2387067 - 0.02 AND 78.6223912 + 0.02
QUALIFY ROW_NUMBER() OVER (PARTITION BY category, osm_id ORDER BY loaded_at DESC) = 1;
