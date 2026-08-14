-- ANALYTICS.FACT_ACCESSIBILITY_SCORE
--
-- Combines transit/healthcare/education into one 0-100 overall score per
-- grid cell, classifies it into the 5 bands, and flags mobility deserts.
-- This is a PROJECT-DEFINED analytical framework (config/scoring.yaml),
-- not an official index — every weight/threshold/radius used here traces
-- back to that file, not a number invented in this SQL.
--
-- MISSING-COMPONENT HANDLING: if a component score is NULL for a cell (e.g.
-- education_score is NULL everywhere because no school data has landed
-- yet), the overall score is a weighted average of only the components that
-- ARE present, with their weights renormalized to sum to 1 — never treated
-- as a silent 0. A cell with only a transit score is scored 100% on
-- transit, not scored as if it failed healthcare/education. This is what
-- weighted_sum / weight_available (instead of weighted_sum alone) does
-- below.
--
-- Each per-component score is (distance_score * 0.6 + density_score * 0.4)
-- — sub-weights from config/scoring.yaml's transit_score/healthcare_score/
-- education_score.sub_weights, currently identical across all three for
-- simplicity (documented, not hidden — a real project might tune these
-- independently per component later).

CREATE OR REPLACE TABLE URBAN_MOBILITY_DB.ANALYTICS.FACT_ACCESSIBILITY_SCORE AS
WITH transit_scored AS (
    SELECT
        grid_id,
        GREATEST(0, LEAST(100, 100 * (1 - nearest_stop_distance_m / 1000))) * 0.6
      + LEAST(100, stops_within_500m * 10) * 0.4                             AS transit_score
    FROM URBAN_MOBILITY_DB.ANALYTICS.FACT_STOP_ACCESSIBILITY
),
healthcare_scored AS (
    SELECT
        grid_id,
        CASE WHEN nearest_facility_distance_m IS NULL THEN NULL ELSE
            GREATEST(0, LEAST(100, 100 * (1 - nearest_facility_distance_m / 2000))) * 0.6
          + LEAST(100, facilities_within_radius * 15) * 0.4
        END AS healthcare_score
    FROM URBAN_MOBILITY_DB.ANALYTICS.FACT_HEALTHCARE_ACCESSIBILITY
),
education_scored AS (
    SELECT
        grid_id,
        CASE WHEN nearest_facility_distance_m IS NULL THEN NULL ELSE
            GREATEST(0, LEAST(100, 100 * (1 - nearest_facility_distance_m / 1000))) * 0.6
          + LEAST(100, facilities_within_radius * 15) * 0.4
        END AS education_score
    FROM URBAN_MOBILITY_DB.ANALYTICS.FACT_EDUCATION_ACCESSIBILITY
),
combined AS (
    SELECT
        g.grid_id,
        g.population_estimate,
        t.transit_score,
        h.healthcare_score,
        e.education_score,
        -- config/scoring.yaml component_weights (post employment/emergency redistribution)
        (COALESCE(t.transit_score, 0)    * IFF(t.transit_score    IS NOT NULL, 0.40, 0)
       + COALESCE(h.healthcare_score, 0) * IFF(h.healthcare_score IS NOT NULL, 0.35, 0)
       + COALESCE(e.education_score, 0)  * IFF(e.education_score  IS NOT NULL, 0.25, 0)
        ) AS weighted_sum,
        (IFF(t.transit_score    IS NOT NULL, 0.40, 0)
       + IFF(h.healthcare_score IS NOT NULL, 0.35, 0)
       + IFF(e.education_score  IS NOT NULL, 0.25, 0)
        ) AS weight_available
    FROM URBAN_MOBILITY_DB.ANALYTICS.DIM_GRID g
    LEFT JOIN transit_scored    t USING (grid_id)
    LEFT JOIN healthcare_scored h USING (grid_id)
    LEFT JOIN education_scored  e USING (grid_id)
),
scored AS (
    SELECT
        *,
        ROUND(weighted_sum / NULLIF(weight_available, 0), 1) AS overall_accessibility_score
    FROM combined
),
with_percentile AS (
    SELECT
        *,
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY population_estimate) OVER () AS population_p75
    FROM scored
)
SELECT
    grid_id,
    population_estimate,
    transit_score,
    healthcare_score,
    education_score,
    weight_available AS score_weight_coverage,   -- 1.0 = all 3 components present; <1.0 = some missing, renormalized
    overall_accessibility_score,
    CASE
        WHEN overall_accessibility_score >= 80 THEN 'Highly Accessible'
        WHEN overall_accessibility_score >= 60 THEN 'Accessible'
        WHEN overall_accessibility_score >= 40 THEN 'Moderate'
        WHEN overall_accessibility_score >= 20 THEN 'Underserved'
        ELSE 'Mobility Desert'
    END AS accessibility_class,
    -- mobility_desert_definition from config/scoring.yaml: score below 20 AND
    -- population above the 75th percentile — NOT score alone (an empty field
    -- scoring 0 is not a mobility desert; a dense, poorly-served area is).
    (overall_accessibility_score < 20 AND population_estimate > population_p75) AS is_mobility_desert
FROM with_percentile;
