-- BUSINESS QUESTION: What percentage of the population lives within 500m /
-- 1km of a transit stop?

SELECT
    ROUND(SUM(population_estimate)) AS total_population,
    ROUND(SUM(CASE WHEN covered_500m  THEN population_estimate ELSE 0 END)) AS population_within_500m,
    ROUND(SUM(CASE WHEN covered_1000m THEN population_estimate ELSE 0 END)) AS population_within_1km,
    ROUND(SUM(CASE WHEN covered_500m  THEN population_estimate ELSE 0 END) / SUM(population_estimate) * 100, 1) AS pct_within_500m,
    ROUND(SUM(CASE WHEN covered_1000m THEN population_estimate ELSE 0 END) / SUM(population_estimate) * 100, 1) AS pct_within_1km
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD;
