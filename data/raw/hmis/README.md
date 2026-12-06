# HMIS M14 source drop

Place only an official, verified HMIS monthly export for the exact inpatient-admissions indicator in this folder:

`Total number of patients admitted (Inpatients) during the month`

Required columns:
- `fiscal_year`
- `month`
- `state` (national row must be `All India`)
- `indicator`
- `category` (must contain the TOTAL aggregate)
- `value`

If the export includes `facility_category`, it must contain the combined public/private and rural/urban total. The parser rejects ambiguous subgroup totals to prevent double-counting.

The monthly GitHub Actions workflow automatically ingests CSV files found here, runs admission trend mining and evaluates forecasts only when there are at least 60 continuous monthly observations. Do not place patient-level identifiers or private health records here. Do not put malaria case counts, OPD visits, maternal-health indicators or other measures in this folder as a substitute for inpatient admissions.

Official HMIS portal: https://hmis.mohfw.gov.in/#/
