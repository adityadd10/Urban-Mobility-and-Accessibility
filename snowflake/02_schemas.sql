USE DATABASE URBAN_MOBILITY_DB;

-- RAW: source structure preserved as closely as practical — one table per
-- source file/category, loaded by src/warehouse/load_raw.py. Nothing is
-- transformed here.
CREATE SCHEMA IF NOT EXISTS RAW
    COMMENT = 'Untransformed data, as close to source structure as practical';

-- STAGING: cleaned/typed/deduplicated versions of RAW, one view or table per
-- staging model. Week 3 hand-written SQL lives here; Week 6 the same logic
-- moves into dbt/models/staging/.
CREATE SCHEMA IF NOT EXISTS STAGING
    COMMENT = 'Cleaned, typed, deduplicated data — one model per RAW source';

-- ANALYTICS: dimensional model (facts/dimensions) + marts that Power BI and
-- sql/business_questions/ read from.
CREATE SCHEMA IF NOT EXISTS ANALYTICS
    COMMENT = 'Dimensional model + marts — what Power BI and business-question SQL read';

-- MONITORING: pipeline run metadata (mirrors data/metadata/ingestion/ locally).
CREATE SCHEMA IF NOT EXISTS MONITORING
    COMMENT = 'Pipeline run history — answers "which data version produced this dashboard?"';
