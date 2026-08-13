-- RAW table DDL.
--
-- GTFS tables are hand-defined here because the schema is fully known from
-- Phase 1/2 inspection (docs/data_inventory.md) and is stable across both
-- feeds (HMRL + TGSRTC) once unioned with a feed_source column.
--
-- OSM / UDISE / population / boundary tables are intentionally NOT defined
-- here. Their source schemas are heterogeneous (UDISE has 6 differently-
-- shaped CSVs; OSM tag sets vary by feature) or not fully known ahead of
-- time (2 of the 6 UDISE CSVs weren't schema-inspected during Phase 1).
-- Rather than guess and risk silently dropping columns, src/warehouse/load_raw.py
-- loads those with Snowflake's write_pandas(auto_create_table=True) —
-- schema-on-write from the actual DataFrame, which is a legitimate and common
-- pattern for a RAW layer whose whole job is "preserve source structure,"
-- not "know the schema in advance." Staging (Week 3-4 hand SQL, then dbt in
-- Week 6) is where the schema gets formalized deliberately.

USE DATABASE URBAN_MOBILITY_DB;
USE SCHEMA RAW;

CREATE OR REPLACE TABLE GTFS_AGENCY (
    feed_source        VARCHAR NOT NULL,   -- 'hmrl' | 'tgsrtc'
    agency_id          VARCHAR,
    agency_name        VARCHAR,
    agency_url         VARCHAR,
    agency_timezone    VARCHAR,
    agency_lang        VARCHAR,
    loaded_at          TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE GTFS_STOPS (
    feed_source        VARCHAR NOT NULL,
    stop_id            VARCHAR NOT NULL,
    stop_name          VARCHAR,
    stop_lat           FLOAT,
    stop_lon           FLOAT,
    zone_id            VARCHAR,
    location_type      VARCHAR,   -- HMRL only (0=stop/platform, 1=station); NULL for TGSRTC
    parent_station      VARCHAR,   -- HMRL only
    stop_desc          VARCHAR,   -- TGSRTC only
    loaded_at          TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE GTFS_ROUTES (
    feed_source         VARCHAR NOT NULL,
    route_id            VARCHAR NOT NULL,
    agency_id           VARCHAR,
    route_short_name    VARCHAR,
    route_long_name     VARCHAR,
    route_type          VARCHAR,
    route_color         VARCHAR,   -- HMRL only
    route_text_color    VARCHAR,   -- HMRL only
    loaded_at           TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE GTFS_TRIPS (
    feed_source        VARCHAR NOT NULL,
    route_id           VARCHAR NOT NULL,
    trip_id            VARCHAR NOT NULL,
    service_id         VARCHAR,
    direction_id       VARCHAR,
    trip_headsign      VARCHAR,   -- HMRL only
    trip_short_name    VARCHAR,   -- TGSRTC only
    shape_id           VARCHAR,   -- HMRL only
    loaded_at          TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE GTFS_STOP_TIMES (
    feed_source            VARCHAR NOT NULL,
    trip_id                VARCHAR NOT NULL,
    stop_sequence           NUMBER,
    stop_id                VARCHAR NOT NULL,
    arrival_time            VARCHAR,   -- GTFS times can exceed 24:00:00, kept as text
    departure_time          VARCHAR,
    timepoint               VARCHAR,
    loaded_at               TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE GTFS_CALENDAR (
    feed_source     VARCHAR NOT NULL,
    service_id      VARCHAR NOT NULL,
    monday          BOOLEAN,
    tuesday         BOOLEAN,
    wednesday       BOOLEAN,
    thursday        BOOLEAN,
    friday          BOOLEAN,
    saturday        BOOLEAN,
    sunday          BOOLEAN,
    start_date      VARCHAR,
    end_date        VARCHAR,
    loaded_at       TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- HMRL only — TGSRTC's GTFS has no shapes.txt (see docs/data_inventory.md).
CREATE OR REPLACE TABLE GTFS_SHAPES (
    feed_source             VARCHAR NOT NULL,
    shape_id                VARCHAR NOT NULL,
    shape_pt_lat             FLOAT,
    shape_pt_lon             FLOAT,
    shape_pt_sequence        NUMBER,
    loaded_at                TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);
