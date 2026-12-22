# 8. Use cases contain their own SQL

Status: accepted, 2026-12-22

## Context

Interfaces exist only for the LLM, email and storage. The `application` layer may not import `infrastructure`, so it cannot call repositories that live there.

## Decision

Use cases in `application` run their SQL directly on a psycopg connection that the caller passes in. `infrastructure` provides the connection pool and the transaction that sets the organization. The caller opens and commits that transaction, so a use case can be combined with others in one transaction.

The `domain` layer still has no database code.

## Alternatives

- **Repository interfaces in `application`, implemented in `infrastructure`:** the usual pattern, but each interface would have one implementation and one caller. Tests use real Postgres, so they need no fakes.
- **An ORM:** hides the locking and `SKIP LOCKED` queries that the queue depends on.

## Consequences

- A use case can be read from top to bottom in one place.
- Moving away from Postgres would mean rewriting use cases. We do not expect to.
- A query used by several use cases gets its own function, as in `application/jobs.py`.
