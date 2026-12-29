"""Bank of Canada exchange rates and policy rate, from the public Valet API.

Documentation: https://www.bankofcanada.ca/valet/docs
A committed copy of the same data is used when the API cannot be reached.
"""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import date, timedelta
from importlib import resources
from pathlib import Path

from nordet.config import HISTORY_END, HISTORY_START

VALET_URL = "https://www.bankofcanada.ca/valet/observations/{series}/json?start_date={start}&end_date={end}"
SERIES = {"FXUSDCAD": "usd_cad", "FXEURCAD": "eur_cad", "V39079": "policy_rate"}
# Start a bit earlier so the first days of the period have a previous business day to carry forward.
LOOKBACK = timedelta(days=15)


def parse_valet(payload: dict) -> list[dict]:
    """Flatten a Valet observations payload into one dict per business day."""
    rows = []
    for observation in payload["observations"]:
        row = {"date": observation["d"]}
        for series, column in SERIES.items():
            value = observation.get(series, {}).get("v")
            if value not in (None, ""):
                row[column] = float(value)
        rows.append(row)
    return sorted(rows, key=lambda r: r["date"])


def fetch(start: date = HISTORY_START, end: date = HISTORY_END, timeout: float = 20.0) -> list[dict]:
    url = VALET_URL.format(series=",".join(SERIES), start=start - LOOKBACK, end=end)
    request = urllib.request.Request(url, headers={"User-Agent": "nordet-lakehouse/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_valet(json.load(response))


def fallback() -> dict:
    return json.loads(resources.files("nordet").joinpath("data/boc_fallback.json").read_text("utf-8"))


def load_rates(offline: bool | None = None) -> dict:
    """Return ``{"source": "valet" | "cache", "observations": [...]}``."""
    if offline is None:
        offline = os.environ.get("NORDET_OFFLINE") == "1"
    if not offline:
        try:
            observations = fetch()
            if observations:
                return {"source": "valet", "observations": observations}
        except (OSError, ValueError, KeyError) as error:
            print(f"API Valet inaccessible ({error}); utilisation de la copie locale.")
    return {"source": "cache", "observations": fallback()["observations"]}


def daily_series(observations: list[dict], start: date, end: date) -> list[dict]:
    """One row per calendar day; weekends and holidays carry the last published value."""
    by_date = {row["date"]: row for row in observations}
    last: dict[str, float] = {}
    day = start - LOOKBACK
    result = []
    while day <= end:
        published = by_date.get(day.isoformat(), {})
        last.update({column: published[column] for column in SERIES.values() if column in published})
        if day >= start:
            missing = [column for column in SERIES.values() if column not in last]
            if missing:
                raise ValueError(f"No value yet for {missing} on {day}")
            result.append({"rate_date": day, **last})
        day += timedelta(days=1)
    return result


def write_landing(landing: Path, offline: bool | None = None) -> str:
    rates = load_rates(offline)
    target = landing / "rates"
    target.mkdir(parents=True, exist_ok=True)
    (target / "rates.json").write_text(json.dumps(rates), encoding="utf-8")
    return rates["source"]
