"""SCD type 2 on hand-written events, including late and replayed ones."""

from datetime import datetime

from nordet.pipeline.scd2 import ATTRIBUTES, refresh_client_history
from nordet.storage import Lakehouse


def _event(updated_at: str, city: str, batch: str) -> dict:
    row = dict.fromkeys(ATTRIBUTES, "x")
    row.update(
        client_id="CL-1",
        city=city,
        updated_at=datetime.fromisoformat(updated_at),
        _row_hash=city,
        _batch_id=batch,
    )
    return row


def _apply(lake, *events):
    frame = lake.spark.createDataFrame([_event(*event) for event in events])
    lake.upsert(frame, "silver", "client_events", ["client_id", "updated_at"])
    refresh_client_history(lake, events[0][2])


def _history(lake):
    rows = lake.read("silver", "clients_history").orderBy("valid_from").collect()
    return [
        (r["city"], r["valid_from"].month, r["valid_to"] and r["valid_to"].month, r["is_current"])
        for r in rows
    ]


def test_a_change_closes_the_previous_version(spark, tmp_path):
    lake = Lakehouse(spark, root=tmp_path.as_posix())
    _apply(lake, ("2026-01-01", "Laval", "B000"))
    _apply(lake, ("2026-03-01", "Québec", "B001"))
    assert _history(lake) == [("Laval", 1, 3, False), ("Québec", 3, None, True)]


def test_identical_resend_does_not_create_a_version(spark, tmp_path):
    lake = Lakehouse(spark, root=tmp_path.as_posix())
    _apply(lake, ("2026-01-01", "Laval", "B000"))
    _apply(lake, ("2026-02-01", "Laval", "B001"))
    assert _history(lake) == [("Laval", 1, None, True)]


def test_late_event_is_inserted_in_its_place(spark, tmp_path):
    lake = Lakehouse(spark, root=tmp_path.as_posix())
    _apply(lake, ("2026-01-01", "Laval", "B000"))
    _apply(lake, ("2026-05-01", "Laval", "B001"))  # no change yet
    _apply(lake, ("2026-03-01", "Québec", "B002"))  # arrives last, happened in between
    assert _history(lake) == [
        ("Laval", 1, 3, False),
        ("Québec", 3, 5, False),
        ("Laval", 5, None, True),
    ]


def test_late_event_can_make_a_later_version_redundant(spark, tmp_path):
    lake = Lakehouse(spark, root=tmp_path.as_posix())
    _apply(lake, ("2026-01-01", "Laval", "B000"))
    _apply(lake, ("2026-05-01", "Québec", "B001"))
    _apply(lake, ("2026-03-01", "Québec", "B002"))
    assert _history(lake) == [("Laval", 1, 3, False), ("Québec", 3, None, True)]
