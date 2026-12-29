"""Shared fixtures: a small simulated world pushed once through the whole platform."""

from __future__ import annotations

import json

import pytest

from nordet.config import BATCHES, Paths
from nordet.generator.landing import write_landing
from nordet.generator.world import build_world
from nordet.sources import boc


@pytest.fixture(scope="session")
def spark(tmp_path_factory):
    pytest.importorskip("delta")
    import os

    os.environ["PYSPARK_SUBMIT_ARGS"] = (
        f"--conf spark.sql.warehouse.dir={tmp_path_factory.mktemp('spark-warehouse').as_posix()} "
        "pyspark-shell"
    )
    from nordet.spark import get_spark

    session = get_spark("nordet-tests")
    yield session
    session.stop()


@pytest.fixture(scope="session")
def small_world():
    return build_world(seed=7, n_clients=160)


@pytest.fixture(scope="session")
def landing(small_world, tmp_path_factory):
    paths = Paths(tmp_path_factory.mktemp("data"))
    manifest = write_landing(small_world, paths.landing, seed=7)
    boc.write_landing(paths.landing, offline=True)
    return paths, manifest


@pytest.fixture(scope="session")
def pipeline(spark, landing):
    """Run every batch through bronze, silver and gold, then export."""
    from nordet.pipeline import bronze, gold, silver
    from nordet.storage import Lakehouse

    paths, manifest = landing
    lake = Lakehouse(spark, root=paths.lakehouse.as_posix())
    stats = {}
    for batch in BATCHES:
        bronze.ingest(lake, paths.landing.as_posix(), batch.batch_id)
        stats[batch.batch_id] = silver.transform(lake, batch)
        gold.build_gold(lake, batch, paths.landing.as_posix())
    gold.export_gold(lake, paths.export.as_posix())
    return {"paths": paths, "lake": lake, "manifest": manifest, "stats": stats}


@pytest.fixture(scope="session")
def platform(pipeline):
    """Warehouse, dbt models and tests, forecast, Power BI export and Excel report."""
    from nordet import analytics_run
    from nordet.pipeline import report

    paths = pipeline["paths"]
    for batch_id, stats in pipeline["stats"].items():
        report.write_run_report(paths.reports.as_posix(), batch_id, stats, {})
    analytics_run.run(paths)
    metrics = json.loads((paths.reports / "forecast_metrics.json").read_text("utf-8"))
    return {**pipeline, "forecast_metrics": metrics}
