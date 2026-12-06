# Authentication and access model

## Current application mode: public aggregate-data demo

The deployed GitHub Pages application opens directly into the analytics workspace. It does not currently implement sign-up, sign-in, password reset, or an authenticated User Access screen. The Admin, Data Analyst, Researcher and Viewer selector is a **visual demonstration only**; it changes the interface label/navigation view and is not an authorization mechanism.

The Supabase database contains profile and role tables for a possible future authenticated edition. Those tables have RLS enabled. They do not turn the current no-login frontend into an authenticated application.

## Current database access boundary

- Public browser access is read-only for aggregate research tables used by the dashboard.
- Row-level security is enabled on the exposed public tables.
- Browser users do not receive insert, update or delete privileges on the warehouse, mining or model tables.
- ETL write access is performed by a server-side GitHub Actions job using the Supabase service-role key stored as a repository secret.
- Never put the service-role key, SMTP credentials or personal access tokens in Vite variables, frontend code or repository files.
- Do not place patient-level or private health information in this public research application.

## If authenticated accounts are added in a future release

1. Implement and test Supabase Auth screens and session handling in the frontend.
2. Configure email confirmation, password reset and custom SMTP in Supabase.
3. Set the Site URL and allow-listed redirect URLs to the exact GitHub Pages URL.
4. Keep new accounts on the least-privilege viewer role.
5. Provision the intended administrator only after verifying the owner's account identity.
6. Test RLS separately for viewer, researcher, analyst and admin accounts; do not rely on hiding navigation items.
7. Enable leaked-password protection in Supabase Auth before enabling password-based accounts.

Until those steps are implemented and tested, describe the deployed app as a public aggregate-data research demo, not a protected multi-user workspace.
