# Changelog

Notable changes to Coverlane, one entry per release.

## v0.1.0 - unreleased

Foundation and reliable core. There is no user interface for checks yet.

### Added

- Specification, delivery plan and architecture decision records
- API with validated settings, structured JSON logs and a health check that covers the database
- Web app shell with a single brand config and API types generated from the OpenAPI schema
- `pnpm dev` to start Postgres, the API, the worker and the web app, and `pnpm check` to run the checks
- CI for the backend, frontend, API types, secrets and dependency licenses
- Tenant tables with row-level security, restricted roles for the API and worker, and isolation tests
- Job queue in Postgres with leases, retries and recovery after a worker is killed
- Check workflow that evaluates a sample rule, drafts an email, pauses for approval and resumes after a crash
- Git hooks that block commits and pushes to `main` and `dev`
- Claude Code project rules, reviewer, permissions, check hooks and release steps
