# Eval results

Two kinds of certificates, never mixed: real ones, tested once by hand, and our own synthetic ones, which `pnpm eval` runs. **The app does not read real certificates well enough yet.**

## 2026-12-24, real certificates, `openai/gpt-oss-120b` on Groq

We downloaded 25 public certificates, mainly from US public bodies: 20 real ones from public contracts and meeting papers, and 5 filled-in samples. Nearly all use the ACORD 25 form. We wrote down the answers by looking at each page, twice, before the app read it. The documents and answers are not in this repository, because they name real companies.

| Result | Real (480 fields) | Samples (120 fields) |
|---|---|---|
| Correct value, or correctly not stated | 92 (19%) | 46 (38%) |
| Left to a person | 274 | 64 |
| Reported missing, but stated | 46 | 9 |
| Wrong value shown as read | 20 | 1 |
| No reading at all | 48 | 0 |

This run fails the pass mark in [ADR 9](adr/0009-person-confirms-extraction.md). Names and policy numbers count as correct if only case, spaces or punctuation differ. By exact comparison, 86 and 45 were correct.

- **Our own check rejects most correct readings.** Before it, the model had 287 of the 432 fields right on the 18 real certificates it answered. The check marks dates, amounts and yes/no answers unclear if the page has others that belong to no field. The form always has some, such as its issue date and the limit for medical expenses.
- **Some replies are unusable.** On 6 of the 20 real certificates, the first reply could not be used. Where we recorded the reason, it had left out required fields, so Groq rejected it. A second or third attempt helped for 4. One of the other two also failed all five attempts in the app.
- **16 of the 20 real certificates are scans with recognized text behind the picture.** The app accepts them as text. Only 192 of the 259 values that we looked for were in that text without mistakes, compared with 57 of 57 in the other four. Misread letters, such as 0 for O, caused half of the 20 wrong values.
- **The app opened every certificate page, but would refuse most of the complete files.** 17 of the 20 real certificates and 2 of the 5 samples were inside a file with more than five pages, such as a whole contract. We cut out the certificate's page first.
- **The steps after a person confirms worked.** We took three real certificates through the local app. One could not be read. For the other two, the app filled in only 3 and 5 of the 24 fields. After the right answers were entered, the findings and the drafted emails were right.

Only the certificate's own page was tested, without its attachments. Phone numbers and email addresses were removed before the text went to Groq, also in the local app, which does not do that by itself. With 20 real certificates, 9 of them from one county, this shows causes better than exact rates.

## Synthetic certificates

**These are our own, in simple layouts, so the numbers below do not show accuracy on real certificates.**

### 2026-12-23, `openai/gpt-oss-120b` on Groq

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
