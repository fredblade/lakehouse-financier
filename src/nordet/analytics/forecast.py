"""Daily transaction volume forecast: one naive baseline against two models, with backtesting.

Why this series: it drives the capacity planning of card processing and customer service, and it
has weekly, yearly and calendar effects that a model should be able to capture.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON = 28
FOLDS = 12
NAIVE = "Naïf saisonnier (référence)"
HOLT_WINTERS = "Holt-Winters"
RIDGE = "Régression ridge (calendrier)"


def seasonal_naive(train: pd.Series, future: pd.DatetimeIndex, holidays: set) -> np.ndarray:
    """Repeat the last observed week."""
    last_week = train.iloc[-7:].to_numpy(dtype=float)
    return np.resize(last_week, len(future))


def holt_winters(train: pd.Series, future: pd.DatetimeIndex, holidays: set) -> np.ndarray:
    """Exponential smoothing with a damped trend and a weekly season, fitted on the last year."""
    recent = train.iloc[-365:].astype(float).asfreq("D")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fitted = ExponentialSmoothing(
            recent, trend="add", damped_trend=True, seasonal="add", seasonal_periods=7
        ).fit()
    return np.asarray(fitted.forecast(len(future)))


def calendar_features(index: pd.DatetimeIndex, origin: pd.Timestamp, holidays: set) -> pd.DataFrame:
    """Everything here is known in advance, so it can be used to forecast."""
    features = pd.DataFrame(index=index)
    features["trend"] = (index - origin).days / 365.25
    for weekday in range(7):
        features[f"weekday_{weekday}"] = (index.dayofweek == weekday).astype(float)
    angle = 2 * np.pi * index.dayofyear / 365.25
    for harmonic in (1, 2):
        features[f"sin_{harmonic}"] = np.sin(harmonic * angle)
        features[f"cos_{harmonic}"] = np.cos(harmonic * angle)
    features["payday"] = ((index.day == 15) | index.is_month_end).astype(float)
    features["holiday"] = [float(day.date() in holidays) for day in index]
    features["before_christmas"] = ((index.month == 12) & (index.day >= 10) & (index.day <= 23)).astype(float)
    return features


def ridge_calendar(train: pd.Series, future: pd.DatetimeIndex, holidays: set) -> np.ndarray:
    """Ridge regression on the log volume (effects are multiplicative)."""
    origin = train.index[0]
    model = RidgeCV(alphas=np.logspace(-3, 2, 20))
    model.fit(calendar_features(train.index, origin, holidays), np.log(train.clip(lower=1)))
    return np.exp(model.predict(calendar_features(future, origin, holidays)))


MODELS: dict[str, Callable] = {NAIVE: seasonal_naive, HOLT_WINTERS: holt_winters, RIDGE: ridge_calendar}


def backtest(series: pd.Series, holidays: set, horizon: int = HORIZON, folds: int = FOLDS) -> pd.DataFrame:
    """Rolling origin: each fold trains on the past only and predicts the next ``horizon`` days."""
    rows = []
    for fold in range(folds):
        cut = len(series) - (folds - fold) * horizon
        train, test = series.iloc[:cut], series.iloc[cut : cut + horizon]
        for name, model in MODELS.items():
            predicted = model(train, test.index, holidays)
            rows.append(
                pd.DataFrame(
                    {
                        "fold": fold + 1,
                        "model": name,
                        "date": test.index,
                        "actual": test.to_numpy(dtype=float),
                        "predicted": predicted,
                    }
                )
            )
    return pd.concat(rows, ignore_index=True)


def metrics(results: pd.DataFrame, series: pd.Series, horizon: int = HORIZON, folds: int = FOLDS) -> dict:
    """MAE, RMSE, MAPE, and MASE (error relative to the weekly naive error on the training data)."""
    scale = series.iloc[: len(series) - folds * horizon].diff(7).abs().mean()
    summary = {}
    for name, group in results.groupby("model", sort=False):
        error = group["actual"] - group["predicted"]
        mae = float(error.abs().mean())
        summary[name] = {
            "mae": round(mae, 2),
            "rmse": round(float(np.sqrt((error**2).mean())), 2),
            "mape_pct": round(float((error.abs() / group["actual"].clip(lower=1)).mean() * 100), 2),
            # Undefined when the history is perfectly periodic.
            "mase": round(mae / float(scale), 3) if scale > 0 else None,
        }
    return summary


def forecast(series: pd.Series, holidays: set, horizon: int = HORIZON) -> tuple[pd.DataFrame, dict, str]:
    """Pick the model with the lowest backtest MAE and forecast the next days with an 80 % interval."""
    results = backtest(series, holidays)
    summary = metrics(results, series)
    best = min(summary, key=lambda name: summary[name]["mae"])
    chosen = results[results["model"] == best]
    low, high = np.quantile(chosen["actual"] / chosen["predicted"], [0.10, 0.90])
    future = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    predicted = MODELS[best](series, future, holidays)
    table = pd.DataFrame(
        {"date": future, "forecast": predicted, "low_80": predicted * low, "high_80": predicted * high}
    )
    return table.round({"forecast": 1, "low_80": 1, "high_80": 1}), summary, best
