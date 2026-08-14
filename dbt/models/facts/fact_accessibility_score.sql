-- Ported from sql/facts/fact_accessibility_score.sql (Week 5). Weights are
-- config/scoring.yaml's component_weights (transit 0.40 / healthcare 0.35 /
-- education 0.25 — the redistribution math is documented in that file, not
-- re-derived here). Missing components are renormalized, not scored as 0
-- — see that file's header comment for the full reasoning.

WITH transit_scored AS (
    SELECT
        grid_id,
        GREATEST(0, LEAST(100, 100 * (1 - nearest_stop_distance_m / 1000))) * 0.6
      + LEAST(100, stops_within_500m * 10) * 0.4                             AS transit_score
    FROM {{ ref('fact_stop_accessibility') }}
),
healthcare_scored AS (
    SELECT
        grid_id,
        CASE WHEN nearest_facility_distance_m IS NULL THEN NULL ELSE
            GREATEST(0, LEAST(100, 100 * (1 - nearest_facility_distance_m / 2000))) * 0.6
          + LEAST(100, facilities_within_radius * 15) * 0.4
        END AS healthcare_score
    FROM {{ ref('fact_healthcare_accessibility') }}
),
education_scored AS (
    SELECT
        grid_id,
        CASE WHEN nearest_facility_distance_m IS NULL THEN NULL ELSE
            GREATEST(0, LEAST(100, 100 * (1 - nearest_facility_distance_m / 1000))) * 0.6
          + LEAST(100, facilities_within_radius * 15) * 0.4
        END AS education_score
    FROM {{ ref('fact_education_accessibility') }}
),
combined AS (
    SELECT
        g.grid_id,
        g.population_estimate,
        t.transit_score,
        h.healthcare_score,
        e.education_score,
        (COALESCE(t.transit_score, 0)    * IFF(t.transit_score    IS NOT NULL, 0.40, 0)
       + COALESCE(h.healthcare_score, 0) * IFF(h.healthcare_score IS NOT NULL, 0.35, 0)
       + COALESCE(e.education_score, 0)  * IFF(e.education_score  IS NOT NULL, 0.25, 0)
        ) AS weighted_sum,
        (IFF(t.transit_score    IS NOT NULL, 0.40, 0)
       + IFF(h.healthcare_score IS NOT NULL, 0.35, 0)
       + IFF(e.education_score  IS NOT NULL, 0.25, 0)
        ) AS weight_available
    FROM {{ ref('dim_grid') }} g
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
    weight_available AS score_weight_coverage,
    overall_accessibility_score,
    CASE
        WHEN overall_accessibility_score >= 80 THEN 'Highly Accessible'
        WHEN overall_accessibility_score >= 60 THEN 'Accessible'
        WHEN overall_accessibility_score >= 40 THEN 'Moderate'
        WHEN overall_accessibility_score >= 20 THEN 'Underserved'
        ELSE 'Mobility Desert'
    END AS accessibility_class,
    (overall_accessibility_score < 20 AND population_estimate > population_p75) AS is_mobility_desert
FROM with_percentile
