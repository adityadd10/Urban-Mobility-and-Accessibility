# Urban Mobility & Accessibility Intelligence Platform

Cloud data warehouse and decision-support system for measuring urban mobility,
accessibility, and transport equity in Hyderabad, India.

**Status:** Phase 0 (repository scaffold) and Phase 1 (data source discovery) complete.
See [`docs/data_inventory.md`](docs/data_inventory.md) for verified data sources and
schemas. Implementation (ingestion → S3/local → Airflow → Snowflake → dbt → SQL →
Power BI) proceeds phase-by-phase from here; this file will be expanded into the
full project README as each phase lands.

Repository structure, source registry (`config/sources.yaml`), and scoring
configuration (`config/scoring.yaml`) are in place. No ingestion code has been
written yet — see the plan shared with the project owner for phase sequencing.
