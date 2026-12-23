# Eval results

Run them with `pnpm eval`. **All certificates are our own synthetic ones in simple layouts, so these numbers do not show accuracy on real certificates.**

## 2026-12-23, `openai/gpt-oss-120b` on Groq

One run over 29 certificates with 24 fields each. Ten certificates were held out: no prompt or check was tuned on them. ([Full results](../backend/evals/results/eval-2026-12-23T065857Z-gpt-oss-120b.json))

| Result | All (696 fields) | Held out (240 fields) |
|---|---|---|
| Correct value, or correctly not stated | 631 (90.7%) | 235 (97.9%) |
| Contradiction correctly left to a person | 11 | 4 |
| Left to a person without need | 46 | 1 |
| Reported missing, but stated | 8 | 0 |
| Wrong value accepted | 0 | 0 |

- **By field:** 86% to 100% were handled correctly. Insurers were lowest, at 86%.
- **The held-out certificates are not harder.** They did better than the ones we tuned on, so this says little about difficult layouts.
- **Two of the 29 certificates account for 34 of the 54 mistakes.** On `injected_instructions`, the model skipped every policy. `other_details` has dates and amounts that belong to no policy.
- **Emails:** all 27 drafts passed the checks, 10 of them for held-out certificates. This does not mean that they read well or are right in every way. In a separate run of two checks through the worker, one draft failed the check on which policies it names, so the fixed wording was used.

This run meets the pass mark in [ADR 9](adr/0009-person-confirms-extraction.md): no wrong value accepted and at least 90% correct without a person. It is one run on simple layouts, so a person still confirms every certificate.
