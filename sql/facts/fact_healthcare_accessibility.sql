-- ANALYTICS.FACT_HEALTHCARE_ACCESSIBILITY
--
-- Nearest hospital/clinic + facility count within radius, per grid cell —
-- same pattern as fact_stop_accessibility.sql, but LEFT JOIN ON TRUE
-- instead of CROSS JOIN: transit stops are guaranteed non-empty, but OSM
-- healthcare categories may not all have landed yet (see
-- docs/phase2_ingestion_report.md), so every grid cell must still get a row
-- — with a NULL nearest-distance and 0 facility count — rather than the
-- whole fact table silently going empty if STG_OSM_FEATURES has 0 matching
-- rows. fact_accessibility_score.sql relies on this NULL-vs-0 distinction
-- to renormalize weights instead of scoring a missing category as 0.

CREATE OR REPLACE TABLE URBAN_MOBILITY_DB.ANALYTICS.FACT_HEALTHCARE_ACCESSIBILITY AS
WITH facilities AS (
    SELECT osm_id, name, geog
    FROM URBAN_MOBILITY_DB.STAGING.STG_OSM_FEATURES
    WHERE category IN ('hospitals', 'clinics')   -- config/scoring.yaml healthcare_score.osm_categories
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
    SELECT grid_id, COUNT_IF(distance_m <= 2000) AS facilities_within_radius  -- radius_m from config/scoring.yaml healthcare_score
    FROM distances
    GROUP BY grid_id
)
SELECT n.grid_id, n.nearest_facility_name, n.nearest_facility_distance_m, c.facilities_within_radius
FROM nearest n
JOIN coverage c USING (grid_id);
