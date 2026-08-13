-- Urban Mobility & Accessibility Intelligence Platform
-- Run these 01-05 scripts once, in order, against your Snowflake account
-- (Snowsight worksheet, or `snowsql -f snowflake/01_database.sql`).
--
-- Nothing here needs AWS/S3 — Snowflake is the only cloud service this
-- project touches. Raw files stay on your local filesystem
-- (data/raw/, see src/warehouse/load_raw.py) and are loaded up via the
-- Python connector, not an external stage.

CREATE DATABASE IF NOT EXISTS URBAN_MOBILITY_DB
    COMMENT = 'Urban Mobility & Accessibility Intelligence Platform — Hyderabad';
