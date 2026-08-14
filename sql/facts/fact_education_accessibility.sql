-- ANALYTICS.FACT_EDUCATION_ACCESSIBILITY
-- Same pattern as fact_healthcare_accessibility.sql — see its header
-- comment for why LEFT JOIN ON TRUE instead of CROSS JOIN matters here.
-- UDISE+ is NOT used as a spatial source (no coordinates — see
-- docs/data_inventory.md); OSM is the only spatial education layer.

CREATE OR REPLACE TABLE URBAN_MOBILITY_DB.ANALYTICS.FACT_EDUCATION_ACCESSIBILITY AS
WITH facilities AS (
    SELECT osm_id, name, geog
    FROM URBAN_MOBILITY_DB.STAGING.STG_OSM_FEATURES
    WHERE category IN ('schools', 'colleges_universities')   -- config/scoring.yaml education_score.osm_categories
),
distances AS (
    SELECT
        g.grid_id,
        f.osm_id,
        f.name,
        ST_DISTANCE(g.centroid_geog, f.geog) AS distance_m
    FROM URBAN_MOBILITY_DB.ANALYTICS.DIM_GRID g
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
    SELECT grid_id, COUNT_IF(distance_m <= 1000) AS facilities_within_radius  -- radius_m from config/scoring.yaml education_score
    FROM distances
    GROUP BY grid_id
)
SELECT n.grid_id, n.nearest_facility_name, n.nearest_facility_distance_m, c.facilities_within_radius
FROM nearest n
JOIN coverage c USING (grid_id);
