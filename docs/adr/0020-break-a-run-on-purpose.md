# 20. Visitors can break a sample's run once, on purpose

Status: accepted, 2026-12-24

## Context

Recovery is the hardest part of this project, and nobody sees it when everything works. A visitor should be able to break a run and watch it recover within two minutes. One worker process serves everyone, so a fault must never reach another run.

## Decision

- The steps page of a sample's check has a "Break it" panel. It starts a **new** check of the expired sample with one of four faults: the PDF reader times out, the LLM's reply is cut short, the worker crashes, or an email is sent but its reply is lost. Two of them strike seconds after a check starts, so a fault is chosen before that.
- **A fault only makes a step fail.** Everything after it is the normal code: retries, leases, checkpoints and the idempotency key.
- **A fault happens once.** The worker saves that it happened, with an audit event, before the step fails. The next attempt then runs normally.
- **The crash is simulated.** The worker drops the run without completing, retrying or failing its job, as a killed process would. It only shortens the lease to 10 seconds, because the usual 60 are too long to watch. The page says so. Our tests kill real processes.
- **No fault waits.** A timeout is raised at once, so the worker is never held up.
- Only samples can have a fault. They count toward the daily limit on samples (ADR 19).
- `BREAK_IT_ENABLED` turns the panel on. It is off by default. Only the API checks it, and tells the page whether to show the panel.

## Alternatives

- **Break the run being watched:** more direct, but the faults while reading would almost always come too late.
- **Kill a real child process:** more convincing, but a second Python process with its own connections may not fit on a small free host.
- **A scripted animation:** would prove nothing.

## Consequences

- Faults are code that runs in production. They sit in two small modules, and the database decides whether one happens.
- Every step that can break asks the database once more, also for normal runs.
