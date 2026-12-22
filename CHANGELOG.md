# Changelog

Notable changes to Coverlane, one entry per finished phase.

## v0.1.0 - 2026-12-22

Foundation. The app starts locally but has no product features yet.

### Added

- Specification, delivery plan and seven architecture decision records
- API with validated settings, structured JSON logs and a health check that covers the database
- Web app shell with a single brand config and API types generated from the OpenAPI schema
- `pnpm dev` to start Postgres, the API and the web app, and `pnpm check` to run the checks
- CI for the backend, frontend, API types, secrets and dependency licenses
- Git hooks that block commits and pushes to `main` and `dev`
- Claude Code project rules, reviewer, permissions, check hooks and release steps
