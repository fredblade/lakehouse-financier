import numpy as np
import pandas as pd

from nordet.analytics import forecast


def _series(days: int = 500) -> pd.Series:
    index = pd.date_range("2025-01-01", periods=days, freq="D")
    weekly = np.array([10, 11, 12, 13, 20, 18, 8])[index.dayofweek]
    return pd.Series(weekly * 10.0, index=index)


def test_seasonal_naive_repeats_the_last_week():
    series = _series(21)
    future = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=10, freq="D")
    predicted = forecast.seasonal_naive(series, future, set())
    assert list(predicted[:7]) == list(series.iloc[-7:])
    assert predicted[7] == predicted[0]


def test_backtest_never_shows_the_future_to_a_model(monkeypatch):
    seen = []

    def spy(train, future, holidays):
        seen.append((train.index.max(), future.min()))
        return np.zeros(len(future))

    monkeypatch.setattr(forecast, "MODELS", {"spy": spy})
    results = forecast.backtest(_series(), set(), horizon=14, folds=3)
    assert all(last_train < first_future for last_train, first_future in seen)
    assert len(results) == 3 * 14


def test_models_recover_a_pure_weekly_pattern():
    series = _series()
    summary = forecast.metrics(forecast.backtest(series, set(), folds=3), series, folds=3)
    assert all(model["mape_pct"] < 2 for model in summary.values())
    assert all(model["mase"] is None for model in summary.values())  # naive error is zero


def test_forecast_returns_an_interval_around_the_prediction():
    table, _, best = forecast.forecast(_series(), set())
    assert best in forecast.MODELS
    assert len(table) == forecast.HORIZON
    assert (table["low_80"] <= table["high_80"]).all()
