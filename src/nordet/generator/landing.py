"""Split the simulated world into batches and inject known data quality problems.

Every injected problem is counted in ``manifest.json``. The tests compare those counts with what the
pipeline quarantines, so "the quality rules work" is a checked statement rather than a claim.
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from nordet.config import BATCHES, Batch
from nordet.generator.world import World

ENTITIES = ("clients", "accounts", "loans", "transactions", "loan_snapshots")
CSV_FIELDS = {
    "clients": (
        "client_id",
        "first_name",
        "last_name",
        "email",
        "birth_date",
        "city",
        "region",
        "segment",
        "risk_rating",
        "client_since",
        "updated_at",
    ),
    "accounts": ("account_id", "client_id", "account_type", "currency", "opened_date"),
    "loans": (
        "loan_id",
        "client_id",
        "product",
        "principal",
        "annual_rate",
        "term_months",
        "origination_date",
    ),
    "loan_snapshots": ("loan_id", "snapshot_month", "balance", "days_past_due"),
}


def _batch_of(day_iso: str) -> int:
    day = date.fromisoformat(day_iso[:10])
    for index, batch in enumerate(BATCHES):
        if day <= batch.end:
            return index
    return len(BATCHES) - 1


def _split(world: World, rng: random.Random) -> tuple[list[dict], list[Counter]]:
    batches: list[dict] = [{entity: [] for entity in ENTITIES} for _ in BATCHES]
    late: list[Counter] = [Counter() for _ in BATCHES]
    for row in world.clients:
        batches[_batch_of(row["updated_at"])]["clients"].append(row)
    for row in world.accounts:
        batches[_batch_of(row["opened_date"])]["accounts"].append(row)
    for row in world.loans:
        batches[_batch_of(row["origination_date"])]["loans"].append(row)
    for row in world.loan_snapshots:
        batches[_batch_of(row["snapshot_month"])]["loan_snapshots"].append(row)
    for row in world.transactions:
        index = _batch_of(row["posted_at"])
        # Late arrivals: end-of-period transactions that only show up in the following delivery.
        if index + 1 < len(BATCHES):
            posted = date.fromisoformat(row["posted_at"][:10])
            if (BATCHES[index].end - posted).days < 10 and rng.random() < 0.03:
                index += 1
                late[index]["late_accepted"] += 1
        batches[index]["transactions"].append(row)
    return batches, late


def _transaction_problems(rng: random.Random, batch: Batch, good: list[dict], number: int):
    """Yield (rule_code, raw_line) pairs: broken copies of real transactions under new ids."""

    def broken(**changes) -> str:
        row = dict(sample, transaction_id=f"TX-BAD-{batch.batch_id}-{next(number):06d}")
        row.update(changes)
        return json.dumps(row, ensure_ascii=False)

    per_rule = max(3, len(good) // 2000)
    in_batch = (batch.end - timedelta(days=rng.randint(0, 20))).isoformat() + "T10:00:00"
    for _ in range(per_rule):
        sample = rng.choice(good)
        yield "account_id_missing", broken(account_id=None, posted_at=in_batch)
        yield "amount_missing", broken(amount=None, posted_at=in_batch)
        yield "amount_invalid", broken(amount=rng.choice(("12,50 $", "N/A", "--")), posted_at=in_batch)
        yield "posted_at_invalid", broken(posted_at=rng.choice(("2026-13-45T99:00:00", "hier", "31/02/2026")))
        yield "account_unknown", broken(account_id=f"AC-9{rng.randint(0, 99999):05d}", posted_at=in_batch)
        yield "currency_unsupported", broken(currency="XXX", posted_at=in_batch)
        yield (
            "posted_at_future",
            broken(posted_at=(batch.end + timedelta(days=rng.randint(5, 400))).isoformat() + "T12:00:00"),
        )
        yield "malformed_record", broken(posted_at=in_batch)[: rng.randint(15, 40)]
        if batch.batch_id != BATCHES[0].batch_id:
            too_late = (batch.start - timedelta(days=rng.randint(100, 200))).isoformat() + "T12:00:00"
            yield "too_late", broken(posted_at=too_late)


def _counter():
    value = 0
    while True:
        value += 1
        yield value


def inject_problems(batches: list[dict], late: list[Counter], seed: int) -> list[dict]:
    """Mutate the batches in place and return the manifest of what was injected."""
    rng = random.Random(seed + 1)
    number = _counter()
    manifest = []
    previous_transactions: list[dict] = []
    for index, (batch, content) in enumerate(zip(BATCHES, batches, strict=True)):
        expected: dict[str, Counter] = {entity: Counter() for entity in ENTITIES}
        transactions = [json.dumps(row, ensure_ascii=False) for row in content["transactions"]]
        good = content["transactions"]
        if good:
            for rule, line in _transaction_problems(rng, batch, good, number):
                transactions.append(line)
                expected["transactions"][rule] += 1
            # Exact duplicates inside the delivery, and records re-sent from the previous one.
            for row in rng.sample(good, k=max(3, len(good) // 300)):
                transactions.append(json.dumps(row, ensure_ascii=False))
                expected["transactions"]["duplicate"] += 1
            for row in rng.sample(previous_transactions, k=min(25, len(previous_transactions))):
                transactions.append(json.dumps(row, ensure_ascii=False))
                expected["transactions"]["duplicate"] += 1
        # Only recent rows get re-sent: older ones would be rejected as too late instead.
        recent = (batch.end - timedelta(days=20)).isoformat()
        previous_transactions = [row for row in good if row["posted_at"][:10] >= recent]
        rng.shuffle(transactions)
        content["transactions"] = transactions

        originals = {entity: len(content[entity]) for entity in ENTITIES}
        for entity, rule, changes in (
            ("clients", "email_invalid", {"email": "pas-un-courriel"}),
            ("clients", "last_name_missing", {"last_name": ""}),
            ("accounts", "client_unknown", {"client_id": "CL-99999"}),
            ("accounts", "account_type_invalid", {"account_type": "inconnu"}),
            ("loan_snapshots", "balance_negative", {"balance": -150.0}),
            ("loan_snapshots", "loan_unknown", {"loan_id": "LN-99999"}),
            ("loans", "principal_invalid", {"principal": "beaucoup"}),
        ):
            rows = content[entity]
            if not rows:
                continue
            for sample in rng.sample(rows, k=min(2, len(rows))):
                bad = dict(sample, **changes)
                key = {"clients": "client_id", "accounts": "account_id", "loans": "loan_id"}.get(entity)
                if key:
                    bad[key] = f"{bad[key][:2]}-B{next(number):05d}"
                rows.append(bad)
                expected[entity][rule] += 1
        for entity in ("clients", "loan_snapshots"):
            rows = content[entity]
            if rows:
                duplicated = rng.choice(rows[: originals[entity]])
                rows.append(dict(duplicated))
                expected[entity]["duplicate"] += 1

        manifest.append(
            {
                "batch_id": batch.batch_id,
                "start": batch.start.isoformat(),
                "end": batch.end.isoformat(),
                "rows": {entity: len(content[entity]) for entity in ENTITIES},
                "expected_rejections": {
                    entity: dict(sorted(expected[entity].items())) for entity in ENTITIES
                },
                "late_accepted": late[index]["late_accepted"],
            }
        )
    return manifest


def _write_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        # The header is written even for an empty delivery, so readers always find the columns.
        writer = csv.DictWriter(handle, fieldnames=list(fields))
        writer.writeheader()
        writer.writerows(rows)


def write_landing(world: World, landing: Path, seed: int = 42) -> list[dict]:
    """Write one folder per batch (CSV for reference data, JSON lines for transactions)."""
    batches, late = _split(world, random.Random(seed))
    manifest = inject_problems(batches, late, seed)
    for batch, content in zip(BATCHES, batches, strict=True):
        folder = landing / batch.batch_id
        folder.mkdir(parents=True, exist_ok=True)
        for entity, fields in CSV_FIELDS.items():
            _write_csv(folder / f"{entity}.csv", fields, content[entity])
        (folder / "transactions.jsonl").write_text(
            "\n".join(content["transactions"]) + "\n", encoding="utf-8", newline="\n"
        )
    (landing / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
