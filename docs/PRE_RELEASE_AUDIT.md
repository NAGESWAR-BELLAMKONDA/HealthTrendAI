# HealthTrend AI — deployment and release audit

Audit date: 7 December 2026  
Repository: https://github.com/NAGESWAR-BELLAMKONDA/HealthTrendAI  
Live application: https://nageswar-bellamkonda.github.io/HealthTrendAI/

## Verified in this release

- Added a Data Quality & Preprocessing page that profiles the live warehouse records for source-aware duplicate keys, missing required fields, invalid counts, estimated rows and missing monthly periods by disease/location series.
- Added observed monthly trend visualization and persisted trend/anomaly/clustering/decomposition result summaries to Data Mining Studio.
- Updated the browser data refresh to handle missing optional dimension joins without dropping fact rows and to report request failures while always clearing the loading state.
- Corrected the mining persistence script to use the database's idempotent natural-key upsert rather than delete-then-insert.
- Added a Supabase ETL lifecycle logger and GitHub Actions steps to record pipeline start, success and failure in `etl_logs`.
- Clarified that the deployed app is a public aggregate-data research demo. Its Admin/Analyst/Researcher/Viewer selector is a visual role preview, not authentication or access control.
- Updated authentication and deployment documentation to describe the actual no-login/public-read access model.
- GitHub Actions CI passed for commit `4f0672bf1011f156ed577a8c556cd1ae19395326`: frontend typecheck, production build and Python tests.
- GitHub Pages deployment completed successfully for the same commit.

## Verified data state

| Measure | Verified value |
|---|---:|
| Disease-case fact rows | 31 |
| Distinct observed months | 31 |
| Date range | Jan 2023–Oct 2025 |
| Duplicate source-aware fact keys | 0 |
| Estimated disease rows | 0 |
| Hospital-admission fact rows | 0 |
| Persisted model runs | 0 |
| Persisted forecast/backtest points | 0 |
| Persisted descriptive mining results | 2 (trend and anomaly) |

The malaria series has a gap in October–December 2023. It is national monthly malaria-positive surveillance data, not hospital-admissions data, district-level data or a live hospital feed. The existing six-model comparison requires at least 36 contiguous monthly observations and therefore remains correctly blocked. No missing observations or model scores are fabricated.

The mining implementation supports trend analysis, robust MAD anomaly screening, K-means pattern clustering and STL seasonal decomposition. The current database has only two persisted mining outputs; the cluster/decomposition outputs need a successful ETL run to refresh and persist their eligible/insufficient-data statuses.

## Database access and security

- RLS is enabled on all inspected exposed public tables.
- Aggregate research tables currently have public read policies and anonymous SELECT privileges by design, so the no-login public dashboard can load.
- Browser write privileges on warehouse, mining, model and forecast tables are not granted to anonymous users.
- ETL write operations are intended to use the Supabase service-role key only in GitHub Actions secrets. Never expose it to Vite or browser code.
- Supabase Security Advisor reports one warning: leaked-password protection is disabled. The current frontend does not expose password sign-in, but enable this before introducing authenticated password accounts.
- The profile and role tables exist in Supabase, but the current frontend does not provide sign-up, sign-in, password reset or authenticated user management. The visual role selector is not a security boundary.
- Use aggregate public data only. Do not put patient-identifiable or private health information in this public research application.

## Operational release gates still requiring owner action or external data

1. Confirm the GitHub Actions repository secrets `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are configured. Secret values cannot be inspected through repository content.
2. Manually run **HealthTrend AI — Scheduled Data Pipeline** from GitHub Actions and verify the matching `etl_logs` row reaches `succeeded`. The new lifecycle logging code has passed CI/build, but a live credentialed ETL execution has not yet been verified.
3. The current ingestion script downloads a fixed, validated set of official MMIS reports ending October 2025. It does not automatically discover every newly published report. The September 2026 report's available chart-read values are approximate and are intentionally excluded from exact-value training data.
4. Obtain a verified monthly HMIS M14 inpatient-admissions dataset before claiming that hospital-admissions forecasting is operational. The admissions fact table is empty.
5. If authenticated accounts are desired later, implement the actual Supabase Auth UI/session flow, configure custom SMTP and redirects, enable leaked-password protection, and test RLS with separate real accounts. Do not treat the current demo role selector as account-based authorization.
6. Complete a manual browser smoke test on desktop and mobile (navigation, refresh, empty/error states, Realtime updates and responsive charts).

## CI and deployment

- CI workflow: https://github.com/NAGESWAR-BELLAMKONDA/HealthTrendAI/actions/runs/47689053486
- Pages deployment: https://github.com/NAGESWAR-BELLAMKONDA/HealthTrendAI/actions/runs/47689053478
- Both workflows completed successfully for commit `4f0672bf1011f156ed577a8c556cd1ae19395326`.

## Release decision

**The public demo is built, CI-tested and deployed. It is not yet an unconditional production operations handover.** The live credentialed ETL run, secret configuration, current source refresh and verified hospital-admissions dataset remain outstanding. Describe this as an aggregate public-health data warehouse, mining and model-evaluation capstone—not a clinical decision-support system.
