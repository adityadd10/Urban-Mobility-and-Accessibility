-- BUSINESS QUESTION: How many residents live in mobility deserts?
-- (score < 20 AND population above the 75th percentile — both conditions,
-- not score alone; config/scoring.yaml mobility_desert_definition)

SELECT
    COUNT(*) AS mobility_desert_zones,
    ROUND(SUM(population_estimate)) AS mobility_desert_population,
    ROUND(SUM(population_estimate) / (SELECT SUM(population_estimate) FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD) * 100, 2) AS pct_of_total_population
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE is_mobility_desert;
