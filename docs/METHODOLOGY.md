# Research methodology

## Problem and academic scope

The project addresses fragmented public-health datasets, difficult disease-pattern discovery, unreliable admission-demand planning and the need to compare forecasting approaches empirically. It is structured as three DWDM modules:

1. Data warehousing and preprocessing.
2. Disease trend mining and machine-learning analysis.
3. Time-series forecasting and comparative performance evaluation.

## Targets and source limitations

The currently loaded target is India national monthly malaria-positive cases from NCVBDC MMIS. It is not hospital admissions. The hospital-admission target is a separate fact table and remains unavailable until a verified monthly HMIS M14 inpatient-admissions dataset is ingested. Disease cases must never be used as a proxy for admissions.

The committed malaria series has 31 exact monthly observations (Jan–Sep 2023, Jan–Dec 2024, Jan–Oct 2025) and a three-month gap (Oct–Dec 2023). No chart-read approximations or interpolated values are included.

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

For this project, six-model seasonal comparison requires at least 60 continuous monthly observations (five seasonal cycles). This is a conservative project protocol, not a universal mathematical rule. Missing months are never silently interpolated.

All eligible models use the same chronological holdout and rolling one-step-ahead evaluation: the preceding actual observation is assumed to become available at each next forecast origin. This is not a fixed-origin multi-month evaluation. MAE, RMSE and MAPE are calculated on the same test dates. MAPE excludes zero actual denominators and is null when all actuals are zero.

After backtesting, models are refitted on the full eligible series to produce a separate six-month future horizon. Future rows have no actual values. Prediction intervals are stored only where the model provides them; tree-model uncertainty is not presented as a calibrated interval.

## Model selection

The lowest error alone does not automatically establish the best operational model. Compare MAE/RMSE/MAPE, stability across test dates, interval availability, model complexity and data limitations. Do not select a winner until actual experiments have completed.

## Research integrity and safety

The original PPT slide 11 labels its numbers as randomly generated illustrative demo results. They are not empirical findings and must not appear as model results. This project uses aggregate public data only; it is not a diagnosis tool or clinical decision-support system.
