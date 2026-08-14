# This project's own runtime image — what the pipeline code actually runs
# in, both locally (`docker build` + `docker run`) and from Airflow (each
# DAG task runs this image via DockerOperator, see
# airflow/dags/urban_mobility_pipeline.py). Deliberately NOT the same image
# as Airflow itself: keeping Airflow's own dependencies (a large, sometimes
# fussy ecosystem) separate from this project's (rasterio, dbt-snowflake,
# snowflake-connector) avoids a whole class of dependency-conflict problems
# that installing everything into one Airflow image tends to create.

FROM python:3.11-slim

WORKDIR /app

# rasterio ships manylinux wheels with GDAL bundled (verified locally — no
# system libgdal needed), but python:3.11-slim is missing libexpat, which
# GDAL's wheel links against at runtime (caught by actually running the
# built image, not assumed).
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# No ENTRYPOINT/CMD — every DAG task (airflow/dags/urban_mobility_pipeline.py)
# and every manual `docker run` passes its own full command, e.g.:
#   docker run --rm --env-file .env urban-mobility-pipeline python -m ingestion.run
#   docker run --rm --env-file .env urban-mobility-pipeline dbt build --project-dir dbt --profiles-dir dbt
