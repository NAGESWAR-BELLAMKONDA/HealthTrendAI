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

The monthly GitHub Actions workflow automatically ingests CSV files found here, runs admission trend mining and evaluates forecasts only when there are at least 24 consecutive monthly observations in one uninterrupted segment. Do not place patient-level identifiers or private health records here. Do not put malaria case counts, OPD visits, maternal-health indicators or other measures in this folder as a substitute for inpatient admissions.

Official HMIS portal: https://hmis.mohfw.gov.in/#/


Public HMIS reference for dataset discovery:
- Official HMIS portal and reports: https://hmis.mohfw.gov.in/#/
- The MoSPI dataset compendium describes HMIS as monthly administrative data with All-India, state, district, sub-district and facility-level disaggregation, and points to the HMIS portal's Publication/Reports section.
- A public republished HMIS 2021–22 state/month medical-services dataset includes the M14 inpatient indicator; validate the exact indicator, TOTAL category and geography before ingestion: https://dataful.in/datasets/6220/

The public 2021–22 file alone is not a long enough history for the 24-month comparison. Combine consecutive fiscal-year exports for the same geography, or obtain a longer official portal export. Never sum the All India row together with state rows.
