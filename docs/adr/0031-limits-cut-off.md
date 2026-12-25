# 31. Leave a limit that can be cut off to a person

Status: accepted, 2026-12-26

## Context

The limits are at the right edge of the form. On one of 60 real certificates, the scanner missed that edge. The text of two limits ended in "500," and "1,000,", and the app showed $500 and $1,000 as read. The picture ends at the same place, so the model and the text agree on the wrong amount (ADR 27).

## Decision

- **A limit is not `found` if a comma is the last thing on its line,** because digits are probably missing.
- **A limit under $10,000 is not `found` either,** because the scanner can also cut off the comma. The smallest limit on the 60 certificates is $300,000.
- **From a picture, it is `unconfirmed`,** and the person sees the place. When only the text of a scan is read, it is `unclear`, like every other doubt there. Other PDFs have no scanner, and their sentences can have a comma after a whole amount.

On the 60 certificates, only the two wrong limits changed. A correct one never went to a person because of this. We did not look for new scans first, because the rule in ADR 30 is for fixes that confirm more values, and this one only confirms fewer.

## Consequences

- A real limit under $10,000 always needs a person.
- When only the text of a scan is read, a sentence that wraps right after "$1,000,000," also needs a person.
- **A cut-off limit of $10,000 or more still counts as read if the text shows no comma at its end.** For example, $25,000,000 is cut off exactly before a comma, the text has a period instead, or $1000000 is printed without commas. We have not seen one. The amount is then too low, so the rules can report a gap that is not there, but not miss one.
- How often this happens when only the text is read was not measured on real scans.
