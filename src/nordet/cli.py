"""Command line entry point, used locally, by the tests and by the Databricks job."""

from __future__ import annotations

import argparse
import shutil
import time
from collections.abc import Sequence

from nordet.config import BATCHES, Paths, batch_by_id, default_paths

LAKE_STEPS = ("bronze", "silver", "gold")


def _log(message: str, started: float) -> None:
    print(f"[{time.monotonic() - started:7.1f}s] {message}", flush=True)


def generate(paths: Paths, offline: bool) -> str:
    from nordet.generator.landing import write_landing
    from nordet.generator.world import build_world
    from nordet.sources import boc

    write_landing(build_world(), paths.landing)
    return boc.write_landing(paths.landing, offline=offline or None)


def lake_steps(
    paths: Paths,
    batch_ids: Sequence[str],
    steps: Sequence[str],
    catalog: str | None,
    schema_prefix: str = "",
) -> None:
    from nordet.pipeline import bronze, gold, report, silver
    from nordet.spark import get_spark
    from nordet.storage import Lakehouse

    spark = get_spark()
    if catalog:
        lake = Lakehouse(spark, catalog=catalog, schema_prefix=schema_prefix)
    else:
        lake = Lakehouse(spark, root=paths.lakehouse.as_posix())
    landing, started = paths.landing.as_posix(), time.monotonic()
    for batch_id in batch_ids:
        batch = batch_by_id(batch_id)
        silver_stats = None
        if "bronze" in steps:
            _log(f"{batch_id} bronze {bronze.ingest(lake, landing, batch_id)}", started)
        if "silver" in steps:
            silver_stats = silver.transform(lake, batch)
            _log(f"{batch_id} silver ok", started)
        if "gold" in steps:
            counts = gold.build_gold(lake, batch, landing)
            _log(f"{batch_id} gold {counts}", started)
        if silver_stats:
            counts = counts if "gold" in steps else {}
            report.write_run_report(paths.reports.as_posix(), batch_id, silver_stats, counts)
    if "export" in steps:
        gold.export_gold(lake, paths.export.as_posix())
        _log(f"export -> {paths.export}", started)


def run_all(paths: Paths, offline: bool) -> None:
    from nordet import analytics_run

    started = time.monotonic()
    # A full run starts from an empty lakehouse, so its reports describe first-time loads.
    # (Replaying batches on existing tables is what ``nordet lake`` does.)
    for layer in ("bronze", "silver", "gold"):
        shutil.rmtree(paths.lakehouse / layer, ignore_errors=True)
    source = generate(paths, offline)
    _log(f"landing zone generated (rates: {source})", started)
    lake_steps(paths, [b.batch_id for b in BATCHES], (*LAKE_STEPS, "export"), catalog=None)
    analytics_run.run(paths)
    _log("done", started)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nordet", description=__doc__)
    parser.add_argument(
        "command",
        choices=("all", "generate", "lake", *LAKE_STEPS, "export", "warehouse", "forecast", "report"),
    )
    parser.add_argument("--batch", default="all", help="batch id (B000..B005) or 'all'")
    parser.add_argument("--data-root", help="data folder; a Unity Catalog volume on Databricks")
    parser.add_argument("--catalog", help="write managed tables in this catalog instead of folders")
    parser.add_argument("--schema-prefix", default="", help="prefix for the bronze/silver/gold schemas")
    parser.add_argument("--offline", action="store_true", help="do not call the Bank of Canada API")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    # Returns nothing on purpose: Databricks treats any SystemExit from a wheel task as a failure.
    args = build_parser().parse_args(argv)
    paths = default_paths()
    if args.data_root:
        from pathlib import Path

        paths = Paths(Path(args.data_root))
    batch_ids = [b.batch_id for b in BATCHES] if args.batch == "all" else [args.batch]

    if args.command == "all":
        run_all(paths, args.offline)
    elif args.command == "generate":
        generate(paths, args.offline)
    elif args.command in (*LAKE_STEPS, "export", "lake"):
        steps = (*LAKE_STEPS, "export") if args.command == "lake" else (args.command,)
        lake_steps(paths, batch_ids, steps, args.catalog, args.schema_prefix)
    else:
        from nordet import analytics_run

        analytics_run.run(paths, only=args.command)


if __name__ == "__main__":
    main()
