# 5. Outbox and idempotency key for email

Status: accepted, 2026-12-22

## Context

The app can crash after an email is sent but before that is saved. On retry it cannot tell whether the send happened.

## Decision

Approval applies to one exact draft version, and a run has at most one approval. After approval, one node writes an outbox row with an idempotency key unique to that approval. A separate node sends it with the key and then marks it sent.

A draft includes the recipient's address, so a person approves the text and the address together. Later changes to the vendor do not redirect an approved email.

No database transaction is open while the email is being sent, so a slow provider does not hold the job's lock.

The fake inbox acts as an external provider. It commits in its own transaction and has a unique constraint on the key. A repeated key returns the original message instead of creating another.

## What a real provider must support

- It accepts an idempotency key and enforces it atomically.
- It remembers keys for longer than our longest retry window.
- A repeat with the same key returns the original result.

Without these, a retry after an unknown result can either send twice or not at all. Even with them, the guarantee covers the provider accepting the message once, not delivery to the recipient.

## Alternatives

- **Mark as sent before sending:** a crash in between loses the email.
- **Write the inbox message and outbox status in one transaction:** hides the problem, because no real provider shares our database.

## Consequences

- Retrying a send is always safe within the provider's key window.
- If sending keeps failing, the job stops after five attempts and the run is marked failed. A failed run does not prove the email was not sent: the provider may have accepted it just before the last failure. A retry must therefore reuse the same outbox row and key. Phase 3 adds one.
- Recovery tests must kill the worker between the send and the save.
