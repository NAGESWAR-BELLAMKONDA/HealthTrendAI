from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
import pandas as pd
from .ingestion import validate_monthly_observations
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import RandomForestRegressor
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .metrics import forecast_metrics

# Twenty-two consecutive months are the preliminary minimum for this small-data demo; 36 months are recommended for a more stable monthly comparison. The
# evaluation uses a chronological holdout; the longest uninterrupted segment
# is selected so missing months are never silently interpolated.
MIN_MONTHS_FOR_COMPARISON = 22
DEFAULT_FORECAST_HORIZON = 6


@dataclass
class ModelResult:
    model_name: str
    metrics: dict[str, float | None]
    predictions: list[dict[str, float | str]]


def make_lag_features(values: pd.Series, dates: pd.Series) -> pd.DataFrame:
    x = pd.DataFrame({"y": values.to_numpy()}, index=pd.to_datetime(dates))
    for lag in (1, 2, 3, 6, 12):
        x[f"lag_{lag}"] = x["y"].shift(lag)
    x["rolling_mean_3"] = x["y"].shift(1).rolling(3).mean()
    x["rolling_mean_6"] = x["y"].shift(1).rolling(6).mean()
    month = x.index.month
    x["month_sin"] = np.sin(2 * np.pi * month / 12)
    x["month_cos"] = np.cos(2 * np.pi * month / 12)
    return x.dropna()


def _one_step_ml(model, history: list[float], next_date: pd.Timestamp) -> float:
    h = pd.Series(history, dtype=float)
    features = {
        "lag_1": h.iloc[-1], "lag_2": h.iloc[-2], "lag_3": h.iloc[-3],
        "lag_6": h.iloc[-6], "lag_12": h.iloc[-12],
        "rolling_mean_3": h.iloc[-3:].mean(), "rolling_mean_6": h.iloc[-6:].mean(),
        "month_sin": math.sin(2 * math.pi * next_date.month / 12),
        "month_cos": math.cos(2 * math.pi * next_date.month / 12),
    }
    return max(0.0, float(model.predict(pd.DataFrame([features]))[0]))


def longest_contiguous_monthly_segment(
    frame: pd.DataFrame, date_col: str = "date", value_col: str = "cases"
) -> pd.DataFrame:
    """Return the longest exact month-to-month segment without fabricating gaps."""
    clean = validate_monthly_observations(frame, date_col, value_col)
    if clean.empty:
        return clean
    month_numbers = (pd.to_datetime(clean[date_col]).dt.year * 12 + pd.to_datetime(clean[date_col]).dt.month).to_numpy()
    breaks = np.where(np.diff(month_numbers) != 1)[0] + 1
    segments = np.split(clean, breaks)
    return max(segments, key=len).reset_index(drop=True)


def _validated_contiguous(frame: pd.DataFrame, date_col: str, value_col: str) -> pd.DataFrame:
    from .ingestion import validate_monthly_observations

    clean = validate_monthly_observations(frame, date_col, value_col)
    if clean.empty:
        raise ValueError("No valid monthly observations are available.")
    dates = pd.to_datetime(clean[date_col]).reset_index(drop=True)
    expected = pd.Series(pd.date_range(dates.iloc[0], dates.iloc[-1], freq="MS"))
    if len(expected) != len(clean) or not dates.equals(expected):
        raise ValueError("Monthly series has missing or irregular months; do not interpolate silently.")
    return clean.reset_index(drop=True)


def _ml_estimators():
    models = [
        ("Decision Tree", DecisionTreeRegressor(max_depth=5, min_samples_leaf=2, random_state=42)),
        ("Random Forest", RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=-1)),
    ]
    try:
        from xgboost import XGBRegressor
        models.append(("XGBoost", XGBRegressor(
            n_estimators=300, max_depth=3, learning_rate=0.03,
            subsample=0.9, colsample_bytree=0.9,
            objective="reg:squarederror", random_state=42, n_jobs=2,
        )))
    except ImportError:
        pass
    return models


