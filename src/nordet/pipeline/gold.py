"""Gold: conformed, business-ready tables. Dimensional modelling happens later, in the warehouse."""

from __future__ import annotations

import json
from pathlib import Path

from pyspark.sql import functions as F

from nordet.config import HISTORY_END, HISTORY_START, Batch
from nordet.sources.boc import daily_series
from nordet.storage import Lakehouse

GOLD_TABLES = ("clients", "accounts", "loans", "loan_snapshots", "transactions", "daily_rates")


def build_daily_rates(lake: Lakehouse, landing: str) -> None:
    observations = json.loads(Path(f"{landing}/rates/rates.json").read_text("utf-8"))["observations"]
    rows = daily_series(observations, HISTORY_START, HISTORY_END)
    schema = "rate_date date, usd_cad double, eur_cad double, policy_rate double"
    lake.write(lake.spark.createDataFrame(rows, schema), "gold", "daily_rates")


def _convert_to_cad(lake: Lakehouse, batch: Batch) -> None:
    """Incremental: only the transactions this batch inserted or changed are recomputed."""
    rates = lake.read("gold", "daily_rates")
    changed = lake.read("silver", "transactions").where(F.col("_batch_id") == batch.batch_id)
    converted = (
        changed.withColumn("posted_date", F.to_date("posted_at"))
        .join(F.broadcast(rates), F.col("posted_date") == F.col("rate_date"), "left")
        .withColumn(
            "fx_rate",
            F.when(F.col("currency") == "USD", F.col("usd_cad"))
            .when(F.col("currency") == "EUR", F.col("eur_cad"))
            .otherwise(F.lit(1.0)),
        )
        .withColumn("amount_cad", (F.col("amount") * F.col("fx_rate")).cast("decimal(18,2)"))
        .drop("rate_date", "usd_cad", "eur_cad", "policy_rate")
    )
    lake.upsert(converted, "gold", "transactions", ["transaction_id"])


def build_gold(lake: Lakehouse, batch: Batch, landing: str) -> dict[str, int]:
    build_daily_rates(lake, landing)
    for source, target in (
        ("clients_history", "clients"),
        ("accounts", "accounts"),
        ("loans", "loans"),
        ("loan_snapshots", "loan_snapshots"),
    ):
        frame = lake.read("silver", source)
        lake.write(frame.drop("_row_hash", "_batch_id"), "gold", target)
    _convert_to_cad(lake, batch)
    return {table: lake.read("gold", table).count() for table in GOLD_TABLES}


def export_gold(lake: Lakehouse, export_root: str) -> None:
    """Write each gold table as Parquet: the files the warehouse loads (Snowflake stage or DuckDB)."""
    for table in GOLD_TABLES:
        frame = lake.read("gold", table)
        hidden = [c for c in frame.columns if c.startswith("_")]
        frame.drop(*hidden).coalesce(1).write.mode("overwrite").parquet(f"{export_root}/{table}")
