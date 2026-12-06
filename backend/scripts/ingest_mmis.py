from __future__ import annotations

import argparse
import calendar
from html.parser import HTMLParser
import os
from pathlib import Path
import re
from urllib.parse import urljoin

import pandas as pd
import requests

from healthtrend.ingestion import (
    extract_monthly_positive_from_mmis_pdf,
    merge_verified_monthly_history,
    validate_monthly_observations,
)

MMIS_INDEX = "https://ncvbdc.mohfw.gov.in/index1.php?font=Normal&level=1&lid=3957&sublinkid=5879&theme=Green"
MONTH_NUMBER = {name.lower(): number for number, name in enumerate(calendar.month_name) if name}
MONTH_NUMBER.update({name.lower(): number for number, name in enumerate(calendar.month_abbr) if name})


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[dict[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.links.append({"title": " ".join(" ".join(self._text).split()), "url": self._href})
            self._href = None
            self._text = []


def discover_official_reports(session: requests.Session | None = None) -> dict:
    """Discover current country reports and archived category reports from NCVBDC's own index."""
    client = session or requests.Session()
    response = client.get(MMIS_INDEX, timeout=45)
    response.raise_for_status()
    parser = LinkCollector()
    parser.feed(response.text)

    country: dict[int, dict] = {}
    categories: dict[int, dict[int, dict]] = {}
    for link in parser.links:
        title = link["title"]
        url = urljoin(MMIS_INDEX, link["url"])
        if not url.lower().endswith(".pdf"):
            continue
        normalized = re.sub(r"\s+", " ", title).strip()
        year_match = re.search(r"(20\d{2})", normalized)
        if not year_match:
            continue
        year = int(year_match.group(1))
        month_match = re.search(
            r"\b(" + "|".join(sorted(MONTH_NUMBER, key=len, reverse=True)) + r")\b",
            normalized,
            flags=re.IGNORECASE,
        )
        month = MONTH_NUMBER.get(month_match.group(1).lower()) if month_match else None
        if not month:
            continue

        if re.search(r"MMIS\s+Report\s+Country", normalized, re.IGNORECASE):
            country[year] = {
                "year": year, "month": month, "title": normalized,
                "url": url, "kind": "country",
            }
            continue
        category_match = re.search(r"MMIS\s+CAT\s*([123])", normalized, re.IGNORECASE)
        if category_match:
            category = int(category_match.group(1))
            categories.setdefault(year, {})[category] = {
                "year": year, "month": month, "category": category,
                "title": normalized, "url": url, "kind": "category",
            }

    if not country and not categories:
        raise RuntimeError("NCVBDC MMIS index was reachable but no recognized official PDF links were found.")
    return {"country": country, "categories": categories}


def _download_pdf(url: str, path: Path, session: requests.Session) -> None:
    response = session.get(url, timeout=90)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF"):
        raise RuntimeError(f"Official source did not return a PDF: {url}")
    path.write_bytes(response.content)


def _parse_report(report: dict, raw_dir: Path, session: requests.Session) -> pd.DataFrame:
    safe_kind = report["kind"]
    suffix = f"_cat{report['category']}" if safe_kind == "category" else "_country"
    path = raw_dir / f"mmis_india_{report['year']}{suffix}.pdf"
    _download_pdf(report["url"], path, session)
    parsed = extract_monthly_positive_from_mmis_pdf(
        path, year=report["year"], report_month=None, row_label=None
    )
    parsed["source_report_period"] = report["title"]
    parsed["source_pdf_url"] = report["url"]
    parsed["source_kind"] = safe_kind
    if safe_kind == "category":
        parsed["source_category"] = report["category"]
    return parsed


def download_reports(raw_dir: Path) -> pd.DataFrame:
    """Fetch exact monthly values from the latest reports listed by NCVBDC.

    Country-level reports are preferred where available. For 2020–2022, where
    the official index exposes only three mutually exclusive state-category
    reports, their exact monthly TPC rows are summed only if all three parse
    successfully and cover identical months. No chart-read estimates or
    interpolation are used.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "HealthTrendAI-DWDM-Research/1.0"})
    discovered = discover_official_reports(session)
    frames: list[pd.DataFrame] = []
    warnings: list[str] = []

    for year, report in sorted(discovered["country"].items()):
        try:
            frames.append(_parse_report(report, raw_dir, session))
        except Exception as exc:
            warnings.append(f"{year} country report skipped: {exc}")

    for year, reports in sorted(discovered["categories"].items()):
        if year in discovered["country"]:
            continue
        if set(reports) != {1, 2, 3}:
            warnings.append(f"{year} category archive skipped: categories 1, 2 and 3 were not all listed.")
            continue
        try:
            parts = [_parse_report(reports[c], raw_dir, session) for c in (1, 2, 3)]
            lengths = {len(part) for part in parts}
            months = [part["date"].tolist() for part in parts]
            if len(lengths) != 1 or not all(months[0] == value for value in months[1:]):
                raise ValueError("Category reports do not cover identical month ranges; refusing partial national totals.")
            combined = parts[0][["date"]].copy()
            combined["cases"] = sum(part["cases"].to_numpy() for part in parts)
            combined["country"] = "India"
            combined["disease"] = "Malaria"
            combined["indicator"] = "TPC"
            combined["source_report_period"] = f"NCVBDC MMIS Categories 1+2+3, {year}"
            combined["source_pdf_url"] = MMIS_INDEX
            combined["source_kind"] = "category_aggregate"
            combined["source_report_urls"] = " ; ".join(reports[c]["url"] for c in (1, 2, 3))
            frames.append(combined)
        except Exception as exc:
            warnings.append(f"{year} category archive skipped: {exc}")

    if not frames:
        raise RuntimeError("No exact NCVBDC monthly positive-case series could be parsed.")

    combined = pd.concat(frames, ignore_index=True)
    # A country report and a category aggregate must never both contribute
    # the same national month. Prefer the direct country report.
    combined["source_priority"] = combined["source_kind"].map(
        {"country": 0, "category_aggregate": 1}
    ).fillna(9)
    combined = combined.sort_values(["date", "source_priority"])
    combined = combined.drop_duplicates(subset=["date"], keep="first")
    combined = validate_monthly_observations(combined)
    combined = combined.drop(columns=["source_priority"], errors="ignore")

    if warnings:
        print("NCVBDC archive coverage notes:")
        for warning in warnings:
            print(f" - {warning}")
    print(
        f"NCVBDC exact national malaria-positive observations: {len(combined)} "
        f"months, {combined['date'].min():%Y-%m} to {combined['date'].max():%Y-%m}"
    )
    return combined


def upsert_supabase(frame: pd.DataFrame) -> pd.DataFrame:
    from supabase import create_client
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    source_ids = {}
    source_columns = ["source_pdf_url", "source_report_period", "source_kind"]
    for source_url, group in frame.groupby("source_pdf_url", dropna=False):
        report_period = str(group["source_report_period"].iloc[0])
        source_kind = str(group["source_kind"].iloc[0])
        description = (
            "National monthly malaria positive cases calculated by summing the three "
            "mutually exclusive NCVBDC state categories (1, 2 and 3), only where all "
            "three exact report rows cover the same months."
            if source_kind == "category_aggregate"
            else f"Exact monthly national malaria positive cases from the official NCVBDC MMIS report: {report_period}."
        )
        record = {
            "source_name": f"NCVBDC MMIS — {report_period}",
            "publisher": "NCVBDC, Directorate General of Health Services, MoHFW, Government of India",
            "source_url": str(source_url),
            "dataset_description": description,
            "geography": "India (national)",
            "refresh_frequency": "Monthly report publication",
            "last_checked_at": pd.Timestamp.now(tz="UTC").isoformat(),
            "last_loaded_at": pd.Timestamp.now(tz="UTC").isoformat(),
        }
        saved = client.table("dataset_sources").upsert(record, on_conflict="source_url").execute()
        source_ids[str(source_url)] = saved.data[0]["id"]

    location = client.table("dim_location").upsert(
        {"country_code": "IN", "country_name": "India", "location_label": "India — National"},
        on_conflict="country_name,admin1_name,admin2_name,location_label",
    ).execute().data[0]
    disease = client.table("dim_disease").upsert(
        {"disease_code": "MALARIA", "disease_name": "Malaria", "disease_category": "Vector-borne disease"},
        on_conflict="disease_code,disease_name,disease_category,icd_code",
    ).execute().data[0]

    date_rows = []
    for dt in pd.to_datetime(frame["date"]).drop_duplicates():
        date_rows.append({
            "date_key": int(dt.strftime("%Y%m%d")), "full_date": dt.strftime("%Y-%m-%d"),
            "year": dt.year, "quarter": (dt.month - 1) // 3 + 1, "month": dt.month,
            "month_name": dt.strftime("%B"), "week_of_year": int(dt.strftime("%V")),
            "day_of_month": dt.day, "day_of_week": dt.isoweekday(), "is_weekend": dt.isoweekday() >= 6,
        })
    client.table("dim_date").upsert(date_rows, on_conflict="date_key").execute()

    facts = []
    for row in frame.to_dict(orient="records"):
        dt = pd.Timestamp(row["date"])
        facts.append({
            "date_key": int(dt.strftime("%Y%m%d")), "location_id": location["id"],
            "disease_id": disease["id"], "source_id": source_ids[str(row["source_pdf_url"])],
            "case_count": float(row["cases"]), "measure_unit": "positive malaria cases",
            "is_estimated": False, "source_record_id": f"MALARIA-POSITIVE-{dt:%Y-%m}",
        })
    client.table("fact_disease_cases").upsert(
        facts, on_conflict="date_key,location_id,disease_id,source_id"
    ).execute()

    # Model comparison must use the full verified warehouse history, not just
    # the latest report's partial year-to-date row. Read back all persisted
    # national malaria months after the current source upsert.
    history_response = (
        client.table("fact_disease_cases")
        .select("case_count,dim_date(full_date)")
        .eq("location_id", location["id"])
        .eq("disease_id", disease["id"])
        .order("date_key")
        .range(0, 4999)
        .execute()
    )
    history_rows = []
    for item in history_response.data or []:
        date_dimension = item.get("dim_date") or {}
        if isinstance(date_dimension, list):
            date_dimension = date_dimension[0] if date_dimension else {}
        if date_dimension.get("full_date") is not None and item.get("case_count") is not None:
            history_rows.append({
                "date": date_dimension["full_date"],
                "cases": item["case_count"],
            })
    historical = pd.DataFrame(history_rows, columns=["date", "cases"])
    return merge_verified_monthly_history(frame[["date", "cases"]], historical)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Automatically discover, download and ingest official NCVBDC MMIS monthly malaria reports."
    )
    parser.add_argument("--output", default="../../data/processed/india_malaria_monthly_ncvbdc.csv")
    parser.add_argument("--push-supabase", action="store_true")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[2]
    frame = download_reports(repo_root / "data" / "raw" / "mmis")
    if args.push_supabase:
        frame = upsert_supabase(frame)
        print("Upserted current NCVBDC report and rebuilt the full verified national warehouse history")
    output = (Path(__file__).resolve().parent / args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    print(f"Validated {len(frame)} verified monthly observations: {frame['date'].min()} to {frame['date'].max()}")
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
