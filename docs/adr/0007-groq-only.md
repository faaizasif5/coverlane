# 7. Groq as the only LLM provider

Status: accepted, 2026-12-22

## Context

We need structured extraction and email drafting at no cost, and certificates contain business and personal data. Terms below were checked on 2026-12-22.

## Decision

Use Groq for the app and the evals, behind one LLM interface. Groq [does not retain inference data by default](https://console.groq.com/docs/your-data), but may log it for up to 30 days to investigate errors or abuse. Its Zero Data Retention setting stops that and must be turned on. Also, its services agreement bars training on it without permission. Some of its models support strict JSON schemas.

## Alternatives

- **Gemini's free tier:** [its terms](https://aistudio.google.com/docs/terms) allow submitted content to improve Google products, allow human review, and require the paid tier for apps offered to users in the EEA, UK or Switzerland.
- **OpenRouter:** its [free models](https://openrouter.ai/docs/faq) allow 50 requests a day without buying credit, and `gpt-oss-120b` is not one of them. Its paid models are cheap, so it is the first option if we outgrow Groq's free limits.
- **Gemini as a fallback or for evals only:** a second set of prompts to maintain, and evals would measure a model the app does not use.

## Consequences

- There is no live fallback. Cached sample results keep the demo working when the quota runs out, and uploads wait.
- The published limits are low, and evals share them with the app. ADR 9 has the measured use.
- The interface has one real adapter and one fake for tests.
