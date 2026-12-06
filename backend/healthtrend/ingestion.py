from __future__ import annotations

import calendar
import re
from pathlib import Path
from typing import Iterable

import pandas as pd

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})


def validate_monthly_observations(frame: pd.DataFrame, date_col: str = "date", value_col: str = "cases") -> pd.DataFrame:
    required = {date_col, value_col}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    out = frame.copy()
    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.to_period("M").dt.to_timestamp()
    out[value_col] = pd.to_numeric(out[value_col], errors="coerce")
    out = out.dropna(subset=[date_col, value_col]).sort_values(date_col)
    if (out[value_col] < 0).any():
        raise ValueError("Negative counts are not valid observations")
    if out[date_col].duplicated().any():
        raise ValueError("Duplicate month observations found; resolve source duplicates explicitly")
    return out.reset_index(drop=True)


def merge_verified_monthly_history(
    current: pd.DataFrame,
    historical: pd.DataFrame,
    date_col: str = "date",
    value_col: str = "cases",
) -> pd.DataFrame:
    """Merge verified current source rows with prior warehouse history.

    Current-source rows take precedence for a month. Missing months stay missing;
    the merge never interpolates or synthesizes observations.
    """
    current_clean = validate_monthly_observations(current, date_col, value_col)
    historical_clean = validate_monthly_observations(historical, date_col, value_col)
    combined = pd.concat([historical_clean, current_clean], ignore_index=True)
    combined = combined.sort_values(date_col).drop_duplicates(subset=[date_col], keep="last")
    return validate_monthly_observations(combined, date_col, value_col)


