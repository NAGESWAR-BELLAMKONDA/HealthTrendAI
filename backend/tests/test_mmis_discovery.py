from __future__ import annotations

from scripts.ingest_mmis import discover_official_reports
from healthtrend.ingestion import extract_monthly_positive_from_mmis_text


class FakeResponse:
    def __init__(self, text: str):
        self.text = text

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self, text: str):
        self.text = text
        self.headers = {}

    def get(self, url: str, timeout: int):
        return FakeResponse(self.text)


def test_discovers_country_and_archived_category_reports():
    html = """
    <a href="/Doc/MMIS/2026/MMIS-Report-Country-Sep-2026.pdf">MMIS Report Country Sep 2026</a>
    <a href="/Doc/MMIS/December-2022/MMIS-CAT-1-December-2022.pdf">MMIS CAT 1 December 2022</a>
    <a href="/Doc/MMIS/December-2022/MMIS-CAT-2-December-2022.pdf">MMIS CAT 2 December 2022</a>
    <a href="/Doc/MMIS/December-2022/MMIS-CAT-3-December-2022.pdf">MMIS CAT 3 December 2022</a>
    """
    found = discover_official_reports(FakeSession(html))
    assert found["country"][2026]["month"] == 9
    assert set(found["categories"][2022]) == {1, 2, 3}
    assert found["categories"][2022][2]["url"].endswith("MMIS-CAT-2-December-2022.pdf")


def test_auto_month_coverage_uses_exact_positive_current_year_row():
    text = """GRAPH 1: TESTED
GRAPH 2: MONTH WISE TREND OF POSITIVE IN INDIA
Positive Current Year 10694 7868 10823 13621 21228 33888 33839 26591 22534
Positive Last Year 9722 7725 9168 12059 15695 23175 39102 35643 33442
GRAPH 3: PF
"""
    frame = extract_monthly_positive_from_mmis_text(text, 2026, report_month=None, row_label=None)
    assert len(frame) == 9
    assert frame.iloc[0]["cases"] == 10694
    assert frame.iloc[-1]["cases"] == 22534
