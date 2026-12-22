# 1. Modular monolith with an API and a worker

Status: accepted, 2026-12-22

## Context

Certificate checks call an LLM and wait for people, so they cannot run inside a web request. The project has one developer and must be easy to read and run.

## Decision

One backend codebase with two entry points: an API that validates requests and enqueues work, and a worker that runs it. Code is layered as domain, application, workflow, infrastructure and entry points, with dependencies pointing inward. import-linter enforces the direction in CI.

Backend code is synchronous. The worker handles few jobs at a time, and async Postgres access adds event-loop problems on Windows.

## Alternatives

- **Microservices:** network failures and deployments to manage, with no scaling need to justify them.
- **FastAPI background tasks:** simpler, but work is lost when the process stops.

## Consequences

- API and worker can share a container or run separately without code changes.
- Synchronous request handlers use threads, which limits concurrent live streams per API process.
