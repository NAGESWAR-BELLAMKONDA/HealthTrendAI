# HMIS M14 source drop

Place only an official, verified HMIS monthly export for the exact inpatient-admissions indicator in this folder:

`Total number of patients admitted (Inpatients) during the month` or the M14 item code `14.10.1 Admissions`

Required columns:
- `fiscal_year`
- `month`
- `state` (national row must be `All India`)
- `indicator`
- `category` (must contain the TOTAL aggregate)
- `value`

If the export includes `facility_category`, it must contain the combined public/private and rural/urban total. The parser rejects ambiguous subgroup totals to prevent double-counting.

The monthly GitHub Actions workflow automatically ingests CSV files found here, runs admission trend mining and evaluates forecasts only when there are at least 22 consecutive monthly observations in one uninterrupted segment. Do not place patient-level identifiers or private health records here. Do not put malaria case counts, OPD visits, maternal-health indicators or other measures in this folder as a substitute for inpatient admissions.

Official HMIS portal: https://hmis.mohfw.gov.in/#/


Public HMIS reference for dataset discovery:
- Official HMIS portal and reports: https://hmis.mohfw.gov.in/#/
- The MoSPI dataset compendium describes HMIS as monthly administrative data with All-India, state, district, sub-district and facility-level disaggregation, and points to the HMIS portal's Publication/Reports section.
- A public republished HMIS 2021–22 state/month medical-services dataset includes the M14 inpatient indicator; validate the exact indicator, TOTAL category and geography before ingestion: https://dataful.in/datasets/6220/

The public 2021–22 file alone is not a long enough history for the 22-month preliminary comparison. Combine consecutive fiscal-year exports for the same geography, or obtain a longer official portal export. Never sum the All India row together with state rows.


Public archived monthly state-level HMIS medical-services extracts that can be used as historical input after downloading and validating the exact M14 inpatient-admissions rows:
- 2019-20: https://dataful.in/datasets/6222/
- 2020-21: https://dataful.in/datasets/6221/
- 2021-22: https://dataful.in/datasets/6220/

These are republished HMIS datasets, not a live current feed. Keep the All India aggregate only; do not add the All India row to state rows. Check that the M14 total indicator exists in each file and that all 36 months are present before treating the combined series as continuous. The source notes mark values provisional, so preserve the note and state that limitation in any report.
