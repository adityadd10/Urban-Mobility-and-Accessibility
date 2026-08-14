"""urban_mobility_pipeline — Week 7 of docs/roadmap.md.

Wraps the exact same commands already proven to work from the command line
(Weeks 2-6) into a scheduled, monitored DAG. This DAG does not contain any
new pipeline logic — every task just runs one of:

    python -m ingestion.run --only <step>
    python -m src.validation.run_all
    python -m src.warehouse.load_raw
    dbt build / dbt test

...inside this project's own Docker image (see the repo-root Dockerfile),
via DockerOperator — not the Airflow image itself, to avoid dependency
conflicts between Airflow's ecosystem and this project's (rasterio,
dbt-snowflake, snowflake-connector).

GTFS/UDISE/OSM/population are static-ish feeds (weekly-cadence at most) —
this is scheduled weekly, not claiming real-time data (see docs/data_inventory.md).
"""
from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.models.dag import DAG
from airflow.providers.docker.operators.docker import DockerOperator
from docker.types import Mount

IMAGE = "urban-mobility-pipeline:latest"
HOST_PROJECT_DIR = os.environ.get("HOST_PROJECT_DIR", "/opt/airflow/project_dir")
ENV_FILE_PATH = "/opt/airflow/project_dir/.env"  # read from inside the Airflow container (mounted read-only)


def _load_env_file(path: str) -> dict[str, str]:
    """Minimal .env parser — no python-dotenv dependency needed in the
    Airflow image itself, keeping that image's footprint stock."""
    env: dict[str, str] = {}
    if not os.path.exists(path):
        return env
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


ENV_VARS = _load_env_file(ENV_FILE_PATH)

DATA_MOUNT = Mount(source=f"{HOST_PROJECT_DIR}/data", target="/app/data", type="bind")

DEFAULT_ARGS = {
    "owner": "urban_mobility",
    "retries": 2,
    "retry_delay": timedelta(minutes=3),
}


def _docker_task(task_id: str, command: str) -> DockerOperator:
    return DockerOperator(
        task_id=task_id,
        image=IMAGE,
        command=command,
        environment=ENV_VARS,
        mounts=[DATA_MOUNT],
        mount_tmp_dir=False,
        auto_remove="success",
        docker_url="unix://var/run/docker.sock",
        network_mode="bridge",
    )


with DAG(
    dag_id="urban_mobility_pipeline",
    description="Ingest -> validate -> load Snowflake -> dbt build/test, weekly (matches GTFS's real update cadence, not real-time).",
    default_args=DEFAULT_ARGS,
    schedule="@weekly",
    start_date=pendulum.datetime(2026, 8, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    tags=["urban_mobility"],
) as dag:

    check_sources = _docker_task("check_sources", "python -m ingestion.run --check-sources")

    ingest_boundaries = _docker_task("ingest_boundaries", "python -m ingestion.run --only boundaries")
    ingest_gtfs_hmrl = _docker_task("ingest_gtfs_hmrl", "python -m ingestion.run --only gtfs_hmrl")
    ingest_gtfs_tgsrtc = _docker_task("ingest_gtfs_tgsrtc", "python -m ingestion.run --only gtfs_tgsrtc")
    ingest_udise = _docker_task("ingest_udise", "python -m ingestion.run --only udise")

    # OSM + population both need the real Hyderabad bbox that ingest_boundaries derives.
    ingest_osm = _docker_task("ingest_osm", "python -m ingestion.run --only osm")
    ingest_population = _docker_task("ingest_population", "python -m ingestion.run --only population")

    validate_raw_data = _docker_task("validate_raw_data", "python -m src.validation.run_all")

    load_snowflake_raw = _docker_task("load_snowflake_raw", "python -m src.warehouse.load_raw")

    # Separate run/test tasks (rather than one `dbt build`, which interleaves
    # both) so Airflow shows model-build failures and test failures as
    # distinct, individually-retriable steps.
    run_dbt_build = _docker_task("run_dbt_build", "dbt run --project-dir dbt --profiles-dir dbt")
    run_dbt_test = _docker_task("run_dbt_test", "dbt test --project-dir dbt --profiles-dir dbt")

    generate_quality_report = _docker_task(
        "generate_quality_report",
        "python -c \"import json,glob,os; p=sorted(glob.glob('data/metadata/ingestion/run_summary_*.json'), key=os.path.getmtime)[-1]; print(open(p).read())\"",
    )

    check_sources >> ingest_boundaries
    check_sources >> ingest_gtfs_hmrl
    check_sources >> ingest_gtfs_tgsrtc
    check_sources >> ingest_udise

    ingest_boundaries >> ingest_osm
    ingest_boundaries >> ingest_population

    [ingest_gtfs_hmrl, ingest_gtfs_tgsrtc, ingest_udise, ingest_osm, ingest_population] >> validate_raw_data
    validate_raw_data >> load_snowflake_raw >> run_dbt_build >> run_dbt_test >> generate_quality_report
