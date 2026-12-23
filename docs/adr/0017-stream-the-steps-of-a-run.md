# 17. Stream the steps of a run as whole snapshots

Status: accepted, 2026-12-23

## Context

The run page shows what a check is doing while it happens. The worker, which does the work, is a separate process from the API, which the page talks to. The API has five database connections and is synchronous (ADR 1). Vercel's free plan ends every request after five minutes.

## Decision

- The API sends server-sent events, using FastAPI's own support for them.
- It reads the run's steps from `audit_events` about once a second, and sends all of them whenever something changed. A page that reconnects gets the current state, so it cannot miss or repeat a step. Each read is one database snapshot, so the status always matches the steps.
- Access is checked before the stream starts, while an error can still be answered with its own status.
- No database connection is held between two reads. A stream ends after four minutes, and the browser connects again.
- At most ten streams run at once, because each one uses a thread. Beyond that, the page refreshes every few seconds instead. It also does so if a stream cannot be opened for another reason.
- The page closes its stream while its tab is hidden and when the check has finished.
- The stream passes through the Next.js server, like every other request (ADR 14).
- A step holds an action, a time and "you", "another person" or "Coverlane". It never holds a user ID or anything from the certificate.

`audit_events` could only be written before. The API may now also read them. Neither role can change or delete them.

## Alternatives

- **Postgres `LISTEN` and `NOTIFY`:** no delay and fewer queries, but every stream would hold a connection, or the API would need a background listener.
- **Supabase Realtime:** the browser would talk to Supabase directly, which ADR 14 rules out.
- **Sending each step once, with an ID to continue from:** less data, but two transactions can commit in another order than their times suggest, and a step could then be skipped.
- **Only refreshing the page:** what the other pages do. It is simple, and stays as the fallback.

## Consequences

- A step appears up to about a second after it is saved.
- Ten open run pages cost about ten small queries a second.
