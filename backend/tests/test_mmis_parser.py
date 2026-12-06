import pandas as pd
import pytest
from healthtrend.ingestion import extract_tpc_from_mmis_text, merge_verified_monthly_history


def test_extracts_monthly_tpc_from_report_table():
    text = """GRAPH 1: BSE
GRAPH 2: MONTH WISE TREND OF TPC IN COUNTRY
Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec
TPC Current Year 9722 7725 9168 12059 15695 23175 39102 35643 33442 25486 28015 18151
TPC 3 Year Average 6690 5612 5886 7139 9418 14658 27241 27444 27360 21085 18683 15172
There is an increase of TPC by 38.09%
GRAPH 3: PF
"""
    result = extract_tpc_from_mmis_text(text, 2024, 12)
    assert len(result) == 12
    assert result.iloc[0]["cases"] == 9722
    assert result.iloc[-1]["cases"] == 18151


def test_rejects_short_report_row():
    text = "GRAPH 2 TPC Current Year 10695 7875 10827 13624 TPC 3 Year Average 1 2 3 4 GRAPH 3"
    with pytest.raises(ValueError, match="expected at least 12"):
        extract_tpc_from_mmis_text(text, 2025, 12)

def test_detects_national_row_inside_graph_two_not_other_pdf_pages():
    text = """GRAPH 2: MONTH WISE TREND OF TPC IN COUNTRY
Jan Feb Mar Apr
TPC Current Year 100 110 120 130
TPC 3 Year Average 90 95 100 105
GRAPH 3: PF
GRAPH 2: MONTH WISE TREND OF POSITIVE IN CATEGORY I
Positive Current Year 10 11 12 13
"""
    from healthtrend.ingestion import extract_monthly_positive_from_mmis_text

    result = extract_monthly_positive_from_mmis_text(text, 2024)
    assert result["cases"].tolist() == [100, 110, 120, 130]

def test_extracts_values_when_pdf_wraps_table_label_across_lines():
    text = """GRAPH 2: MONTH WISE TREND OF TPC IN COUNTRY
Jan Feb Mar Apr
TPC
Current
Year 100 110 120 130
TPC 3 Year Average 90 95 100 105
GRAPH 3: PF
"""
    result = extract_tpc_from_mmis_text(text, 2024, 4)
    assert result["cases"].tolist() == [100, 110, 120, 130]


def test_merges_current_verified_report_with_full_history_without_filling_gaps():
    historical = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=3, freq="MS"),
        "cases": [10, 20, 30],
    })
    current = pd.DataFrame({
        "date": pd.to_datetime(["2024-03-01", "2024-05-01"]),
        "cases": [33, 50],
    })
    merged = merge_verified_monthly_history(current, historical)
    assert merged["date"].dt.strftime("%Y-%m").tolist() == [
        "2024-01", "2024-02", "2024-03", "2024-05"
    ]
    assert merged["cases"].tolist() == [10, 20, 33, 50]
