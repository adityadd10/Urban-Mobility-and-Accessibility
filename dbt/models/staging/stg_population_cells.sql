-- Ported from sql/staging/07_stg_population_grid.sql.

SELECT
    lon,
    lat,
    ST_MAKEPOINT(lon, lat) AS geog,
    population_estimate
FROM {{ source('raw', 'population_grid_cells') }}
WHERE population_estimate > 0
