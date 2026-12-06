# Research methodology

## Problem and academic scope

The project addresses fragmented public-health datasets, difficult disease-pattern discovery, unreliable admission-demand planning and the need to compare forecasting approaches empirically. It is structured as three DWDM modules:

1. Data warehousing and preprocessing.
2. Disease trend mining and machine-learning analysis.
3. Time-series forecasting and comparative performance evaluation.

## Targets and source limitations

The currently loaded target is India national monthly malaria-positive cases from NCVBDC MMIS. It is not hospital admissions. The hospital-admission target is a separate fact table and remains unavailable until a verified monthly HMIS M14 inpatient-admissions dataset is ingested. Disease cases must never be used as a proxy for admissions.

The scheduled ingestion now discovers national country reports and archived category reports from the official NCVBDC MMIS index. Where only category reports are published, it aggregates the three mutually exclusive categories only after verifying that all three exact monthly rows are available for the same months. The actual observation count and any gaps are determined by the successful source extraction on each run. No chart-read approximations or interpolated values are included.

## Data warehouse and ETL

The star schema has separate disease-case and hospital-admission fact tables with conformed date, location, disease and dataset-source dimensions. ETL records source provenance, standardizes monthly dates and numeric counts, validates non-negative values, rejects duplicate natural keys and preserves missing observations. Warehouse writes use server-side credentials; browser access is read-only.

## Descriptive data mining

- Trend analysis: ordinary least-squares slope on actual month indices and descriptive statistics.
- Anomaly screening: median absolute deviation robust z-score (threshold 3.5); small/zero-MAD series are labelled insufficient rather than forced.
- Pattern mining: K-means (k=3) using standardized count level and month-of-year sine/cosine features when at least 12 observations and three distinct values exist.
- Seasonal decomposition: robust STL with a 12-month period only when at least 24 contiguous monthly observations exist.

These are aggregate exploratory analyses, not causal or clinical conclusions.

## Supervised ML and time-series models

Machine learning: Decision Tree, Random Forest and XGBoost using lags 1, 2, 3, 6 and 12, trailing rolling means and calendar seasonality features.

Time-series: ARIMA, SARIMA and Prophet.

For this project, six-model monthly comparison uses a minimum of 22 consecutive monthly observations (a preliminary small-data threshold) in one uninterrupted segment. This is an exploratory minimum: the 75/25 chronological split leaves 18 months for initial training and 4 months for holdout evaluation. At this minimum, lag-based ML models have only a small number of training rows, so scores must be labelled preliminary and interpreted cautiously. A 36-month uninterrupted series is recommended for a more stable comparison. The pipeline selects the longest uninterrupted segment from exact source observations. A gap splits the series into independent segments; observations are never interpolated or relabelled to fill missing months. This is a practical minimum, not a universal statistical rule.

All eligible models use the same chronological holdout and rolling one-step-ahead evaluation: the preceding actual observation is assumed to become available at each next forecast origin. This is not a fixed-origin multi-month evaluation. MAE, RMSE and MAPE are calculated on the same test dates. MAPE excludes zero actual denominators and is null when all actuals are zero.

After backtesting, models are refitted on the full eligible series to produce a separate six-month future horizon. Future rows have no actual values. Prediction intervals are stored only where the model provides them; tree-model uncertainty is not presented as a calibrated interval.

## Model selection

The lowest error alone does not automatically establish the best operational model. Compare MAE/RMSE/MAPE, stability across test dates, interval availability, model complexity and data limitations. Do not select a winner until actual experiments have completed.

## Research integrity and safety

The original PPT slide 11 labels its numbers as randomly generated illustrative demo results. They are not empirical findings and must not appear as model results. This project uses aggregate public data only; it is not a diagnosis tool or clinical decision-support system.


## Automated source refresh

The GitHub Actions pipeline runs monthly, discovers current official MMIS PDF links from the NCVBDC index, extracts exact current-year monthly positive/TPC rows, validates them, upserts the source and warehouse facts, runs descriptive mining, and selects the longest uninterrupted monthly segment and runs the six-model comparison once that segment reaches 22 observations; if not, it records the exact shortfall and continues the successful ETL/mining stages. Every execution is written to the ETL log table and displayed in the dashboard. This is a monthly publication-driven refresh, not live patient monitoring. Hospital admissions remain a separate target and require an exact HMIS M14 source export.
