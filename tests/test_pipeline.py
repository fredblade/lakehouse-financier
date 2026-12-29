"""The quality rules, checked against the problems the generator says it injected."""

from pyspark.sql import functions as F

from nordet.config import BATCHES
from nordet.pipeline import bronze, gold, silver
from nordet.pipeline.report import reconciles


def test_quarantine_matches_the_injected_problems(pipeline):
    for expected in pipeline["manifest"]:
        stats = pipeline["stats"][expected["batch_id"]]
        for entity, rejections in expected["expected_rejections"].items():
            rules = {code: count for code, count in rejections.items() if code != "duplicate"}
            assert stats[entity]["rejected_by_reason"] == rules, (expected["batch_id"], entity)
            assert stats[entity]["duplicates"] == rejections.get("duplicate", 0)


def test_late_transactions_are_accepted_and_counted(pipeline):
    for expected in pipeline["manifest"]:
        stats = pipeline["stats"][expected["batch_id"]]["transactions"]
        assert stats["late"] == expected["late_accepted"]


def test_every_row_read_is_accounted_for(pipeline):
    for stats in pipeline["stats"].values():
        assert all(reconciles(entity) for entity in stats.values())


def _snapshot(lake):
    """Row count and content fingerprint of every table that must not change on a replay."""
    tables = [("silver", "transactions"), ("silver", "clients_history"), ("silver", "quarantine")]
    tables += [("gold", "transactions"), ("bronze", "transactions")]
    result = {}
    for layer, table in tables:
        frame = lake.read(layer, table)
        stable = [c for c in frame.columns if c not in ("quarantined_at", "_ingested_at")]
        totals = frame.agg(F.count("*"), F.sum(F.xxhash64(*stable).cast("decimal(38,0)"))).first()
        result[f"{layer}.{table}"] = (totals[0], totals[1])
    return result


def test_replaying_a_batch_changes_nothing(pipeline):
    lake, paths = pipeline["lake"], pipeline["paths"]
    before = _snapshot(lake)
    batch = BATCHES[2]
    bronze.ingest(lake, paths.landing.as_posix(), batch.batch_id)
    stats = silver.transform(lake, batch)
    gold.build_gold(lake, batch, paths.landing.as_posix())
    assert _snapshot(lake) == before
    assert all(entity["inserted"] == 0 and entity["updated"] == 0 for entity in stats.values())
    assert all(reconciles(entity) for entity in stats.values())


def test_gold_converts_foreign_currencies(pipeline):
    transactions = pipeline["lake"].read("gold", "transactions")
    assert transactions.count() == pipeline["lake"].read("silver", "transactions").count()
    assert transactions.where("amount_cad IS NULL OR fx_rate IS NULL").count() == 0
    assert transactions.where("currency = 'CAD' AND amount_cad <> amount").count() == 0
    foreign = transactions.where("currency <> 'CAD'")
    assert foreign.count() > 0
    assert foreign.where(F.abs(F.col("amount_cad") - F.col("amount") * F.col("fx_rate")) > 0.01).count() == 0


def test_quarantine_keeps_the_original_record(pipeline):
    bad = pipeline["lake"].read("silver", "quarantine").where("reason = 'malformed_record'").first()
    assert bad["raw"].startswith('{"transaction_id"')
