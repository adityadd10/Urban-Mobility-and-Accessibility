-- BUSINESS QUESTION: What is population-weighted accessibility citywide,
-- and by component? The headline KPI — SUM(population * score) /
-- SUM(population), so dense underserved areas count more than sparse ones.

SELECT
    ROUND(SUM(overall_accessibility_score * population_estimate) / SUM(population_estimate), 1) AS pop_weighted_overall_score,
    ROUND(SUM(transit_score * population_estimate) / SUM(population_estimate), 1)                AS pop_weighted_transit_score,
    ROUND(SUM(healthcare_score * population_estimate) / SUM(population_estimate), 1)              AS pop_weighted_healthcare_score,
    ROUND(SUM(education_score * population_estimate) / SUM(population_estimate), 1)               AS pop_weighted_education_score
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE population_estimate > 0;
