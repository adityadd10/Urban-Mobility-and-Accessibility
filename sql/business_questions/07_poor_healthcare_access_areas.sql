-- BUSINESS QUESTION: Which areas have poor access to hospitals?
-- (healthcare_score in the bottom band, ranked by affected population)

SELECT
    grid_id, centroid_lat, centroid_lon,
    ROUND(population_estimate) AS population,
    healthcare_score, nearest_hospital_name, ROUND(nearest_hospital_distance_m) AS nearest_hospital_distance_m
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE healthcare_score < 20 AND population_estimate > 0
ORDER BY population_estimate DESC
LIMIT 20;
