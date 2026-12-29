"""The Databricks code path (managed tables addressed by name) run on the local catalog."""

from nordet.config import BATCHES
from nordet.pipeline import bronze, gold, silver
from nordet.storage import Lakehouse


def test_pipeline_runs_with_catalog_tables(spark, landing):
    paths, manifest = landing
    lake = Lakehouse(spark, catalog="spark_catalog", schema_prefix="catalog_test_")
    for batch in BATCHES[:2]:
        bronze.ingest(lake, paths.landing.as_posix(), batch.batch_id)
        stats = silver.transform(lake, batch)
        gold.build_gold(lake, batch, paths.landing.as_posix())
    expected = manifest[1]["expected_rejections"]["transactions"]
    assert stats["transactions"]["duplicates"] == expected["duplicate"]
    assert spark.catalog.tableExists("spark_catalog.catalog_test_gold.transactions")
    assert lake.read("gold", "transactions").count() == lake.read("silver", "transactions").count()
