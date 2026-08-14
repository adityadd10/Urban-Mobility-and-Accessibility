-- Ported from sql/facts/fact_healthcare_accessibility.sql (Week 5).
-- LEFT JOIN ON TRUE (not CROSS JOIN): every grid cell must get a row even
-- if an OSM category hasn't landed, so fact_accessibility_score.sql can
-- tell "no data" (NULL) apart from "zero facilities nearby" (0).

WITH facilities AS (
    SELECT osm_id, name, geog
    FROM {{ ref('stg_osm_features') }}
    WHERE category IN ('hospitals', 'clinics')
),
distances AS (
    SELECT
        g.grid_id,
        f.osm_id,
        f.name,
        ST_DISTANCE(g.centroid_geog, f.geog) AS distance_m
    FROM {{ ref('dim_grid') }} g
    LEFT JOIN facilities f ON TRUE
),
nearest AS (
    SELECT
        grid_id,
        name       AS nearest_facility_name,
        distance_m AS nearest_facility_distance_m
    FROM distances
    QUALIFY ROW_NUMBER() OVER (PARTITION BY grid_id ORDER BY distance_m ASC NULLS LAST) = 1
),
coverage AS (
    SELECT grid_id, COUNT_IF(distance_m <= 2000) AS facilities_within_radius
    FROM distances
    GROUP BY grid_id
)
SELECT n.grid_id, n.nearest_facility_name, n.nearest_facility_distance_m, c.facilities_within_radius
FROM nearest n
JOIN coverage c USING (grid_id)
