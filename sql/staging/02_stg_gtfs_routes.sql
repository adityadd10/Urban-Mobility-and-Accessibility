-- STAGING.STG_GTFS_ROUTES
--
-- route_type is a GTFS-spec integer code (docs: https://gtfs.org/schedule/reference/#routestxt)
-- — mapped to a readable label so downstream marts/dashboards don't need to
-- know the spec by heart.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_GTFS_ROUTES AS
SELECT
    feed_source,
    route_id,
    agency_id,
    COALESCE(NULLIF(route_short_name, ''), route_long_name) AS route_name,
    route_long_name,
    route_type::INT                    AS route_type,
    CASE route_type::INT
        WHEN 0 THEN 'tram'
        WHEN 1 THEN 'metro'
        WHEN 2 THEN 'rail'
        WHEN 3 THEN 'bus'
        WHEN 4 THEN 'ferry'
        ELSE 'other'
    END                                 AS mode,
    route_color,
    route_text_color
FROM URBAN_MOBILITY_DB.RAW.GTFS_ROUTES
WHERE route_id IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, route_id ORDER BY loaded_at DESC) = 1;
