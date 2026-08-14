-- STAGING.STG_POPULATION_CELLS
--
-- RAW.POPULATION_GRID_CELLS is one row per WorldPop 1km raster pixel
-- (lon, lat = pixel center, population_estimate = modelled people in that
-- pixel — see docs/data_inventory.md for why 1km, not the originally
-- planned 100m). This view just adds a geography point and a sanity filter;
-- the real work (assigning this 1km population onto the 500m analysis grid)
-- is Week 4's spatial join, not here.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_POPULATION_CELLS AS
SELECT
    lon,
    lat,
    ST_MAKEPOINT(lon, lat)      AS geog,
    population_estimate
FROM URBAN_MOBILITY_DB.RAW.POPULATION_GRID_CELLS
WHERE population_estimate > 0;   -- WorldPop's nodata/zero cells already excluded at clip time; defensive re-check
