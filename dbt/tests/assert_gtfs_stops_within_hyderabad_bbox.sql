-- Singular test: fails (returns rows) if any staged stop falls outside the
-- real Hyderabad bbox + pad. stg_gtfs_stops.sql already filters on this
-- WHERE clause, so this test is really guarding against someone loosening
-- that filter later without noticing — a regression test, not a new check.

SELECT *
FROM {{ ref('stg_gtfs_stops') }}
WHERE stop_lat NOT BETWEEN 17.2916377 - 0.02 AND 17.5608321 + 0.02
   OR stop_lon NOT BETWEEN 78.2387067 - 0.02 AND 78.6223912 + 0.02
