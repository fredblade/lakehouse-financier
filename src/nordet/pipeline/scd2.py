"""Slowly changing dimension, type 2, for clients.

The history is always derived from the full list of change events of the affected clients. A late
or replayed event therefore gives the same result as if it had arrived in order.
"""

from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from nordet.storage import Lakehouse

ATTRIBUTES = (
    "first_name",
    "last_name",
    "email",
    "birth_date",
    "city",
    "region",
    "segment",
    "risk_rating",
    "client_since",
)


def build_history(events: DataFrame) -> DataFrame:
    """Turn change events into validity intervals ``[valid_from, valid_to)``."""
    by_client = Window.partitionBy("client_id").orderBy("updated_at")
    versions = (
        events.withColumn("_previous", F.lag("_row_hash").over(by_client))
        # A resend with identical attributes is not a new version.
        .where(F.col("_previous").isNull() | (F.col("_previous") != F.col("_row_hash")))
        .withColumnRenamed("updated_at", "valid_from")
    )
    ordered = Window.partitionBy("client_id").orderBy("valid_from")
    versions = versions.withColumn("valid_to", F.lead("valid_from").over(ordered))
    return versions.select(
        F.sha2(F.concat_ws("|", "client_id", F.col("valid_from").cast("string")), 256).alias("client_key"),
        "client_id",
        *ATTRIBUTES,
        "valid_from",
        "valid_to",
        F.col("valid_to").isNull().alias("is_current"),
        "_row_hash",
    )


def refresh_client_history(lake: Lakehouse, batch_id: str) -> None:
    events = lake.read("silver", "client_events")
    if not lake.exists("silver", "clients_history"):
        lake.write(build_history(events), "silver", "clients_history")
        return

    affected = events.where(F.col("_batch_id") == batch_id).select("client_id").distinct()
    rebuilt = build_history(events.join(affected, "client_id", "left_semi"))
    current = lake.read("silver", "clients_history").join(affected, "client_id", "left_semi")
    # Versions that the rebuilt history no longer contains must be removed.
    obsolete = current.join(rebuilt, ["client_id", "valid_from"], "left_anti")
    source = rebuilt.withColumn("_delete", F.lit(False)).unionByName(
        obsolete.withColumn("_delete", F.lit(True))
    )
    columns = {name: f"s.{name}" for name in rebuilt.columns}
    (
        lake.delta_table("silver", "clients_history")
        .alias("t")
        .merge(source.alias("s"), "t.client_id = s.client_id AND t.valid_from = s.valid_from")
        .whenMatchedDelete(condition="s._delete")
        .whenMatchedUpdate(
            condition="t._row_hash <> s._row_hash OR NOT (t.valid_to <=> s.valid_to)", set=columns
        )
        .whenNotMatchedInsert(condition="NOT s._delete", values=columns)
        .execute()
    )
