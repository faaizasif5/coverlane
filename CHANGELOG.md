# Changelog

Notable changes to Coverlane, one entry per release.

## v0.2.0 - 2026-12-23

Certificate checks with a real LLM. There is still no user interface for them, and no result is final until a person confirms it.

### Added

- 29 synthetic certificates with known answers, ten of them held out from tuning
- Extraction of 24 fields with `openai/gpt-oss-120b` on Groq, each with the page and place it came from
- Code that accepts a value only if the document's own words confirm it, and otherwise marks the field unclear
- A pause until a person confirms or corrects the fields of every certificate
- PDFs read in a separate process with time and memory limits
- Requirements per organization and all eight rules, decided by code and never by the LLM
- Emails worded by the LLM and checked by code, with fixed wording if there is no usable draft
- `pnpm eval`, which measures extraction per field and how many emails pass the checks ([results](docs/evals.md))
- A script that compares paid models with the current one
- Recorded LLM replies, so tests and CI never call a live LLM

### Changed

- The sample rule is replaced by the eight rules, and `needs_review` is no longer an outcome

## v0.1.0 - 2026-12-22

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
- Approved emails sent through an outbox to a fake inbox, exactly once even if the worker is killed between sending and saving
- Checks of corrected certificates linked to the earlier check
- Git hooks that block commits and pushes to `main` and `dev`
- Claude Code project rules, reviewer, permissions, check hooks and release steps
