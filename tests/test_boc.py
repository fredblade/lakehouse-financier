from datetime import date

import pytest

from nordet.config import HISTORY_END, HISTORY_START
from nordet.sources import boc

PAYLOAD = {
    "observations": [
        {"d": "2026-01-05", "FXUSDCAD": {"v": "1.38"}, "FXEURCAD": {"v": "1.61"}, "V39079": {"v": "2.25"}},
        {"d": "2026-01-02", "FXUSDCAD": {"v": "1.37"}, "FXEURCAD": {"v": "1.60"}, "V39079": {"v": "2.25"}},
    ]
}


def test_parse_valet_sorts_and_converts():
    rows = boc.parse_valet(PAYLOAD)
    assert rows[0] == {"date": "2026-01-02", "usd_cad": 1.37, "eur_cad": 1.60, "policy_rate": 2.25}


def test_weekends_carry_the_last_business_day():
    series = boc.daily_series(boc.parse_valet(PAYLOAD), date(2026, 1, 2), date(2026, 1, 5))
    assert [row["usd_cad"] for row in series] == [1.37, 1.37, 1.37, 1.38]


def test_missing_history_is_an_error():
    with pytest.raises(ValueError, match="No value yet"):
        boc.daily_series(boc.parse_valet(PAYLOAD), date(2025, 12, 1), date(2025, 12, 2))


def test_cached_copy_covers_the_whole_period():
    rates = boc.load_rates(offline=True)
    assert rates["source"] == "cache"
    series = boc.daily_series(rates["observations"], HISTORY_START, HISTORY_END)
    assert len(series) == (HISTORY_END - HISTORY_START).days + 1
    assert all(1.0 < row["usd_cad"] < 2.0 for row in series)


def test_unreachable_api_falls_back_to_the_cache(monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr(boc, "fetch", refuse)
    assert boc.load_rates(offline=False)["source"] == "cache"
