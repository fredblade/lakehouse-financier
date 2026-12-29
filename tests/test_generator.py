import csv
import itertools
import json

from nordet.config import BATCHES
from nordet.generator.world import build_world


def test_same_seed_gives_same_world(small_world):
    again = build_world(seed=7, n_clients=160)
    assert again.transactions == small_world.transactions
    assert again.clients == small_world.clients


def test_batches_cover_the_period_without_gaps():
    for previous, current in itertools.pairwise(BATCHES):
        assert (current.start - previous.end).days == 1


def test_every_delivery_is_written_with_its_problems(landing):
    paths, manifest = landing
    for batch in manifest:
        folder = paths.landing / batch["batch_id"]
        lines = (folder / "transactions.jsonl").read_text("utf-8").splitlines()
        assert len(lines) == batch["rows"]["transactions"]
        with (folder / "clients.csv").open(encoding="utf-8") as handle:
            assert len(list(csv.DictReader(handle))) == batch["rows"]["clients"]
        assert batch["expected_rejections"]["transactions"]["malformed_record"] >= 3


def test_some_transactions_arrive_late(landing):
    _, manifest = landing
    assert manifest[0]["late_accepted"] == 0
    assert sum(batch["late_accepted"] for batch in manifest) > 0


def test_manifest_is_saved(landing):
    paths, manifest = landing
    assert json.loads((paths.landing / "manifest.json").read_text("utf-8")) == manifest
