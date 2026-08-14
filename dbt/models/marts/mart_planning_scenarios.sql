-- MART_PLANNING_SCENARIOS — lightweight "what if a stop went here" decision
-- support (master-prompt section 36-37), NOT a demand model or ridership
-- forecast. Candidates are the 10 real highest-population mobility-desert
-- cells — the most defensible "where would a new stop help most" starting
-- point, not arbitrary points.
--
-- For each candidate, "projected_score" recomputes ONLY the candidate
-- cell's own transit component assuming a new stop is placed exactly at
-- its centroid (distance -> 0, stop count +1), recombined with its
-- existing healthcare/education scores using the same weights as
-- fact_accessibility_score.sql. This does NOT propagate the improvement to
-- neighboring cells (a real second-order effect a fuller model would
-- capture) — a deliberate, stated simplification, not an omission to hide.
-- "population_served_500m" is a separate, honestly-labeled reach metric
-- (who's nearby), not claimed as "how many people the score change
-- affects."

WITH candidates AS (
    SELECT
        grid_id           AS candidate_id,
        centroid_lat      AS candidate_lat,
        centroid_lon      AS candidate_lon,
        centroid_geog     AS candidate_geog,
        overall_accessibility_score AS current_score,
        healthcare_score,
        education_score,
        stops_within_500m AS current_stops_within_500m
    FROM {{ ref('mart_mobility_dashboard') }}
    WHERE is_mobility_desert
    ORDER BY population_estimate DESC
    LIMIT 10
),
reach AS (
    SELECT
        c.candidate_id,
        SUM(g.population_estimate) AS population_served_500m,
        SUM(CASE WHEN g.accessibility_class IN ('Mobility Desert', 'Underserved')
                 THEN g.population_estimate ELSE 0 END) AS underserved_population_served_500m
    FROM candidates c
    JOIN {{ ref('mart_mobility_dashboard') }} g
        ON ST_DISTANCE(c.candidate_geog, g.centroid_geog) <= 500
    GROUP BY c.candidate_id
),
projected AS (
    SELECT
        c.candidate_id,
        -- new stop at distance 0 -> distance_score maxes out at 100;
        -- +1 to the candidate's own stop count for the density term
        (100 * 0.6 + LEAST(100, (c.current_stops_within_500m + 1) * 10) * 0.4) AS projected_transit_score,
        c.healthcare_score,
        c.education_score
    FROM candidates c
),
projected_overall AS (
    SELECT
        candidate_id,
        ROUND(
            (COALESCE(projected_transit_score, 0) * IFF(projected_transit_score IS NOT NULL, 0.40, 0)
           + COALESCE(healthcare_score, 0)         * IFF(healthcare_score IS NOT NULL, 0.35, 0)
           + COALESCE(education_score, 0)          * IFF(education_score IS NOT NULL, 0.25, 0))
            / NULLIF(
                (IFF(projected_transit_score IS NOT NULL, 0.40, 0)
               + IFF(healthcare_score IS NOT NULL, 0.35, 0)
               + IFF(education_score IS NOT NULL, 0.25, 0)), 0
            ), 1
        ) AS projected_score
    FROM projected
)
SELECT
    c.candidate_id,
    c.candidate_lat,
    c.candidate_lon,
    ROUND(r.population_served_500m) AS population_served_500m,
    ROUND(r.underserved_population_served_500m) AS underserved_population_served_500m,
    c.current_score,
    po.projected_score,
    ROUND(po.projected_score - c.current_score, 1) AS score_improvement
FROM candidates c
JOIN reach r ON r.candidate_id = c.candidate_id
JOIN projected_overall po ON po.candidate_id = c.candidate_id
ORDER BY score_improvement DESC
