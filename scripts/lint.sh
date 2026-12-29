#!/bin/sh
# Python (ruff), dbt models and tests (sqlfluff, DuckDB), Snowflake scripts (sqlfluff, parse check).
set -e
ruff check .
ruff format --check .
mkdir -p data/warehouse
sqlfluff lint dbt/models dbt/tests
# Snowflake-only scripts cannot run locally: at least make sure they parse.
sqlfluff parse snowflake --ignore-local-config --dialect snowflake --templater raw > /dev/null
dbt parse --project-dir dbt --target snowflake --target-path /tmp/dbt-snowflake --log-path /tmp/dbt-logs
