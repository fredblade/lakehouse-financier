"""Where the Delta tables live.

Two modes share the same pipeline code:

* path mode (local): tables are folders, ``<root>/<layer>/<table>``;
* catalog mode (Databricks): managed Unity Catalog tables, ``<catalog>.<layer>.<table>``.
"""

from __future__ import annotations

from dataclasses import dataclass

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession

LAYERS = ("bronze", "silver", "gold")


@dataclass
class Lakehouse:
    spark: SparkSession
    root: str | None = None
    catalog: str | None = None
    schema_prefix: str = ""

    def __post_init__(self) -> None:
        if (self.root is None) == (self.catalog is None):
            raise ValueError("Give either a root folder or a catalog, not both")
        if self.catalog:
            for layer in LAYERS:
                self.spark.sql(f"CREATE SCHEMA IF NOT EXISTS {self.catalog}.{self.schema_prefix}{layer}")

    def location(self, layer: str, table: str) -> str:
        if self.catalog:
            return f"{self.catalog}.{self.schema_prefix}{layer}.{table}"
        return f"{self.root}/{layer}/{table}"

    def exists(self, layer: str, table: str) -> bool:
        if self.catalog:
            return self.spark.catalog.tableExists(self.location(layer, table))
        return DeltaTable.isDeltaTable(self.spark, self.location(layer, table))

    def read(self, layer: str, table: str) -> DataFrame:
        if self.catalog:
            return self.spark.table(self.location(layer, table))
        return self.spark.read.format("delta").load(self.location(layer, table))

    def delta_table(self, layer: str, table: str) -> DeltaTable:
        if self.catalog:
            return DeltaTable.forName(self.spark, self.location(layer, table))
        return DeltaTable.forPath(self.spark, self.location(layer, table))

    def write(
        self,
        df: DataFrame,
        layer: str,
        table: str,
        replace_where: str | None = None,
        partition_by: str | None = None,
    ) -> None:
        """Overwrite the table, or only the slice matching ``replace_where`` (atomic in both cases)."""
        writer = df.write.format("delta").mode("overwrite")
        if replace_where and self.exists(layer, table):
            writer = writer.option("replaceWhere", replace_where)
        elif partition_by:
            writer = writer.partitionBy(partition_by)
        if self.catalog:
            writer.saveAsTable(self.location(layer, table))
        else:
            writer.save(self.location(layer, table))

    def upsert(self, df: DataFrame, layer: str, table: str, keys: list[str]) -> None:
        """Idempotent load: insert new keys, update rows whose content hash changed."""
        if not self.exists(layer, table):
            self.write(df, layer, table)
            return
        condition = " AND ".join(f"t.{key} = s.{key}" for key in keys)
        (
            self.delta_table(layer, table)
            .alias("t")
            .merge(df.alias("s"), condition)
            .whenMatchedUpdateAll(condition="t._row_hash <> s._row_hash")
            .whenNotMatchedInsertAll()
            .execute()
        )
