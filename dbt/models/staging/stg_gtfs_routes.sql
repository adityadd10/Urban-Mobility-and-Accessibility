-- Ported from sql/staging/02_stg_gtfs_routes.sql.
-- route_type is the GTFS-spec integer code — mapped to a readable label.

SELECT
    feed_source || '_' || route_id AS route_key,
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
FROM {{ source('raw', 'gtfs_routes') }}
WHERE route_id IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY feed_source, route_id ORDER BY loaded_at DESC) = 1
