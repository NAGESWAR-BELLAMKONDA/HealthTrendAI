# HealthTrend AI — final DWDM implementation audit

Audit date: 7 December 2026  
Repository: https://github.com/NAGESWAR-BELLAMKONDA/HealthTrendAI  
Live application: https://nageswar-bellamkonda.github.io/HealthTrendAI/

## Alignment with the capstone PPT

The 13-slide presentation defines four problems: fragmented healthcare data; difficulty identifying disease trend/seasonal/geographical patterns; unreliable disease/admission forecasts; and the need for empirical ML vs time-series comparison.

The implementation follows the three academic modules:
1. Data Warehousing & Preprocessing — official-source ingestion, validation, ETL, star schema and provenance.
2. Disease Trend Mining & ML Analysis — trend, MAD anomaly screening, K-means, STL and Decision Tree/Random Forest/XGBoost.
3. Time-Series Forecasting & Model Comparison — ARIMA/SARIMA/Prophet, common chronological backtest, MAE/RMSE/MAPE and separate future horizon.

The dashboard has been simplified to four workspaces: Overview; Data Warehouse & ETL; Disease Mining & ML; Forecasting & Comparison. Separate duplicate screens for Disease Explorer, Data Quality, Data Sources, ML Laboratory and Model Comparison have been removed/merged. The visual role selector has also been removed; it was never authentication.

## Current Supabase snapshot

- Disease-case fact rows: 31; date range Jan 2023–Oct 2025.
- Observed months: 31, with Oct–Dec 2023 absent.
- Hospital-admission fact rows: 0.
- Model runs: 0.
- Forecast points: 0.
- Persisted mining results at the last inspected snapshot: 2 (trend analysis and anomaly screening).
- ETL log query at the time of audit returned no rows; the live credentialed pipeline has not yet been proven end-to-end.

The current malaria data is India-wide disease surveillance data, not hospital admissions or a real-time facility feed. Do not use disease cases as a proxy for inpatient admissions.

## PPT correction

Slide 11 explicitly labels its six model metrics and charts as illustrative/randomly generated demo values. These are not research results and must not be copied into the dashboard, report or conclusion. Only metrics produced from actual model predictions on a common held-out test period can be reported.

Slide 12's claim that both disease and hospital-admission forecasting are achieved is not supported by the present dataset. The report must distinguish completed disease trend mining from the currently unavailable admission-forecasting target.

## Changes in this implementation

- Reworked the model engine to provide separate historical rolling one-step backtesting and six-month future forecasts.
- Future predictions are stored with null actual values and are separated in the dashboard from historical test predictions.
- Prediction bounds are persisted only where the forecasting model supplies them; tree-based models do not claim calibrated intervals.
- Changed the model eligibility rule to 22 consecutive monthly observations in the longest uninterrupted source segment. This is a project protocol, not a universal statistical law; missing months remain missing.
- Added deterministic eligibility tests for short/gapped series and forecast-horizon validation.
- Added model-run natural-key uniqueness to support idempotent experiment upserts without deleting prior results.
- Updated the scheduled ETL dependency list to include XGBoost, Statsmodels and Prophet.
- Simplified the UI to four workspaces aligned with the PPT modules.
- Updated README and methodology to document the actual target, data gaps, holdout method, future horizon and research limitations.

## Remaining external dependencies / release gates

1. The disease series must contain an uninterrupted segment of at least 22 exact, source-verified NCVBDC monthly observations. The comparison pipeline now automatically selects the longest valid segment; the 2023 Q4 gap is not filled or concealed.
2. A verified monthly HMIS M14 inpatient-admissions series must be obtained and ingested separately. Do not substitute Family Planning, Maternal Health, Immunization or disease-case counts.
3. Configure and verify GitHub Actions secrets `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`, then manually run the scheduled ETL workflow and confirm an `etl_logs` success row.
4. Run the model workflow after an eligible target exists; inspect persisted model runs, same-date backtests and future forecasts.
5. Complete manual browser testing on desktop/mobile, including refresh, empty states, source links and Realtime updates.

## CI, deployment and database migration

