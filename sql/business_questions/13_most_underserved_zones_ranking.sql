-- BUSINESS QUESTION: Which neighborhoods are most underserved? Top 20
-- highest-population zones classed Mobility Desert or Underserved — the
-- signature ranking (mirrors ANALYTICS.MART_MOBILITY_DESERTS, standalone
-- here as its own runnable business-question query).

SELECT
    grid_id, centroid_lat, centroid_lon,
    ROUND(population_estimate) AS population,
    overall_accessibility_score, accessibility_class,
    transit_score, healthcare_score, education_score
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE accessibility_class IN ('Mobility Desert', 'Underserved')
ORDER BY population_estimate DESC
LIMIT 20;
