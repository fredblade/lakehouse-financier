"""Local warehouse: load the gold export into DuckDB, then run dbt (the Snowflake models, locally)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import duckdb

from nordet.config import Paths
from nordet.pipeline.gold import GOLD_TABLES

DBT_DIR = Path(os.environ.get("NORDET_DBT_DIR", Path(__file__).resolve().parents[2] / "dbt"))


def load_export(paths: Paths) -> dict[str, int]:
    """DuckDB counterpart of snowflake/05_copy_into.sql: full reload of the RAW schema."""
    paths.warehouse.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with duckdb.connect(str(paths.warehouse)) as db:
        db.execute("SET TimeZone = 'UTC'")
        db.execute("CREATE SCHEMA IF NOT EXISTS raw")
        db.execute("BEGIN")
        for table in GOLD_TABLES:
            files = (paths.export / table / "*.parquet").as_posix()
            db.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT * FROM read_parquet('{files}')")
            counts[table] = db.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
        db.execute("COMMIT")
    return counts


def run_dbt(paths: Paths, command: str = "build") -> None:
    """dbt runs in its own process: its DuckDB connection is closed when it ends."""
    target = paths.root / "dbt_target"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "dbt.cli.main",
            command,
            "--project-dir",
            str(DBT_DIR),
            "--profiles-dir",
            str(DBT_DIR),
            "--target",
            "dev",
            "--target-path",
            str(target),
            "--log-path",
            str(target / "logs"),
        ],
        check=True,
        env={**os.environ, "NORDET_DUCKDB": paths.warehouse.as_posix()},
    )
