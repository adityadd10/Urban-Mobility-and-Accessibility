-- Ported from sql/facts/fact_stop_accessibility.sql (Week 4).
-- ~4,900 grid cells x ~3,400 stops cross join — trivial at this scale on
-- XSMALL, no bounding-box pre-filter needed (see original file's comment).

WITH distances AS (
    SELECT
        g.grid_id,
        s.stop_id,
        s.stop_name,
        s.mode,
        ST_DISTANCE(g.centroid_geog, s.stop_geog) AS distance_m
    FROM {{ ref('dim_grid') }} g
    CROSS JOIN {{ ref('stg_gtfs_stops') }} s
),
nearest AS (
    SELECT
        grid_id,
        stop_id    AS nearest_stop_id,
        stop_name  AS nearest_stop_name,
        mode       AS nearest_stop_mode,
        distance_m AS nearest_stop_distance_m
    FROM distances
    QUALIFY ROW_NUMBER() OVER (PARTITION BY grid_id ORDER BY distance_m ASC) = 1
),
coverage AS (
    SELECT
        grid_id,
        COUNT_IF(distance_m <= 500)                    AS stops_within_500m,
        COUNT_IF(distance_m <= 1000)                   AS stops_within_1000m,
        COUNT_IF(distance_m <= 500 AND mode = 'metro') AS metro_stops_within_500m,
        COUNT_IF(distance_m <= 500 AND mode = 'bus')   AS bus_stops_within_500m
    FROM distances
    GROUP BY grid_id
)
SELECT
    n.grid_id,
    n.nearest_stop_id,
    n.nearest_stop_name,
    n.nearest_stop_mode,
    n.nearest_stop_distance_m,
    c.stops_within_500m,
    c.stops_within_1000m,
    c.metro_stops_within_500m,
    c.bus_stops_within_500m,
    (n.nearest_stop_distance_m <= 500)  AS covered_500m,
    (n.nearest_stop_distance_m <= 1000) AS covered_1000m
FROM nearest n
JOIN coverage c USING (grid_id)
