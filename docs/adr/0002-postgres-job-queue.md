# 2. Job queue in Postgres

Status: accepted, 2026-12-22

## Context

Runs must survive crashes and restarts. Creating a run and queueing its work must succeed or fail together.

## Decision

Store jobs in a Postgres table. A worker claims one with `FOR UPDATE SKIP LOCKED`, takes a time-limited lease and renews it while working. If the worker dies, the lease expires and another worker claims the job. Each claim gets a new token, and only the current token can complete the job. Every domain write made by a workflow step checks the token in the same transaction.

A run has at most one active job. A person's approval or correction is saved in the same transaction as the job that resumes the run.

## Alternatives

- **Redis with Celery or RQ:** another service to host, and a run could be saved without its job.
- **A Postgres queue library:** viable, but the queue is small and its recovery behavior is central to this project, so it should be readable here.

## Consequences

- Delivery is at least once, so every job handler must be safe to repeat.
- A crashed job waits for its lease to expire before it resumes.
- A stale worker may repeat an LLM call, but cannot change domain data, complete the job or create a second email ([ADR 5](0005-email-outbox.md)).
