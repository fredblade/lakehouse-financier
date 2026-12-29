"""Paths and batch calendar shared by every step."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

HISTORY_START = date(2023, 12, 1)


@dataclass(frozen=True)
class Batch:
    """One delivery from the source systems, covering a period of activity."""

    batch_id: str
    start: date
    end: date


def _month_end(year: int, month: int) -> date:
    first_of_next = date(year + month // 12, month % 12 + 1, 1)
    return first_of_next - timedelta(days=1)


# One initial history load, then five monthly increments.
BATCHES: tuple[Batch, ...] = (
    Batch("B000", HISTORY_START, date(2026, 6, 30)),
    *(Batch(f"B{i:03d}", date(2026, 6 + i, 1), _month_end(2026, 6 + i)) for i in range(1, 6)),
)

HISTORY_END = BATCHES[-1].end


def batch_by_id(batch_id: str) -> Batch:
    for batch in BATCHES:
        if batch.batch_id == batch_id:
            return batch
    raise KeyError(f"Unknown batch: {batch_id}")


@dataclass(frozen=True)
class Paths:
    root: Path
    # Delta writes many small files, which is slow on a Windows bind mount: they can live elsewhere.
    lakehouse_dir: Path | None = None

    @property
    def landing(self) -> Path:
        return self.root / "landing"

    @property
    def lakehouse(self) -> Path:
        return self.lakehouse_dir or self.root / "lakehouse"

    @property
    def export(self) -> Path:
        """Gold tables as Parquet files: the hand-off between Databricks and the warehouse."""
        return self.root / "export"

    @property
    def warehouse(self) -> Path:
        return self.root / "warehouse" / "nordet.duckdb"

    @property
    def reports(self) -> Path:
        return self.root / "reports"

    @property
    def powerbi(self) -> Path:
        return self.root / "powerbi"


def default_paths() -> Paths:
    lakehouse = os.environ.get("NORDET_LAKEHOUSE_DIR")
    root = Path(os.environ.get("NORDET_DATA_DIR", "data")).resolve()
    return Paths(root, Path(lakehouse) if lakehouse else None)
