import pandas as pd
import pytest
from healthtrend.models import (
    MIN_MONTHS_FOR_COMPARISON,
    compare_six_models,
    longest_contiguous_monthly_segment,
)


def test_model_comparison_requires_at_least_24_months():
    frame = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=16, freq="MS"), "cases": range(16)})
    with pytest.raises(ValueError, match="at least 24"):
        compare_six_models(frame)


def test_longest_contiguous_segment_uses_valid_observed_run_without_filling_gaps():
    dates = list(pd.date_range("2020-01-01", periods=30, freq="MS"))
    dates += list(pd.date_range("2023-01-01", periods=26, freq="MS"))
    frame = pd.DataFrame({"date": dates, "cases": range(len(dates))})
    segment = longest_contiguous_monthly_segment(frame)
    assert len(segment) == 30
    assert segment["date"].min() == pd.Timestamp("2020-01-01")
    assert segment["date"].max() == pd.Timestamp("2022-06-01")


def test_model_comparison_rejects_shortest_segment_when_all_segments_too_short():
    dates = list(pd.date_range("2020-01-01", periods=12, freq="MS"))
    dates += list(pd.date_range("2022-01-01", periods=11, freq="MS"))
    frame = pd.DataFrame({"date": dates, "cases": range(len(dates))})
    with pytest.raises(ValueError, match="at least 24"):
        compare_six_models(frame)
