-- BUSINESS QUESTION: Where could a new transit stop potentially benefit
-- the most residents, and which candidate zones have the highest
-- improvement potential? POTENTIAL ACCESSIBILITY IMPACT — not a ridership
-- forecast (see mart_planning_scenarios.sql header for the full method).

SELECT
    candidate_id, candidate_lat, candidate_lon,
    population_served_500m,
    underserved_population_served_500m,
    current_score, projected_score, score_improvement
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_PLANNING_SCENARIOS
ORDER BY score_improvement DESC;