- The model experiment unique constraint was applied directly to the connected Supabase database; its idempotent migration is committed at `supabase/migrations/202612070001_model_runs_idempotency.sql`.
- The repository CI workflow runs TypeScript typecheck/build and Python tests.
- GitHub Pages is deployed from the main branch.
- The public app remains a public aggregate-data research demo, not authenticated multi-user software.

## Release decision

**The project architecture, implementation and deployment are being brought into alignment with the B.Tech DWDM capstone. It is not yet an end-to-end validated forecasting system.** Disease trend mining is supported by current data; model comparison and future forecasts are correctly gated until source completeness is achieved; hospital-admission forecasting requires its own verified M14 dataset. This limitation must be stated clearly in the final report and viva.

## Premium product presentation and operational automation — 7 December 2026

- The Overview now explicitly presents the four PPT problem areas (fragmented data, hidden patterns, uncertain demand, and lack of fair model selection) beside the implementation flow (integrate, discover, evaluate, forecast).
- The hero visual uses a purposeful animated data-intelligence motif; the workflow steps and connectors communicate the ETL → warehouse → mining → model evaluation → forecast path. Motion respects prefers-reduced-motion.
- The generic “LIVE SYNC” label was renamed “WAREHOUSE SYNC” to avoid implying that monthly public-source data is a live patient feed.
- A new automation monitor reads the latest Supabase ETL log entries and displays run status/history.
- The monthly GitHub Actions job now discovers report links from the official NCVBDC MMIS index. It prefers exact national current-year rows and can combine CAT 1+2+3 archive totals only when all three reports parse and have identical monthly coverage. It skips malformed/incomplete archive groups rather than fabricating values.
- The parser infers exact month coverage from the current-year row, and tests cover dynamic report discovery and row-length inference.
- The scheduled output CSV is now `data/processed/india_malaria_monthly_ncvbdc.csv`.

## Remaining release gates

- The automatic MMIS workflow must execute successfully with the repository secrets and the resulting source coverage must be inspected; code and CI passing do not prove the government portal's current HTML/PDF layouts will parse on the live run.
- The 2023 Oct–Dec gap may remain. If so, monthly model comparison must remain gated until a valid contiguous series meets the project's 22-month uninterrupted-series evaluation threshold.
- The hospital-admissions target remains blocked until a verifiable M14 monthly inpatient-admissions export is obtained. Do not use a different HMIS indicator as a proxy.
- CI success proves frontend typecheck/build and unit tests only. It does not prove Supabase writes, scheduled ETL credentials, admission ingestion, or a real forecast experiment.


## Forecasting readiness correction — 7 December 2026

- Model comparison and future forecast training now select the longest uninterrupted monthly segment from the exact source series. Missing months are not imputed.
- The comparison threshold is 22 consecutive monthly observations. The chronological holdout reserves approximately 25% of the series for testing, with a minimum 18-month training window.
- The scheduled workflow invokes the model comparison for every available target on each ETL run. If a target has no 22-month segment, the script writes an explicit `insufficient_data` evaluation report and returns successfully so source ingestion and mining are not marked failed.
- The dashboard no longer uses the word `BLOCKED`; it displays `READY` or `BUILDING` based on the longest observed consecutive monthly run.
- These code changes do not themselves create experimental results. A live Actions ETL run with the configured Supabase secrets must still verify source extraction, database persistence, model metrics and forecast rows.


## Preliminary-data evaluation policy — 7 December 2026

- The minimum for an exploratory six-model monthly comparison and six-month forecast is now 22 consecutive observed months.
- At 22 months, the 75/25 chronological split provides 18 initial training months and 4 holdout months. This is a minimum viable demonstration, not a strong basis for claiming a generally superior model; lag-based ML training has few rows.
- 36 consecutive months are recommended for a more stable model comparison. The dashboard displays both the minimum and the additional number of consecutive months needed.
- Current verified disease coverage inspected on 7 December 2026: 32 observed month rows, longest uninterrupted segment 22 months. Therefore, the system already meets the 22-month preliminary minimum; the next goal is 36 consecutive months to reach the 22-month minimum. Months across gaps are not combined or invented.
- Hospital admission forecasting remains separate and requires a verified HMIS M14 monthly inpatient-admissions series.
