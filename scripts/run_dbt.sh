#!/usr/bin/env bash
# Convenience wrapper: loads .env into the environment (dbt's profiles.yml
# reads OS env vars via env_var(), not .env files directly) and runs dbt
# with this project's dirs. Any dbt subcommand/flags pass through.
#
#   scripts/run_dbt.sh build
#   scripts/run_dbt.sh run --select stg_gtfs_stops+
#   scripts/run_dbt.sh test
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

exec dbt "$@" --project-dir dbt --profiles-dir dbt
