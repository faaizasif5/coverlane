# 11. Stay with Groq after an unfinished trial of paid models

Status: accepted, 2026-12-23

## Context

`gpt-oss-120b` on Groq missed our pass mark (ADR 9), and its free limit is about 59 certificates a day. We planned to test whether a cheap paid model reads certificates clearly better. The rule below was written before any of them was called.

| Model | Host | Dollars per million tokens, in / out |
|---|---|---|
| `openai/gpt-oss-120b` (baseline) | Groq | 0.33 / 0.71 |
| `openai/gpt-6-luna` | OpenAI | 0.10 / 0.50 |
| `anthropic/claude-haiku-5.5` | Google Vertex | 0.10 / 0.50 |
| `deepseek/deepseek-v4.1-flash-1214` | Fireworks | 0.15 / 0.60 |

- Each model is fixed to one host that OpenRouter lists as keeping no data and as supporting our JSON format (checked 2026-12-23).
- Each reads 29 synthetic certificates three times. Ten of them are new, in two new layouts, and nothing was tuned on them.
- The prompt, checks and scoring are the ones the app uses, with low reasoning effort. Temperature 0 is sent only to the hosts that accept it, which are those of `gpt-oss-120b` and DeepSeek.
- The trial may spend at most $1. It is a one-time exception to the $0 budget and, for evals only, to ADR 7.

## Decision rule

A model is worth switching to only if it does both:

1. accepts no wrong value in any of its three runs
2. gets at least 5 percentage points more fields correct than the baseline on the new certificates, averaged over the runs

The rule needs three full runs from both models. If a request fails for a reason that is not the model's, such as an outage, there is no verdict until the run is repeated. A reply that breaks our format counts against the model.

If several qualify, the most accurate wins, then the cheapest. If none does, we stay with Groq.

Whatever the result, a person still confirms every certificate, and switching needs a change to the $0 budget in the spec.

## Outcome

**The trial did not finish, so it says nothing about which model is better.** The OpenRouter account had no credits. It refused most requests with HTTP 402 after about $0.11 of use, and most certificates were never read. We publish no scores from it.

We stay with `gpt-oss-120b` on Groq (ADRs 7 and 9) and buy no credits.

## Consequences

- The free limit of about 59 certificates a day stays.
- The trial script, its $1 stop and the ten new certificates stay in `backend/evals`. Running it again needs a new decision to spend money.
- No model has read the new certificates in a complete run, so they can still serve as a fair test. Do not tune the prompt on them.
- Writing them showed a limit of our checks: a name or policy number directly before a comma or period keeps that mark in its value. The new certificates avoid this. A person sees the value when confirming it.
