-- Ported from sql/dimensions/dim_grid.sql (Week 4) — same logic, same
-- verified population-conservation fix (see that file's full header for
-- the grid-spacing and population-assignment reasoning, including the real
-- bug caught and fixed: a fixed /4 population split undercounted total
-- population by 21%; dividing by the actual per-pixel claim count instead
-- recovers to ~96.1% conservation).

WITH params AS (
    SELECT
        78.2387067::FLOAT AS min_lon, 78.6223912::FLOAT AS max_lon,
        17.2916377::FLOAT AS min_lat, 17.5608321::FLOAT AS max_lat,
        0.0047037::FLOAT  AS lon_step,
        0.0044917::FLOAT  AS lat_step
),
idx AS (
    SELECT SEQ4() AS i FROM TABLE(GENERATOR(ROWCOUNT => 100))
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
    CROSS JOIN {{ ref('stg_population_cells') }} pop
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
JOIN claim_counts cc ON cc.pop_lon = np.pop_lon AND cc.pop_lat = np.pop_lat
