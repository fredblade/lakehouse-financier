"""Silver: parse, validate, quarantine, deduplicate and merge."""

from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from nordet.config import Batch
from nordet.pipeline.entities import ENTITY_SPECS, Entity
from nordet.pipeline.scd2 import refresh_client_history
from nordet.spark import on_databricks
from nordet.storage import Lakehouse

CORRUPT = "_corrupt_record"


def _parse(bronze: DataFrame, entity: Entity) -> DataFrame:
    """Explode the raw JSON into string columns plus typed ``t_*`` columns (null when unparsable)."""
    schema = ", ".join(f"{name} STRING" for name in (*entity.fields, CORRUPT))
    parsed = bronze.withColumn(
        "r", F.from_json("raw", schema, {"columnNameOfCorruptRecord": CORRUPT, "mode": "PERMISSIVE"})
    ).select("raw", "_record_hash", "_batch_id", "r.*")
    for name, sql_type in entity.typed.items():
        if sql_type == "timestamp":
            expression = F.try_to_timestamp(F.col(name))
        else:
            expression = F.col(name).try_cast(sql_type)
        parsed = parsed.withColumn(f"t_{name}", expression)
    return parsed


def _validate(lake: Lakehouse, parsed: DataFrame, entity: Entity, batch: Batch) -> DataFrame:
    """Add ``reasons``: the codes of every rule the record breaks."""
    if entity.reference:
        table, column = entity.reference
        known = lake.read("silver", table).select(F.col(column).alias("ref_key")).distinct()
        parsed = parsed.join(
            F.broadcast(known.withColumn("ref_found", F.lit(True))),
            parsed[column] == F.col("ref_key"),
            "left",
        ).drop("ref_key")
    checks = F.array(*[F.when(condition, F.lit(code)) for code, condition in entity.rules(batch)])
    malformed = F.col(CORRUPT).isNotNull()
    reasons = F.when(malformed, F.array(F.lit("malformed_record"))).otherwise(F.array_compact(checks))
    return parsed.withColumn("reasons", reasons)


def _typed_rows(valid: DataFrame, entity: Entity, batch: Batch) -> DataFrame:
    columns = [
        F.col(f"t_{name}").alias(name) if name in entity.typed else F.col(name) for name in entity.fields
    ]
    rows = valid.select(*columns)
    content = [name for name in entity.fields if name != "updated_at"]
    rows = rows.withColumn("_row_hash", F.sha2(F.to_json(F.struct(*content)), 256))
    rows = rows.withColumn("_batch_id", F.lit(batch.batch_id))
    if entity.name == "transactions":
        rows = rows.withColumn("is_late", F.col("posted_at") < F.lit(batch.start).cast("timestamp"))
    return rows


def _target_table(entity: Entity) -> str:
    # Client records are change events; the dimension is derived from them (see scd2.py).
    return "client_events" if entity.name == "clients" else entity.name


def _existing_hashes(lake: Lakehouse, target: str, keys: list[str], rows: DataFrame) -> DataFrame:
    """Add ``_old_hash``: the content already stored under the same key (null for a new record)."""
    if not lake.exists("silver", target):
        return rows.withColumn("_old_hash", F.lit(None).cast("string"))
    existing = lake.read("silver", target).select(*keys, F.col("_row_hash").alias("_old_hash"))
    return rows.join(existing, keys, "left")


def load_entity(lake: Lakehouse, batch: Batch, entity: Entity) -> dict:
    bronze = lake.read("bronze", entity.name).where(F.col("_batch_id") == batch.batch_id)
    checked = _validate(lake, _parse(bronze, entity), entity, batch)
    # The checked rows feed several actions. Caching is not supported on Databricks serverless
    # compute, so it is only used locally.
    cache = not on_databricks()
    if cache:
        checked = checked.persist()

    reason = F.get(F.col("reasons"), 0)
    outcomes = {row["reason"]: row["rows"] for row in _count_by(checked, reason)}
    by_reason = {code: rows for code, rows in outcomes.items() if code is not None}
    rejected = checked.where(F.size("reasons") > 0).select(
        F.lit(entity.name).alias("entity"),
        "_batch_id",
        reason.alias("reason"),
        "reasons",
        "raw",
        "_record_hash",
        F.current_timestamp().alias("quarantined_at"),
    )
    lake.write(
        rejected,
        "silver",
        "quarantine",
        replace_where=f"entity = '{entity.name}' AND _batch_id = '{batch.batch_id}'",
    )

    valid = _typed_rows(checked.where(F.size("reasons") == 0), entity, batch)
    newest = Window.partitionBy(*entity.key).orderBy(F.col("_row_hash"))
    unique = valid.withColumn("_rank", F.row_number().over(newest)).where("_rank = 1").drop("_rank")

    # Compare with what is stored *before* merging, in a single pass.
    target = _target_table(entity)
    keys = list(entity.key)
    compared = _existing_hashes(lake, target, keys, unique)
    is_new = F.col("_old_hash").isNull()
    late = F.col("is_late") if entity.name == "transactions" else F.lit(False)
    totals = compared.agg(
        F.count(F.lit(1)),
        F.count_if(~is_new & (F.col("_old_hash") == F.col("_row_hash"))),
        F.count_if(~is_new & (F.col("_old_hash") != F.col("_row_hash"))),
        F.count_if(is_new & late),
    ).first()
    unique_count, unchanged, updated, late_count = totals[0], totals[1], totals[2], totals[3]

    lake.upsert(unique, "silver", target, keys)
    if entity.name == "clients":
        refresh_client_history(lake, batch.batch_id)

    valid_count = outcomes.get(None, 0)
    stats = {
        "read": sum(outcomes.values()),
        "rejected": sum(by_reason.values()),
        "rejected_by_reason": dict(sorted(by_reason.items())),
        "duplicates": (valid_count - unique_count) + unchanged,
        "inserted": unique_count - unchanged - updated,
        "updated": updated,
    }
    if entity.name == "transactions":
        stats["late"] = late_count
    if cache:
        checked.unpersist()
    return stats


def _count_by(frame: DataFrame, column) -> list:
    return frame.groupBy(column.alias("reason")).agg(F.count(F.lit(1)).alias("rows")).collect()


def transform(lake: Lakehouse, batch: Batch) -> dict[str, dict]:
    return {entity.name: load_entity(lake, batch, entity) for entity in ENTITY_SPECS}
