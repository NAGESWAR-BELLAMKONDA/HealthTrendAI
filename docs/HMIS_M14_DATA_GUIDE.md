# HMIS M14 monthly inpatient-admissions data guide

HealthTrend AI accepts verified monthly HMIS inpatient-admissions observations for the separate `hospital_admissions` forecasting target.

## Accepted indicator

Use the HMIS monthly total inpatient-admissions item only:

- Legacy HMIS wording: `Total number of patients admitted (Inpatients) during the month`
- M14 item code alias: `14.10.1 Admissions`

Do not substitute OPD visits, midnight inpatient headcount, patient-days, discharges, disease-specific admissions, or sex/age subgroup rows. The parser selects the total category and, where present, the combined public/private and rural/urban facility aggregate to avoid double counting.

## Official source access

- National HMIS portal: https://hmis.mohfw.gov.in/#/
- Tamil Nadu NHM HMIS information: https://nhm.tn.gov.in/health-management-information-system-hmis-updated/
- HMIS reporting formats: https://nhm.hp.gov.in/reporting-formats

HMIS is a monthly administrative reporting system. The public HMIS portal may require authorized access to obtain detailed monthly exports. Do not scrape or bypass authenticated access. Use an export that you are authorized to download and retain its source URL/title for provenance.

## CSV format

The input file must contain these columns (case-sensitive):

```csv
fiscal_year,month,state,indicator,category,value,district_as_per_lgd,facility_category,note
```

- `fiscal_year`: financial year such as `2023-24`
- `month`: month name or abbreviation, e.g. `April`, `Jan`
- `state`: `All India` for a national series, or the exact state name for a state-level series
- `indicator`: one of the accepted inpatient-admissions labels above
- `category`: `TOTAL` / `Total` only; subgroup rows are excluded
- `value`: non-negative monthly admission count
- `district_as_per_lgd`, `facility_category`, `note`: optional source fields when present

Keep one national total per month for the national forecast. Do not combine district totals with the national total. When a district export is used, select one district and keep that location consistent for the whole series.

## Add the source file to the pipeline

1. Save the authorized CSV export under `data/raw/hmis/` (create the folder if needed).
2. Keep one or more fiscal-year CSVs there; use the same geography and indicator across files. Name archived files with their fiscal year (for example, `hmis_2019-20.csv`) so the workflow can attach the matching Dataful dataset URL. For any other export, add a same-basename `.source-url.txt` file containing its exact source page URL.
3. In GitHub Actions, run **HealthTrend AI — Scheduled Data Pipeline** manually, or push the files to `main`.
4. The workflow validates the exact indicator, stores the source and facts in Supabase, runs descriptive mining, and runs the six-model comparison plus six-month forecast if the longest uninterrupted monthly segment has at least 22 observations.
5. The dashboard's **Forecasting & Comparison → Hospital admissions** target then displays its own saved metrics, holdout chart and future projections.

Public archived HMIS monthly datasets are listed here for 2019-20, 2020-21 and 2021-22: https://dataful.in/datasets/6222/, https://dataful.in/datasets/6221/ and https://dataful.in/datasets/6220/. These are republished historical HMIS extracts, not a live current feed; the dataful records describe monthly state-level data and mark source values provisional. If you use them, retain only the All India total row and verify the M14 item is present in all three years. The combined fiscal years cover 36 months only if every monthly row is present.\n\nAt least 22 consecutive monthly observations are needed for the preliminary comparison; 36 are recommended. Gaps are never interpolated. If the file is malformed or the exact indicator is absent, the ETL run fails rather than silently substituting another measure.