def compare_six_models(
    frame: pd.DataFrame, date_col: str = "date", value_col: str = "cases"
) -> list[ModelResult]:
    """Compare ML and time-series models on the same chronological one-step holdout.

    At each test month, the preceding actual month is assumed to have become
    available. This is rolling one-step-ahead evaluation, not a fixed-origin
    six-month forecast. The same test dates are used for every eligible model.
    """
    frame = longest_contiguous_monthly_segment(frame, date_col, value_col)
    clean = _validated_contiguous(frame, date_col, value_col)
    if len(clean) < MIN_MONTHS_FOR_COMPARISON:
        raise ValueError(
            f"Need at least {MIN_MONTHS_FOR_COMPARISON} contiguous monthly observations "
            f"(five annual cycles); received {len(clean)}."
        )

    dates = pd.to_datetime(clean[date_col]).reset_index(drop=True)
    values = clean[value_col].astype(float).reset_index(drop=True)
    split = max(18, int(len(clean) * 0.75))
    if split >= len(clean) - 1:
        split = len(clean) - 1
    test_dates = dates.iloc[split:].reset_index(drop=True)
    actual = values.iloc[split:].tolist()
    train_values = values.iloc[:split].reset_index(drop=True)

    feature_frame = make_lag_features(values, dates)
    train_features = feature_frame[feature_frame.index < test_dates.iloc[0]]
    X_train = train_features.drop(columns="y")
    y_train = train_features["y"]
    if len(X_train) < 6:
        raise ValueError("Insufficient lag-feature training rows after the chronological split.")

    results: list[ModelResult] = []
    for name, model in _ml_estimators():
        model.fit(X_train, y_train)
        history = train_values.tolist()
        predictions = []
        for idx in range(split, len(clean)):
            predictions.append(_one_step_ml(model, history, pd.Timestamp(dates.iloc[idx])))
            history.append(float(values.iloc[idx]))
        results.append(_result(name, test_dates, actual, predictions))

    # Refit time-series models at each test origin to preserve the same
    # one-step-ahead information set as the machine-learning models.
    for name, order, seasonal_order in [
        ("ARIMA", (1, 1, 1), None),
        ("SARIMA", (1, 1, 1), (1, 1, 1, 12)),
    ]:
        history = train_values.tolist()
        predictions = []
        for idx in range(split, len(clean)):
            if name == "ARIMA":
                fitted = ARIMA(history, order=order).fit()
            else:
                fitted = SARIMAX(
                    history, order=order, seasonal_order=seasonal_order,
                    enforce_stationarity=False, enforce_invertibility=False,
                ).fit(disp=False)
            predictions.append(max(0.0, float(fitted.forecast(1)[0])))
            history.append(float(values.iloc[idx]))
        results.append(_result(name, test_dates, actual, predictions))

    try:
        from prophet import Prophet
        history = train_values.tolist()
        predictions = []
        for idx in range(split, len(clean)):
            pframe = pd.DataFrame({"ds": dates.iloc[:len(history)], "y": history})
            prophet = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False)
            prophet.fit(pframe)
            future = prophet.make_future_dataframe(periods=1, freq="MS", include_history=False)
            predictions.append(max(0.0, float(prophet.predict(future).iloc[-1]["yhat"])))
            history.append(float(values.iloc[idx]))
        results.append(_result("Prophet", test_dates, actual, predictions))
    except ImportError:
        pass

    return results


