"""Bronze: keep every delivered record exactly as received, with its origin."""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from nordet.generator.landing import ENTITIES
from nordet.storage import Lakehouse


def read_delivery(lake: Lakehouse, landing: str, batch_id: str, entity: str) -> DataFrame:
    """One string column ``raw`` per record, whatever the source format."""
    spark = lake.spark
    if entity == "transactions":
        raw = spark.read.text(f"{landing}/{batch_id}/{entity}.jsonl").withColumnRenamed("value", "raw")
        file_name = f"{batch_id}/{entity}.jsonl"
    else:
        csv = spark.read.csv(f"{landing}/{batch_id}/{entity}.csv", header=True, inferSchema=False)
        raw = csv.select(F.to_json(F.struct(*csv.columns)).alias("raw"))
        file_name = f"{batch_id}/{entity}.csv"
    return raw.select(
        "raw",
        F.lit(batch_id).alias("_batch_id"),
        F.lit(file_name).alias("_source_file"),
        F.current_timestamp().alias("_ingested_at"),
        F.sha2("raw", 256).alias("_record_hash"),
    )


def ingest(lake: Lakehouse, landing: str, batch_id: str) -> dict[str, int]:
    """Load one batch. Replaying it replaces the same slice, so nothing is ever duplicated."""
    counts = {}
    for entity in ENTITIES:
        delivery = read_delivery(lake, landing, batch_id, entity)
        lake.write(
            delivery,
            "bronze",
            entity,
            replace_where=f"_batch_id = '{batch_id}'",
            partition_by="_batch_id",
        )
        counts[entity] = lake.read("bronze", entity).where(F.col("_batch_id") == batch_id).count()
    return counts
