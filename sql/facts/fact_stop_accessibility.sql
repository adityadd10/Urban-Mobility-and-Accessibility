-- ANALYTICS.FACT_STOP_ACCESSIBILITY
--
-- One row per grid cell: nearest transit stop + how many stops fall within
-- 500m/1000m. This is the direct input to the transit component of the
-- accessibility score (Week 5) and the transit-coverage business questions
-- (Week 8).
--
-- Cross join is ~4,900 grid cells x ~3,400 stops ≈ 16.7M row comparisons —
-- trivial for a columnar warehouse at this scale (single-digit seconds on
-- XSMALL), so no bounding-box pre-filter is applied. Worth revisiting only
-- if the grid or stop count grows by an order of magnitude.

CREATE OR REPLACE TABLE URBAN_MOBILITY_DB.ANALYTICS.FACT_STOP_ACCESSIBILITY AS
WITH distances AS (
    SELECT
        g.grid_id,
        s.stop_id,
        s.stop_name,
        s.mode,
        ST_DISTANCE(g.centroid_geog, s.stop_geog) AS distance_m
    FROM URBAN_MOBILITY_DB.ANALYTICS.DIM_GRID g
    CROSS JOIN URBAN_MOBILITY_DB.STAGING.STG_GTFS_STOPS s
),
nearest AS (
    SELECT
        grid_id,
        stop_id   AS nearest_stop_id,
        stop_name AS nearest_stop_name,
        mode      AS nearest_stop_mode,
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
JOIN coverage c USING (grid_id);