def extract_monthly_positive_from_mmis_text(text: str, year: int, report_month: int | None = None, row_label: str | None = None) -> pd.DataFrame:
    """Extract the exact monthly positive-case row from an NCVBDC MMIS PDF's text."""
    if report_month is not None and not 1 <= report_month <= 12:
        raise ValueError("report_month must be 1..12")
    upper = text.upper()
    start = upper.find("GRAPH 2")
    end = upper.find("GRAPH 3", start + 1)
    if start < 0:
        raise ValueError("Could not locate GRAPH 2 (monthly positive cases) in MMIS report")
    section = text[start:end] if end >= 0 else text[start:]

    # Detect the current-year label inside GRAPH 2 only. Other pages in the
    # same PDF contain category tables with different labels; searching the
    # entire PDF can select a label that does not belong to the national row.
    if row_label is None:
        row_label = (
            "Positive Current Year"
            if re.search(r"Positive\s+Current\s+Year", section, re.IGNORECASE)
            else "TPC Current Year"
        )
    # PDF text extraction may insert line breaks or repeated spaces inside
    # table labels. Match label whitespace flexibly while keeping the value
    # capture bounded by the following comparison row.
    label_pattern = r"\s+".join(re.escape(part) for part in row_label.split())
    row_match = re.search(
        label_pattern
        + r"(.*?)(?:Positive\s+(?:Last Year|Avg Last 3 Years)|"
          r"TPC\s+(?:Last Year|Avg Last 3 Years|3 Year Average)|"
          r"There is an increase|$)",
        section,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not row_match:
        raise ValueError(f"Could not locate row: {row_label}")
    raw_values = re.findall(r"(?<![A-Za-z])\d[\d,]*", row_match.group(1))
    values = [int(v.replace(",", "")) for v in raw_values]
    if not values:
        raise ValueError(f"No numeric values found for {row_label}")
    if report_month is not None and len(values) < report_month:
        raise ValueError(f"Report contains {len(values)} values for {row_label}, expected at least {report_month}")
    report_month = report_month or len(values)
    rows = [
        {"date": pd.Timestamp(year=year, month=m, day=1), "cases": values[m - 1],
         "country": "India", "disease": "Malaria", "indicator": "TPC" if row_label.upper().startswith("TPC") else "Positive"}
        for m in range(1, report_month + 1)
    ]
    return validate_monthly_observations(pd.DataFrame(rows))


def extract_tpc_from_mmis_text(text: str, year: int, report_month: int) -> pd.DataFrame:
    """Backward-compatible parser for the TPC Current Year row."""
    return extract_monthly_positive_from_mmis_text(text, year, report_month, "TPC Current Year")


def extract_monthly_positive_from_mmis_pdf(pdf_path: str | Path, year: int, report_month: int | None = None, row_label: str | None = None) -> pd.DataFrame:
    """Extract exact monthly values from the MMIS Graph 2 table when available."""
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("Install pdfplumber to parse NCVBDC MMIS PDFs") from exc

    with pdfplumber.open(str(pdf_path)) as pdf:
        pages = [(page.extract_text() or "", page.extract_tables() or []) for page in pdf.pages]

    all_text = "\n".join(text for text, _ in pages)
    labels = [row_label] if row_label else ["Positive Current Year", "TPC Current Year"]

    for page_text, tables in pages:
        if "GRAPH 2" not in page_text.upper():
            continue
        for table in tables:
            for row in table or []:
                if not row:
                    continue
                first = re.sub(r"\s+", " ", str(row[0] or "")).strip().casefold()
                matched_label = next(
                    (label for label in labels if first == re.sub(r"\s+", " ", label).strip().casefold()),
                    None,
                )
                if not matched_label:
                    continue
                values = []
                for cell in row[1:]:
                    token = str(cell or "").strip().replace(",", "")
                    if re.fullmatch(r"\d+(?:\.0+)?", token):
                        values.append(int(float(token)))
                    elif token:
                        raise ValueError(f"Unexpected non-numeric cell in {matched_label}: {cell!r}")
                if not values or len(values) > 12:
                    raise ValueError(f"Invalid monthly value count for {matched_label}: {len(values)}")
                if report_month is not None and len(values) < report_month:
                    raise ValueError(
                        f"Report contains {len(values)} values for {matched_label}, expected at least {report_month}"
                    )
                month_count = report_month or len(values)
                rows = [
                    {
                        "date": pd.Timestamp(year=year, month=month, day=1),
                        "cases": values[month - 1],
                        "country": "India",
                        "disease": "Malaria",
                        "indicator": "TPC" if matched_label.upper().startswith("TPC") else "Positive",
                    }
                    for month in range(1, month_count + 1)
                ]
                return validate_monthly_observations(pd.DataFrame(rows))

    # Some older PDFs do not expose extractable tables. Retain the strict text
    # parser as a fallback; select its row label only within Graph 2.
    fallback_label = row_label
    if fallback_label is None:
        graph_start = all_text.upper().find("GRAPH 2")
        graph_end = all_text.upper().find("GRAPH 3", graph_start + 1)
        graph_section = all_text[graph_start:graph_end] if graph_start >= 0 and graph_end >= 0 else all_text
        fallback_label = (
            "Positive Current Year"
            if re.search(r"Positive\s+Current\s+Year", graph_section, re.IGNORECASE)
            else "TPC Current Year"
        )
    return extract_monthly_positive_from_mmis_text(all_text, year, report_month, fallback_label)


def extract_tpc_from_mmis_pdf(pdf_path: str | Path, year: int, report_month: int) -> pd.DataFrame:
    return extract_monthly_positive_from_mmis_pdf(pdf_path, year, report_month, "TPC Current Year")


def load_mmis_pdf_files(reports: Iterable[tuple[str, int, int]]) -> pd.DataFrame:
    frames = [extract_tpc_from_mmis_pdf(path, year, month) for path, year, month in reports]
    if not frames:
        raise ValueError("No MMIS report files supplied")
    return validate_monthly_observations(pd.concat(frames, ignore_index=True))


def load_hmis_monthly_csv(path: str | Path, indicator_pattern: str) -> pd.DataFrame:
    """Normalize one explicitly selected HMIS monthly indicator; never infer its meaning."""
    raw = pd.read_csv(path)
    required = {"fiscal_year", "month", "state", "indicator", "value"}
    if not required.issubset(raw.columns):
        raise ValueError(f"HMIS CSV must contain columns: {sorted(required)}")
    selected = raw[raw["indicator"].astype(str).str.contains(indicator_pattern, case=False, regex=True, na=False)].copy()
    if selected.empty:
        raise ValueError("No HMIS rows matched the explicitly configured indicator")
    def month_start(row: pd.Series) -> pd.Timestamp:
        month = MONTHS.get(str(row["month"]).strip().lower())
        if not month:
            raise ValueError(f"Unknown HMIS month: {row['month']}")
        start_year = int(str(row["fiscal_year"])[:4])
        return pd.Timestamp(year=start_year if month >= 4 else start_year + 1, month=month, day=1)
    selected["date"] = selected.apply(month_start, axis=1)
    selected["value"] = pd.to_numeric(selected["value"], errors="coerce")
    selected = selected.dropna(subset=["value"])
    if (selected["value"] < 0).any():
        raise ValueError("HMIS contains negative counts; inspect source records")
    return selected


def load_hmis_ipd_monthly_csv(
    path: str | Path,
    state: str = "All India",
    district: str | None = None,
    indicator_pattern: str = r"Total number of patients admitted \(Inpatients\) during the month|14\.10\.1\s*Admissions",
) -> pd.DataFrame:
    """Extract monthly IPD admissions from an HMIS CSV without mixing categories.

    Supports state-month HMIS exports (9 columns) and district/sub-district
    HMIS exports (12/14 columns). For district exports, selects the combined
    public/private and rural/urban facility aggregate when that column exists,
    and sums sub-district rows to the district-month level.
    """
    raw = pd.read_csv(path)
    required = {"fiscal_year", "month", "state", "indicator", "category", "value"}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f"HMIS IPD CSV is missing columns: {sorted(missing)}")

    selected = raw[
        raw["indicator"].astype(str).str.contains(indicator_pattern, case=False, regex=True, na=False)
    ].copy()
    if selected.empty:
        raise ValueError("The exact monthly inpatient-admission indicator was not found")

    selected = selected[selected["state"].astype(str).str.casefold() == state.casefold()]
    if selected.empty:
        raise ValueError(f"No HMIS IPD rows found for state selection: {state}")

    if district is not None:
        district_col = "district_as_per_lgd" if "district_as_per_lgd" in selected.columns else (
            "district" if "district" in selected.columns else "district_as_per_source"
        )
        if district_col not in selected.columns:
            raise ValueError("District filter requested but the HMIS file has no district column")
        selected = selected[selected[district_col].astype(str).str.casefold() == district.casefold()]
        if selected.empty:
            raise ValueError(f"No HMIS IPD rows found for district: {district}")

    selected = selected[selected["category"].astype(str).str.strip().str.casefold().isin({"total", "all", "total "})]
    if selected.empty:
        raise ValueError("No total-category IPD records found; refusing to sum age subgroups with totals")

    if "facility_category" in selected.columns:
        combined = selected["facility_category"].astype(str).str.casefold().str.contains(
            r"public and private facilities.*rural and urban facilities", regex=True, na=False
        )
        if combined.any():
            selected = selected[combined]
        else:
            raise ValueError("Combined facility aggregate not found; refusing to double-count facility categories")

    selected["date"] = selected.apply(
        lambda row: pd.Timestamp(
            year=int(str(row["fiscal_year"])[:4]) if MONTHS.get(str(row["month"]).strip().lower(), 0) >= 4
            else int(str(row["fiscal_year"])[:4]) + 1,
            month=MONTHS.get(str(row["month"]).strip().lower(), 0),
            day=1,
        ) if MONTHS.get(str(row["month"]).strip().lower(), 0) else pd.NaT,
        axis=1,
    )
    selected["cases"] = pd.to_numeric(selected["value"], errors="coerce")
    selected = selected.dropna(subset=["date", "cases"])
    if (selected["cases"] < 0).any():
        raise ValueError("HMIS IPD series contains negative admissions")

    group_cols = ["date", "state"]
    location_col = "district_as_per_lgd" if "district_as_per_lgd" in selected.columns else (
        "district" if "district" in selected.columns else None
    )
    if location_col:
        group_cols.append(location_col)
    if "note" in selected.columns:
        selected["note"] = selected["note"].fillna("").astype(str).str.strip()
        grouped = selected.groupby(group_cols, as_index=False).agg(
            cases=("cases", "sum"),
            source_note=("note", lambda values: "; ".join(sorted({v for v in values if v}))),
        )
    else:
        grouped = selected.groupby(group_cols, as_index=False)["cases"].sum()
    if grouped["date"].duplicated().any() and location_col is None:
        raise ValueError("Multiple HMIS IPD records per month remain; check aggregation dimensions")
    grouped = grouped.rename(columns={location_col: "district"} if location_col else {})
    return grouped.sort_values("date").reset_index(drop=True)
