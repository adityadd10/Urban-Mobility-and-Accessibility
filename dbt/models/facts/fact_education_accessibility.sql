-- Ported from sql/facts/fact_education_accessibility.sql (Week 5).
-- schools (OSM) hasn't landed yet — see docs/phase5_week5_scoring_report.md —
-- so this currently runs on colleges_universities alone. That's exactly
-- why the LEFT JOIN ON TRUE / NULL-vs-0 distinction here matters.

WITH facilities AS (
    SELECT osm_id, name, geog
    FROM {{ ref('stg_osm_features') }}
    WHERE category IN ('schools', 'colleges_universities')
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
    SELECT grid_id, COUNT_IF(distance_m <= 1000) AS facilities_within_radius
    FROM distances
    GROUP BY grid_id
)
SELECT n.grid_id, n.nearest_facility_name, n.nearest_facility_distance_m, c.facilities_within_radius
FROM nearest n
JOIN coverage c USING (grid_id)
