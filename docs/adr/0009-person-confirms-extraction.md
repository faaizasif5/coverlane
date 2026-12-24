# 9. gpt-oss-120b extracts, and a person confirms every certificate

Status: accepted, 2026-12-22

## Context

A wrong value accepted without question could hide an insurance gap. Before building on extraction, we measured whether a free Groq model could be trusted without a person.

We set the pass mark first: no wrong value accepted, and at least 90% of fields correct without a person. The certificates are our own synthetic ones, in three simple layouts. **These numbers do not show accuracy on real certificates.**

| Run | Certificates | gpt-oss-20b: correct, wrong accepted | gpt-oss-120b: correct, wrong accepted |
|---|---|---|---|
| 1. First prompt | 10 | 71%, 1 | 84%, 11 |
| 2. Better prompt | 10 | 91%, 1 | 88%, 1 |
| 3. Model lists every place a value is stated, and code compares them | 14 | 83%, 2 | 82%, 2 |
| 4. Columns kept apart, and values the model left out are flagged | 19 | 87%, 6 | 84%, 0 |

No run passed. Each row is one run per model, and the certificates changed between runs, so rows are not directly comparable. New certificates were written before each of the last two runs, but the prompt and checks were shaped by the earlier ones.

In run 4, both models' results flagged all seven contradictions. The smaller model's six wrong values were insurers matched to the wrong policy. The larger model reported 8 fields as missing that were there, because it skipped whole policies on two certificates. The smaller one reported none.

A review later made the checks stricter. Scoring the saved replies from run 4 again gave the same results.

## Decision

- Use `openai/gpt-oss-120b`. It accepted no wrong value in the last run.
- A person confirms or corrects every certificate's fields before any rule runs. Unclear and missing fields are highlighted. The evidence check decides what to highlight, not what to trust.
- The LLM lists every place that states a field. Code confirms each one, compares them, and marks a field unclear if they differ.
- Code also looks for dates, amounts and yes/no labels that the LLM left out, and marks every field of that kind unclear.

## Alternatives

- **A person checks only unclear fields:** saves time, but means lowering the pass mark after seeing the results. A wrong value could go unnoticed.
- **Keep adjusting the prompt:** each change fits our own certificates better without showing that it helps on real ones.
- **Two models that must agree, or more reasoning:** may reduce the person's work later. Neither removes the need for one.

## Consequences

- No result counts without a person, so every check takes someone's time.
- Rules only see confirmed values, so they return `pass` or `issue`.
- One certificate used about 3,300 tokens. Within 200,000 a day, that is about 59 certificates for all users together, and fewer if real ones are longer.
- The search for values left out is broad. An issue date marks every date unclear, and real certificates often have one. It only affects highlighting, so we can narrow it later. ADR 24 does that for the standard form.
- The checks cannot see values written in words, a shortened name, or a name or policy number stated twice.
- A policy that the model skips looks the same as one the certificate does not have, so missing fields need as much attention as unclear ones.
- Model replies can be invalid (1 of 106 requests).
