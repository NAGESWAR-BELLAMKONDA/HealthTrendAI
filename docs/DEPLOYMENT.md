# Deployment and production configuration

## Frontend: GitHub Pages through GitHub Actions
Repository: https://github.com/NAGESWAR-BELLAMKONDA/HealthTrendAI

The deployment workflow is `.github/workflows/deploy-pages.yml`. It builds the Vite frontend and publishes the `dist` artifact using the official Pages deployment actions. The public Supabase project URL and publishable key are supplied as Vite build-time variables; these are browser credentials designed to be public and are protected by database RLS.

One repository-owner action is still required:
1. Open **Settings → Pages** in the repository.
2. Under **Build and deployment**, select **GitHub Actions** as the source.
3. Save.
4. Open **Actions → Deploy HealthTrend AI to GitHub Pages → Run workflow** and run it on `main`.
5. Wait for the deployment environment URL to appear.

Expected Pages base URL (direct project deployment link):
`https://nageswar-bellamkonda.github.io/HealthTrendAI/`

This URL is now also listed at the top of the repository README so the project can be opened directly without navigating through the Actions workflow.

The Pages deployment cannot be enabled by the repository contents workflow; it is a repository setting controlled by the owner. A recent build succeeded but deployment returned HTTP 404 with GitHub's explicit message to enable Pages. Verify that Settings → Pages is saved with Source = GitHub Actions, then rerun the deployment workflow.

## Public no-login demo

The application opens directly into the aggregate analytics workspace. The role selector is a visual demonstration only; it is not authentication or authorization. The current frontend does not provide sign-up, sign-in, password reset or a User Access management screen.

Public browser access is read-only for aggregate research tables and is governed by RLS. Browser roles have no warehouse write privileges. The GitHub Actions ETL workflow uses the service-role key only on the runner to ingest approved public datasets and persist analysis outputs. Never add that key to Vite variables or frontend code.

The Supabase project also contains profile and role tables for a possible future authenticated edition. Their presence does not mean the current no-login app has authenticated user management. See [authentication and access model](AUTH_SETUP.md).

## GitHub Actions data-pipeline secrets
Open **Settings → Secrets and variables → Actions → New repository secret** and add:
- `SUPABASE_URL` = the Supabase project URL.
- `SUPABASE_SERVICE_ROLE_KEY` = the server-side service-role key from the intended Supabase project.

The service-role key bypasses RLS. It is used only by the scheduled GitHub Actions runner, never in Vite, browser code, repository files or public build artifacts. Never paste it into ChatGPT or commit it.

The workflow `.github/workflows/monthly-data-pipeline.yml` runs monthly and supports manual dispatch. It downloads the registered official MMIS PDFs, validates the monthly rows, upserts warehouse facts, and stores descriptive mining/anomaly/clustering results. It does not manufacture admissions records.

## Realtime and source cadence
Supabase Realtime pushes committed database changes to signed-in browsers. This makes the application database-synchronous; it does not make external government datasets live. The monthly ETL schedule revalidates and re-ingests the currently registered MMIS reports. It does not automatically ingest every newly published report: a new report must first be added to the validated source registry/parser, especially when the publisher changes the report layout or only publishes chart approximations.

## CI
`.github/workflows/ci.yml` checks TypeScript, builds the frontend and runs Python tests on each push/PR. CI runs TypeScript type-checking, a production frontend build and Python tests on each push/PR. Check the latest workflow run in the Actions tab before each release.
