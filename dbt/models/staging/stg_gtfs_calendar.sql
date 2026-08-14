-- Ported from sql/staging/04_stg_gtfs_calendar.sql.

SELECT
    feed_source,
    service_id,
    monday, tuesday, wednesday, thursday, friday, saturday, sunday,
    (monday OR tuesday OR wednesday OR thursday OR friday) AS runs_weekday,
    (saturday OR sunday)                                   AS runs_weekend,
    TRY_TO_DATE(start_date, 'YYYYMMDD') AS start_date,
    TRY_TO_DATE(end_date, 'YYYYMMDD')   AS end_date
FROM {{ source('raw', 'gtfs_calendar') }}
WHERE service_id IS NOT NULL
