# Urban Mobility & Accessibility Intelligence Platform

Cloud data warehouse and decision-support system for measuring urban mobility,
accessibility, and transport equity in Hyderabad, India.

**Status:** Phase 0 (repository scaffold), Phase 1 (data source discovery), and
Phase 2 (ingestion) complete. See [`docs/data_inventory.md`](docs/data_inventory.md)
for verified data sources/schemas and [`docs/phase2_ingestion_report.md`](docs/phase2_ingestion_report.md)
for what was built and the real results of running it. Implementation
(validation → Snowflake → Airflow → dbt → SQL → Power BI) proceeds phase-by-phase
from here; this file will be expanded into the full project README as each phase lands.

### Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m ingestion.run              # full ingestion run
python -m ingestion.run --check-sources
python -m ingestion.run --only boundaries gtfs_hmrl   # run specific steps
python -m pytest tests/ingestion -q  # 23 tests, no network required
```

Repository structure, source registry (`config/sources.yaml`), scoring
configuration (`config/scoring.yaml`), and the ingestion layer (`ingestion/`,
`src/utilities/`) are in place and have been run against real data sources —
nothing here is a placeholder. Validation, Snowflake/Airflow/dbt, spatial
analytics, and Power BI are not started yet.
