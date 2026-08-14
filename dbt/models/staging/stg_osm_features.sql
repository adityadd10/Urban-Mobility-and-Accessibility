-- Ported from sql/staging/06_stg_osm_features.sql.

SELECT
    category || '_' || osm_id AS osm_feature_key,
    category,
    osm_id,
    element_type,
    lat,
    lon,
    ST_MAKEPOINT(lon, lat)                          AS geog,
    PARSE_JSON(tags_json):"name"::STRING            AS name,
    PARSE_JSON(tags_json):"amenity"::STRING         AS amenity_tag,
    tags_json
FROM {{ source('raw', 'osm_features') }}
WHERE lat IS NOT NULL
  AND lon IS NOT NULL
  AND lat BETWEEN 17.2916377 - 0.02 AND 17.5608321 + 0.02
  AND lon BETWEEN 78.2387067 - 0.02 AND 78.6223912 + 0.02
QUALIFY ROW_NUMBER() OVER (PARTITION BY category, osm_id ORDER BY loaded_at DESC) = 1
