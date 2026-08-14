-- BUSINESS QUESTION: Which areas have BOTH poor transit AND poor
-- healthcare access? (compounding-disadvantage zones — the highest-priority
-- intervention candidates, not just single-factor underserved)

SELECT
    grid_id, centroid_lat, centroid_lon,
    ROUND(population_estimate) AS population,
    transit_score, healthcare_score,
    nearest_stop_name, ROUND(nearest_stop_distance_m) AS nearest_stop_distance_m,
    nearest_hospital_name, ROUND(nearest_hospital_distance_m) AS nearest_hospital_distance_m
FROM URBAN_MOBILITY_DB.ANALYTICS.MART_MOBILITY_DASHBOARD
WHERE transit_score < 40 AND healthcare_score < 40 AND population_estimate > 0
ORDER BY population_estimate DESC
LIMIT 20;
