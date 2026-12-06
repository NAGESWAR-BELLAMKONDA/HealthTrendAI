# HealthTrend AI

> **Live application:** https://nageswar-bellamkonda.github.io/HealthTrendAI/

**Comparative Analysis of Machine Learning and Time-Series Models for Disease Trend Mining and Hospital Admission Forecasting**

B.Tech capstone for **Data Warehousing and Data Mining (DWDM)**.

## Research problem

Healthcare disease and hospital-service data are fragmented across sources and formats. This project builds a traceable analytical warehouse and uses data mining plus ML/time-series methods to identify disease patterns and forecast eligible demand series.

## Four application workspaces

1. **Overview** — verified warehouse indicators, data freshness, disease trend and readiness.
2. **Data Warehouse & ETL** — source provenance, cleaning, validation, missing-period audit and star-schema fact/dimension tables.
3. **Disease Mining & ML** — trend analysis, MAD anomaly screening, K-means pattern grouping, STL seasonal decomposition, Decision Tree, Random Forest and XGBoost.
4. **Forecasting & Comparison** — ARIMA, SARIMA and Prophet, shared chronological backtesting, MAE/RMSE/MAPE, and separate future forecast horizons.

The four workspaces map to the three academic modules in the PPT: Module 1 (warehouse/ETL), Module 2 (disease mining/ML), and Module 3 (forecasting/comparison). No unrelated account/role demo pages are part of the final interface.

## Current verified data state

- The scheduled pipeline discovers the latest country reports and historical CAT 1/2/3 archives from the official NCVBDC MMIS index. For archive years, it sums category totals only when all three exact reports parse and cover identical months.
- Source coverage and gaps are computed from the downloaded reports on each run; missing months are never interpolated or replaced with chart estimates.
- Hospital-admission fact rows: **0**. A verified monthly HMIS M14 inpatient-admissions series has not yet been ingested; admission forecasting needs at least 22 consecutive monthly M14 observations (36 recommended).
- Current disease benchmark: **6 completed models**, **24 backtest points** (four test months per model), and **36 six-month projection points** persisted in Supabase.
- The eligible continuous disease segment ends in **October 2025**. The stored projection spans November 2025–April 2026, so it is data-relative rather than a current December 2026 outlook.
- The 22-month minimum is a preliminary small-data demonstration threshold. Use the 36-month recommendation for a more stable comparison; the current four-month holdout is too small for strong general claims.
- The original PPT slide 11 metrics are explicitly illustrative/random, not experimental findings; they are not used.

## Model eligibility and evaluation

The six-model monthly comparison requires at least **22 consecutive monthly observations** in one uninterrupted segment. The pipeline automatically selects the longest exact contiguous segment from the source data, so a historical reporting gap does not discard valid periods on either side and no missing month is invented. The 22-month threshold is a preliminary small-data minimum: it leaves 18 initial training months and 4 holdout months under the current chronological split. Because lag-based ML has few training rows at this minimum, interpret scores cautiously; 36 consecutive months are recommended for a more stable comparison. All eligible models use the same chronological holdout and rolling one-step-ahead information set. MAE, RMSE and MAPE are computed from the same test dates. If the longest segment is shorter, the workflow records the precise readiness reason and continues the rest of ETL/mining rather than failing.

After eligible evaluation, the pipeline also fits models to the complete series and stores a **six-month future horizon** separately from historical backtest predictions. Future records have no actual value. ARIMA/SARIMA/Prophet intervals are stored where supplied; tree models do not claim calibrated intervals.

## Data sources and limitations

- Disease trend source: NCVBDC official MMIS reports. See [data-source audit](docs/DATA_SOURCES.md).
- Hospital admission target: HMIS M14 monthly inpatient admissions. A valid long-span downloadable series is still required. Do not substitute unrelated maternal-health, family-planning or immunization indicators.
- This is a monthly public-data research pipeline, not a live patient feed or clinical decision-support system.

## Local development

```bash
npm install
npm run dev
```

## Backend tests and analytics

```bash
cd backend
python -m pip install -r requirements-ci.txt
PYTHONPATH=. pytest -q
PYTHONPATH=. python scripts/run_data_mining.py --csv ../data/processed/india_malaria_monthly_ncvbdc.csv
```

For trusted server-side ingestion and model execution, install `requirements.txt` and set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` only in the execution environment. Configure them as GitHub Actions repository secrets before manually running the monthly pipeline or after an analytics-code update to main. Never expose the service-role key to the browser.

## Deployment

GitHub Pages deploys through `.github/workflows/deploy-pages.yml`. CI runs frontend typecheck/build and Python tests. The scheduled ETL workflow discovers and refreshes official NCVBDC MMIS reports monthly after publication. It also runs automatically when backend analytics code, its workflow definition, or supplied HMIS raw inputs change on `main`; manual `workflow_dispatch` remains available. Each execution logs its status in Supabase and exposes run history in the dashboard; this is not second-by-second real-time.
