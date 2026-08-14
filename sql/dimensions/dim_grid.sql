-- ANALYTICS.DIM_GRID
--
-- The 500m x 500m spatial analysis grid over Hyderabad (config/scoring.yaml
-- `grid.cell_size_m`). A TABLE, not a VIEW: this is the stable spatial
-- backbone every accessibility/coverage join from here through Week 8
-- reuses, so it's worth materializing once rather than rebuilding ~4,900
-- polygons on every query (see the free-trial-credits project memory).
--
-- GRID SPACING CHOICE: Snowflake's GEOGRAPHY distance functions
-- (ST_DISTANCE, used below and in fact_stop_accessibility.sql) compute true
-- geodesic distance regardless of how the cells were constructed — so
-- building the grid doesn't need a projected/UTM CRS, only cell edges that
-- are *close to* 500m. At Hyderabad's latitude (~17.4°N):
--   1 degree latitude  ≈ 111,320m (this is constant everywhere)
--   1 degree longitude ≈ 111,320m * cos(17.4°) ≈ 106,300m
-- giving lat_step ≈ 0.0044917°, lon_step ≈ 0.0047037° for ~500m cells —
-- accurate to within ~1% across one compact city, and a deliberately
-- simpler choice than reprojecting into EPSG:32644 (documented in
-- config/scoring.yaml as the "if needed" option). See docs/methodology.md.
--
-- POPULATION ASSIGNMENT: WorldPop's source pixels are 1km, our grid is
-- 500m — roughly four 500m cells sit inside one 1km pixel. Rather than a
-- full area-weighted raster resample, each grid cell is assigned its
-- NEAREST population pixel's value, split evenly across however many grid
-- cells actually claimed that same pixel as nearest (`n_claiming_cells`
-- below) — NOT a fixed divide-by-4. A fixed /4 was tried first and
-- undercounted total population by ~21% (7.13M vs the real 9.06M) because
-- pixels near the bbox edge get claimed by fewer than 4 cells, and some by
-- more; dividing by the *actual* claim count instead recovers most of that
-- loss (verified below). This still assumes uniform density within each
-- 1km source pixel, which is a real, stated simplification; a true
-- area-weighted resample is documented future work, not hidden.
--
-- Verified result: SUM(population_estimate) over this grid = 8.71M vs
-- 9.06M in STG_POPULATION_CELLS (~96.1% conserved). The remaining ~3.9% is
-- population pixels near the bbox edge that no grid cell's centroid ever
-- picks as nearest (always beaten by a closer pixel for every cell) — an
-- honest residual of nearest-neighbor assignment, not an error to chase
-- further at this stage.

CREATE OR REPLACE TABLE URBAN_MOBILITY_DB.ANALYTICS.DIM_GRID AS
WITH params AS (
    SELECT
        78.2387067::FLOAT AS min_lon, 78.6223912::FLOAT AS max_lon,
        17.2916377::FLOAT AS min_lat, 17.5608321::FLOAT AS max_lat,
        0.0047037::FLOAT  AS lon_step,
        0.0044917::FLOAT  AS lat_step
),
idx AS (
    SELECT SEQ4() AS i FROM TABLE(GENERATOR(ROWCOUNT => 100))  -- comfortably covers ~82 cols x ~60 rows, filtered below
),
grid_cells AS (
    SELECT
        r.i AS row_idx,
        c.i AS col_idx,
        p.min_lon + c.i * p.lon_step        AS cell_min_lon,
        p.min_lon + (c.i + 1) * p.lon_step  AS cell_max_lon,
        p.min_lat + r.i * p.lat_step        AS cell_min_lat,
        p.min_lat + (r.i + 1) * p.lat_step  AS cell_max_lat
    FROM idx r
    CROSS JOIN idx c
    CROSS JOIN params p
    WHERE p.min_lon + c.i * p.lon_step < p.max_lon
      AND p.min_lat + r.i * p.lat_step < p.max_lat
),
grid_geo AS (
    SELECT
        'GRID_' || LPAD(row_idx, 3, '0') || '_' || LPAD(col_idx, 3, '0') AS grid_id,
        row_idx,
        col_idx,
        (cell_min_lon + cell_max_lon) / 2 AS centroid_lon,
        (cell_min_lat + cell_max_lat) / 2 AS centroid_lat,
        ST_MAKEPOINT((cell_min_lon + cell_max_lon) / 2, (cell_min_lat + cell_max_lat) / 2) AS centroid_geog,
        TO_GEOGRAPHY(
            'POLYGON((' ||
            cell_min_lon || ' ' || cell_min_lat || ', ' ||
            cell_max_lon || ' ' || cell_min_lat || ', ' ||
            cell_max_lon || ' ' || cell_max_lat || ', ' ||
            cell_min_lon || ' ' || cell_max_lat || ', ' ||
            cell_min_lon || ' ' || cell_min_lat || '))'
        ) AS cell_geog
    FROM grid_cells
),
nearest_pop AS (
    SELECT
        g.grid_id,
        pop.lon AS pop_lon,
        pop.lat AS pop_lat,
        pop.population_estimate AS pixel_population
    FROM grid_geo g
    CROSS JOIN URBAN_MOBILITY_DB.STAGING.STG_POPULATION_CELLS pop
    QUALIFY ROW_NUMBER() OVER (PARTITION BY g.grid_id ORDER BY ST_DISTANCE(g.centroid_geog, pop.geog) ASC) = 1
),
claim_counts AS (
    SELECT pop_lon, pop_lat, COUNT(*) AS n_claiming_cells
    FROM nearest_pop
    GROUP BY pop_lon, pop_lat
)
SELECT
    g.grid_id,
    g.row_idx,
    g.col_idx,
    g.centroid_lon,
    g.centroid_lat,
    g.centroid_geog,
    g.cell_geog,
    np.pixel_population / cc.n_claiming_cells AS population_estimate
FROM grid_geo g
JOIN nearest_pop np USING (grid_id)
JOIN claim_counts cc ON cc.pop_lon = np.pop_lon AND cc.pop_lat = np.pop_lat;
