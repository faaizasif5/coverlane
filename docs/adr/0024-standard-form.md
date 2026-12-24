# 24. On the standard form, search only the remarks for values left out

Status: accepted, 2026-12-24

## Context

Most US certificates use one industry form. In a first test with 20 real ones, the AI read many fields correctly, but our check then rejected most of them. The check marks fields unclear if the page has a date, an amount or a yes/no label that belongs to no field (ADR 9). The form always prints some: its issue date, the limits for medical expenses and rented premises, and the "additional insured" column.

## Decision

A page is the standard form if it has the column headings of its policy table and, below that, the heading of its remarks box. On such a page:

- **Only the remarks are searched for values left out.** That is where a policy can be contradicted in free text.
- **A date, limit or policy number must be in the row of its own policy** or in the remarks. Otherwise the issue date or another policy's date could pass.
- **A limit needs its own label** on its line or, if that line has no other label, on the line above or below. Otherwise the limit for rented premises could pass.
- **If a policy's row has a date that nothing explains, its dates are unclear,** and so are its empty fields. The AI skipped the policy or took a date from the wrong column.

Every other page keeps the strict check, also in the same file.

On every layout, **a policy number on a scan is always unclear.** Recognized text confuses 0 with O and 1 with I, and nothing else on the page shows the mistake. A page counts as a scan if pictures cover at least half of it.

## Measured

We ran the AI's saved replies through the check before and after. No new AI calls were made.

| 20 real certificates, 480 fields | Before | After |
|---|---|---|
| Correct | 92 | 189 |
| Left to a person | 274 | 176 |
| Reported missing, but stated | 46 | 58 |
| Wrong value accepted | 20 | 9 |
| No reading at all | 48 | 48 |

Results on our synthetic certificates did not change. **We chose these rules by looking at the same 20 certificates, so new ones will probably do worse.** They must be measured on certificates we have not seen.

## Alternatives

- **List every label the form prints and ignore those:** recognized text spoils many labels, so most scans would stay unclear.
- **Drop the search for values left out:** a contradiction in the remarks would go unnoticed.

## Consequences

- A contradiction outside the remarks box can go unnoticed on this form. For example, a second limit in a policy's row is not noticed, but a second date is.
- Names of policies are often misread on scans. Then a right value can seem to be in the wrong row and goes to a person.
- More fields are reported missing although they are stated. They were unclear before. The review screen highlights both.
- If scanning spoils one of the two headings, the page keeps the strict check. This happened on 3 of the 18 real certificates that the AI answered.
- A document can contain both headings to get the looser check. A person still confirms every field (ADR 9).
