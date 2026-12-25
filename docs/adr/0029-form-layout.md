# 29. Find the boxes of the form by its layout

Status: accepted, 2026-12-25

## Context

A copied value is `found` only if the text behind the scan has it in its own place (ADR 27). We found that place by the label beside it, such as "EACH OCCURRENCE". On scans the label is often as damaged as the rest. On 40 real certificates (960 fields), 155 correct values were in the text, but our check did not accept them. That was more than the damaged values or the model's mistakes cost.

The industry's form always has the same layout. It is only printed smaller, moved, or stretched a little by a scanner.

## Decision

- **We keep the usual places of 39 printed labels.** The labels that can be read on a page show its size and position, and so the place of every box, even if its own label is unreadable.
- **A layout must be certain.** At least 6 labels must agree within 3 points, 3 of them in the table. They must be far enough apart, and most of the labels that can be read in each part of the page: above the table, in it, on the left and on the right. The form must not be larger than its page. If not, everything works as before. This refuses tilted pages and older editions, whose rows are elsewhere.
- **A date or limit is accepted from its box only if nothing else in it could be one.** The text must fit the value as strictly as before.
- **A row must not belong to another policy,** as in ADR 27. Words beside the name of another policy never count. If the place of the policy's number is known, its dates and its insurer's letter must be in the same row, because two policies of one kind can share a box.
- **It also refuses values.** A date or limit that a label finds does not count if it is in another box, or is only a part of what is in its box. The rule for skipped rows still sees such a date.
- **An insurer is found by the letter in its policy's row** and that letter's line in the list. A colon or the insurer's number that touches the name does not matter.
- **The yes/no columns are found if their headings are unreadable,** but only if each policy has exactly the letters that the model copied.
- **"Doubt wins" stays.** A date or amount in the remarks that nothing explains still leaves other fields to a person. This costs up to 63 of the 960 fields, but it catches a remark that contradicts the table.
- **The layout also shows what to cover.** Before a picture is sent, everything outside the boxes that we read is covered: the agent, the notes above the table, the signature and all margins, where fax lines and user names are. Phone numbers that the scan split are covered outside the table, and a line for a person's attention in the boxes of the insured and the certificate holder. Without a layout, or if the lower part of the page does not fit it, the covers of ADR 27 stay. **Some names stay visible:** in the middle of the remarks, on a line of its own in the box of the insured or the certificate holder, or on the line below "Attn:". We cannot tell them from other words. The cover over an "Attn" line has no margin, so that it does not hide the lines beside it. The tips of its letters can show.

## Measured

On the saved readings of the 40 certificates that we know, 34 have a layout. Three of the others are an older edition, and three are crooked or too damaged.

| | By labels only | With the layout |
|---|---|---|
| Correct without a person (960 fields) | 585 (61%) | 646 (67%) |
| Wrong value shown as read | 0 | 0 |
| Wrong dates and amounts accepted, if the model had copied another one from the page (about 1,140 tries) | 4 | 1 |

The 1 is on a page without a layout. **These numbers are too good,** because we measured the places on the same certificates. Dates written as MM-DD-YYYY, which are read since this change, are included.

**So one test with ten new certificates decided.** We had set the rule before: no new wrong value, and at least 3 percentage points more. With the layout, 193 of 240 fields were correct without a person (80%), compared with 161 (67%). Neither check showed a wrong value as read. Only one of the ten was a scan, so the 80% cannot be compared with older tests ([results](../evals.md)).

## Alternatives

- **Accept labels with more mistakes:** simpler, but some labels have hardly a letter left, and "each occurrence" is on the form twice.
- **Accept a value anywhere on the page:** the same amount is often in several boxes, so a wrong one would look certain.
- **Let the model say where a value is:** it gives places that are not right (ADR 27).

## Consequences

- A new edition of the form needs its own places. Until then, its pages are compared by their labels.
- Other layouts and the text-only reading do not change.
