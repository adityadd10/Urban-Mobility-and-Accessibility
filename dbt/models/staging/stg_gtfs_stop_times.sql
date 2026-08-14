-- Ported from sql/staging/05_stg_gtfs_stop_times.sql — the biggest source
-- table (1.19M rows), kept as a VIEW on purpose (see dbt_project.yml).
--
-- Peak-hour boundaries now come from dbt vars (dbt_project.yml, mirroring
-- config/scoring.yaml's peak_hours block) instead of being hardcoded here —
-- this is the exact "becomes a real dbt var in Week 6" promised back in
-- Week 3.

{% set morning_start = var('morning_peak_start') %}
{% set morning_end   = var('morning_peak_end') %}
{% set evening_start = var('evening_peak_start') %}
{% set evening_end   = var('evening_peak_end') %}

SELECT
    feed_source,
    trip_id,
    stop_id,
    stop_sequence::INT                  AS stop_sequence,
    arrival_time,
    departure_time,
    TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT) AS raw_hour,
    MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) AS scheduled_hour,
    TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT) >= 24    AS is_next_day_service,
    CASE
        WHEN MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) BETWEEN {{ morning_start }} AND {{ morning_end }} THEN 'morning_peak'
        WHEN MOD(TRY_CAST(SPLIT_PART(departure_time, ':', 1) AS INT), 24) BETWEEN {{ evening_start }} AND {{ evening_end }} THEN 'evening_peak'
        ELSE 'off_peak'
    END                                  AS time_period
FROM {{ source('raw', 'gtfs_stop_times') }}
WHERE trip_id IS NOT NULL
  AND stop_id IS NOT NULL
  AND departure_time IS NOT NULL