def forecast_six_models(
    frame: pd.DataFrame,
    horizon: int = DEFAULT_FORECAST_HORIZON,
    date_col: str = "date",
    value_col: str = "cases",
) -> dict[str, list[dict[str, float | str | None]]]:
    """Refit eligible models on all observations and forecast future months.

    Future rows intentionally have no actual_value. Prediction intervals are
    supplied by ARIMA/SARIMA/Prophet; tree models do not claim calibrated bounds.
    """
    if not 1 <= horizon <= 12:
        raise ValueError("Forecast horizon must be between 1 and 12 months.")
    frame = longest_contiguous_monthly_segment(frame, date_col, value_col)
    clean = _validated_contiguous(frame, date_col, value_col)
    if len(clean) < MIN_MONTHS_FOR_COMPARISON:
        raise ValueError(
            f"Need at least {MIN_MONTHS_FOR_COMPARISON} contiguous monthly observations "
            f"before generating future forecasts; received {len(clean)}."
        )

    dates = pd.to_datetime(clean[date_col]).reset_index(drop=True)
    values = clean[value_col].astype(float).reset_index(drop=True)
    future_dates = pd.date_range(dates.iloc[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    output: dict[str, list[dict[str, float | str | None]]] = {}

    features = make_lag_features(values, dates)
    X, y = features.drop(columns="y"), features["y"]
    for name, model in _ml_estimators():
        model.fit(X, y)
        history = values.tolist()
        rows = []
        for next_date in future_dates:
            predicted = _one_step_ml(model, history, pd.Timestamp(next_date))
            rows.append({
                "date": next_date.strftime("%Y-%m-%d"),
                "predicted": predicted,
                "lower_bound": None,
                "upper_bound": None,
                "actual": None,
            })
            history.append(predicted)
        output[name] = rows

    arima = ARIMA(values, order=(1, 1, 1)).fit()
    arima_forecast = arima.get_forecast(steps=horizon)
    arima_mean = np.maximum(0.0, np.asarray(arima_forecast.predicted_mean, dtype=float))
    arima_ci = np.asarray(arima_forecast.conf_int(), dtype=float)
    output["ARIMA"] = [{
        "date": d.strftime("%Y-%m-%d"),
        "predicted": float(v),
        "lower_bound": max(0.0, float(ci[0])),
        "upper_bound": max(float(v), float(ci[1])),
        "actual": None,
    } for d, v, ci in zip(future_dates, arima_mean, arima_ci)]

    sarima = SARIMAX(
        values, order=(1, 1, 1), seasonal_order=(1, 1, 1, 12),
        enforce_stationarity=False, enforce_invertibility=False,
    ).fit(disp=False)
    sarima_forecast = sarima.get_forecast(steps=horizon)
    sarima_mean = np.maximum(0.0, np.asarray(sarima_forecast.predicted_mean, dtype=float))
    sarima_ci = np.asarray(sarima_forecast.conf_int(), dtype=float)
    output["SARIMA"] = [{
        "date": d.strftime("%Y-%m-%d"),
        "predicted": float(v),
        "lower_bound": max(0.0, float(ci[0])),
        "upper_bound": max(float(v), float(ci[1])),
        "actual": None,
    } for d, v, ci in zip(future_dates, sarima_mean, sarima_ci)]

    try:
        from prophet import Prophet
        prophet = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False)
        prophet.fit(pd.DataFrame({"ds": dates, "y": values}))
        future = prophet.make_future_dataframe(periods=horizon, freq="MS", include_history=False)
        prediction = prophet.predict(future)
        output["Prophet"] = [{
            "date": pd.Timestamp(row.ds).strftime("%Y-%m-%d"),
            "predicted": max(0.0, float(row.yhat)),
            "lower_bound": max(0.0, float(row.yhat_lower)),
            "upper_bound": max(max(0.0, float(row.yhat)), float(row.yhat_upper)),
            "actual": None,
        } for row in prediction.itertuples()]
    except ImportError:
        pass

    return output


def _result(name: str, dates: pd.Series, actual: list[float], predicted: list[float]) -> ModelResult:
    metrics = forecast_metrics(actual, predicted)
    predictions = [
        {"date": pd.Timestamp(d).strftime("%Y-%m-%d"), "actual": float(a), "predicted": float(p)}
        for d, a, p in zip(dates, actual, predicted)
    ]
    return ModelResult(name, metrics, predictions)
