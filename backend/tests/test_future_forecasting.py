import pandas as pd
import pytest

from healthtrend.models import (
    MIN_MONTHS_FOR_COMPARISON,
    compare_six_models,
    forecast_six_models,
)


def test_comparison_requires_five_contiguous_years():
    frame = pd.DataFrame({
        "date": pd.date_range("2020-01-01", periods=36, freq="MS"),
        "cases": range(36),
    })
    with pytest.raises(ValueError, match="60 contiguous"):
        compare_six_models(frame)


def test_future_forecast_rejects_short_series_before_fitting():
    frame = pd.DataFrame({
        "date": pd.date_range("2020-01-01", periods=MIN_MONTHS_FOR_COMPARISON - 1, freq="MS"),
        "cases": range(MIN_MONTHS_FOR_COMPARISON - 1),
    })
    with pytest.raises(ValueError, match="60 contiguous"):
        forecast_six_models(frame, horizon=6)


def test_future_forecast_rejects_missing_months():
    dates = list(pd.date_range("2018-01-01", periods=MIN_MONTHS_FOR_COMPARISON + 1, freq="MS"))
    dates.pop(10)
    frame = pd.DataFrame({"date": dates, "cases": range(len(dates))})
    with pytest.raises(ValueError, match="missing or irregular"):
        forecast_six_models(frame, horizon=6)


def test_future_forecast_horizon_is_bounded():
    frame = pd.DataFrame({
        "date": pd.date_range("2018-01-01", periods=MIN_MONTHS_FOR_COMPARISON, freq="MS"),
        "cases": range(MIN_MONTHS_FOR_COMPARISON),
    })
    with pytest.raises(ValueError, match="between 1 and 12"):
        forecast_six_models(frame, horizon=13)
