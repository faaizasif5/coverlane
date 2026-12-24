# 25. Use a reply that lacks some fields

Status: accepted, 2026-12-24

## Context

The AI had to answer with one list for each of the 24 fields. On 6 of 20 real certificates, the first reply could not be used. Where we know why, it had left out some fields, and Groq then refused the whole reply. While we tried a new format, Groq also refused one reply for a made-up field. Groq checks a reply only after it is written, even in strict mode. On the industry's form, the AI also missed the answers that are only an X or Y in a narrow column, and sometimes named the wrong insurer.

## Decision

- **The reply is one list of places,** each with a field name, value, quote and line. The names are in the instructions, not in the schema. Our code ignores names it does not know.
- **A forgotten field must not look like "not stated".** On the standard form, if the AI found a part of a policy, the policy's empty fields are unclear. So are an insurer without a policy, a missing insured and a missing certificate holder. On every layout, if the AI lists nothing at all, every field is unclear.
- **Our code reads the yes/no columns from their position.** An X, Y or N counts only under its heading and in the row of a policy we check. If the AI's answers differ from the column, the field is unclear, also if the name of a row's policy could not be read. An empty column still means "not stated".
- **An insurer must have the letter of its policy.** The form lists companies by letter, and each policy's row starts with one. If the letters differ, the insurer is unclear. If scanning spoiled one of them, there is nothing to compare.
- **On a scan, insurers and the certificate holder are always unclear,** like policy numbers (ADR 24). Recognized text spoils their letters or moves them to another line.

The rules about incomplete policies, columns and letters apply only to the standard form (ADR 24), because other layouts often leave parts out on purpose.

## Measured

The AI read the same 25 certificates again with the new format. "Before" is the result of ADR 24.

| 20 real certificates, 480 fields | Before | New format | Also with names on scans left to a person |
|---|---|---|---|
| Correct | 189 | 215 | 203 |
| Left to a person | 176 | 213 | 235 |
| Reported missing, but stated | 58 | 40 | 40 |
| Wrong value accepted | 9 | 12 | 2 |
| No reading at all | 48 | 0 | 0 |

The new format alone accepted more wrong values: 10 of the 12 were insurers and certificate holders on scans. Leaving those to a person costs 12 correct values. **We chose these rules by looking at the same certificates, so new ones will probably do worse.**

## Alternatives

- **Ask again after a refused reply:** we already do, but it costs a full request each time, and one certificate failed five times.
- **Make each field optional in the schema:** Groq's strict mode requires every field.
- **Let our code read the whole form without AI:** it would only work for one layout, and scans spoil too many of the words it needs.

## Consequences

- A made-up field name is dropped silently. If it stood for a real field, that field is empty, and the rule above marks it unclear only on the standard form.
- More fields go to a person instead of being reported missing.
- Most fields of a scan still go to a person. The text behind the picture is too damaged for more rules to help much, so the next step is to read the picture itself.
- Every saved reply had to be recorded again, because the instructions changed.
