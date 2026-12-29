"""Read the daily volume from the warehouse, forecast it and save the results."""

from __future__ import annotations

import json

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from nordet.analytics.forecast import FOLDS, HORIZON, forecast
from nordet.config import Paths


def load_series(db: duckdb.DuckDBPyConnection) -> tuple[pd.Series, set]:
    frame = db.execute(
        "select date_day, transaction_count from analytics.mart_daily_volume order by date_day"
    ).df()
    series = frame.set_index(pd.DatetimeIndex(frame["date_day"]))["transaction_count"].asfreq(
        "D", fill_value=0
    )
    holidays = {
        row[0] for row in db.execute("select date_day from core.dim_date where is_holiday").fetchall()
    }
    return series, holidays


def plot(series: pd.Series, table: pd.DataFrame, target) -> None:
    recent = series.iloc[-120:]
    figure, axis = plt.subplots(figsize=(11, 4.5))
    axis.plot(recent.index, recent, color="#1f4e79", linewidth=1.2, label="Observé")
    axis.plot(table["date"], table["forecast"], color="#c55a11", linewidth=1.6, label="Prévision")
    axis.fill_between(
        table["date"], table["low_80"], table["high_80"], color="#c55a11", alpha=0.2, label="Intervalle 80 %"
    )
    axis.set_title("Volume quotidien de transactions : 120 derniers jours et 28 prochains")
    axis.set_ylabel("Transactions par jour")
    axis.grid(alpha=0.25)
    axis.legend(frameon=False)
    figure.autofmt_xdate()
    figure.tight_layout()
    figure.savefig(target, dpi=120)
    plt.close(figure)


def run(paths: Paths) -> dict:
    paths.reports.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(paths.warehouse)) as db:
        series, holidays = load_series(db)
        table, summary, best = forecast(series, holidays)
        db.register("forecast_frame", table)
        db.execute(
            "create or replace table analytics.forecast_daily_volume as "
            "select cast(date as date) as date_day, forecast, low_80, high_80 from forecast_frame"
        )
    result = {"horizon_days": HORIZON, "folds": FOLDS, "best_model": best, "models": summary}
    (paths.reports / "forecast_metrics.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    table.to_csv(paths.reports / "forecast.csv", index=False)
    plot(series, table, paths.reports / "forecast.png")
    print(f"Meilleur modèle : {best} {summary[best]}")
    return result
