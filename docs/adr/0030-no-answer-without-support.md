# 30. Fill in no "yes" from the remarks and confirm no policy number without full support in the text

Status: accepted, 2026-12-25

## Context

On the 33 real scans that we knew, 61% of the fields were correct without a person. Normal PDFs reached 88%. We looked at every field that a scan left to a person, and found causes in our own check (ADR 27). We also saw two places where it was not strict enough:

- **The model answers "yes" for remarks that say nothing.** On 50 certificates, it did so 18 times for an additional insured or a waiver that the certificate does not state, 13 of them only because of the remarks. A person who ticks that without looking accepts a protection that is not there.
- **A part of a policy number was accepted.** Such as "GL-SYN-1001" being `found` although the box says "L GL-SYN-1001".

We wrote fixes for the causes too, and set a rule before we looked for new certificates: they stay only if at least 3 percentage points more fields are correct on ten new scans, no wrong value is shown that was not shown before, and no more wrong "yes" answers are suggested.

## Decision

- **A "yes" that comes only from the remarks needs a remark about it in the text of the same page,** which is all that the model sees. Without one, the field is `unclear` and stays empty. The remark can take two lines.
- **A policy number must fill its box.** If the box has other text, such as the rest of the number or a second one, a person checks it and sees all of that text. Without a layout (ADR 29), only the words beside it count.
- **The fixes that should have confirmed more are not in the app.** They failed the test: 137 of 240 fields were correct, compared with 138 before.

## What we tried and took out

These are four fixes. The one for yes/no fields has two parts, in the second and third row.

| Fix | Gain in our trial, each alone (50 known certificates, 1,200 fields) | Gain on ten new scans (240 fields) |
|---|---|---|
| Accept a name whose letters lost their tails to a line of the form, such as "Comoanv" for "Company" | 24 | 0. One insurer had this damage, and it was still not confirmed |
| Ignore an additional insured for workers' compensation, where the form prints N/A | 6 | 0 |
| Call a "no" from the remarks `missing` if the text says nothing about it | 11 | 1 |
| Remove the tabs that some scanners write | 12 | 0 |
| Find names by their usual place if the label is unreadable | 1 | 0 |

Together, they raised the known scans from 61% to 67%. **They had fitted the scanners that we knew.** The new scans had other damage: other wrong letters, dates without their slashes, and whole names that cannot be read.

## Consequences

- On all 60 certificates, a wrong "yes" is suggested 6 times instead of 23.
- A "yes" in remarks that are too damaged to read is empty now, so a person has to fill it in.
- Four of 1,440 fields that were correct go to a person now. They are policy numbers with dirt beside them.
- On one of the new scans, the first of two policy numbers in a box is no longer shown as read.
- **Do not add such a fix again because it helps on certificates that we know.** Look for new ones first.
