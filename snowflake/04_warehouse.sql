-- A single, small, auto-suspending warehouse. This is a portfolio project
-- run by one person interactively (plus a weekly Airflow job from Week 7) —
-- there is no query-concurrency or performance case for anything bigger than
-- X-Small, and AUTO_SUSPEND=60 means you are not paying for idle compute
-- between sessions.

CREATE WAREHOUSE IF NOT EXISTS URBAN_MOBILITY_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    COMMENT = 'Urban Mobility Intelligence Platform — single dev warehouse';
