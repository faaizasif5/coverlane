# 30. Accept names with cut-off letters, and no answer that the text does not support

Status: accepted, 2026-12-25

## Context

On the 33 real scans that we know, 61% of the fields were correct without a person. Normal PDFs reached 88%. We looked at every field that a scan left to a person. Often the model had read it correctly, and our check could not confirm it (ADR 27). Four causes are in our code:

- **The lines of the form cut off the tails of letters.** The text behind the scan has "Comoanv" for "Company".
- **The model mixes up the yes/no columns of workers' compensation.** The form prints N/A for an additional insured there, so its X belongs to the waiver beside it.
- **The model answers for remarks that say nothing.** On 50 certificates, it filled in 18 times "yes" for an additional insured or a waiver that the certificate does not state, 13 of them only because of the remarks. A person who ticks that without looking accepts a protection that is not there.
- **Some scanners write tabs,** which arrive as `(cid:9)` in front of an amount or behind a name.

## Decision

- **A name may have letters without their tails:** "p" as "o" or "n", "y" as "v", "g" as "a" or "q", "q" as "o" or "a". Capital letters have no tails, so they must be the same. A capital "I" and a small "l" are only a stroke, so each may be the other one or a "1". All other letters and their number must be the same. This is an exception to "a value is `found` only if the text has it" (ADR 27), so it has narrow limits:
  - Only for a company in the list of insurers, the insured and the certificate holder. Never for a policy number, a date or an amount.
  - Only in the name's own box, found by the layout of the form (ADR 29). An insurer must also have the letter that is in its policy's row.
  - Only in one direction. If the model copies "Comoanv", it stays for a person.
- **Workers' compensation has no answer for an additional insured.** What the model copied into that box does not count. If it copied the N/A into the waiver's box, it swapped the two, and we swap them back. The text must still have the letter. If it did not swap them, the letter can belong to the waiver, so neither field is called `missing`.
- **An answer that comes only from the remarks needs a remark about it in the text of the same page,** which is all that the model sees. Without one, it is not filled in. A "no" then means that nothing is stated, so the field is `missing`. But it is `unclear` if anything could still be an answer: a letter in the column, a column that we cannot find, a word such as "insured" or "waiver" in the remarks, or a remark on another page. After a "yes", it is always `unclear`.
- **A tab around a word is removed,** but only on a scanned page, and only if the file has no other unknown character. Otherwise the font can use the same number for a digit. The box of the word gets smaller too, so that a letter does not seem to be in the column before it.
- **The insured and the certificate holder are also found as a whole line of their usual box.** If the label can be read, the line must be below it. The holder's box only counts if a label below the remarks can be read and is where the form has it, because long remarks move this part down.
- **A policy number must fill its box.** Until now, "GL-SYN-1001" was `found` although the box says "L GL-SYN-1001", and so was a number that continues on the next line or has a second one below it. Without a layout, only the words beside it count.

## Alternatives

- **Accept a small share of different letters:** simpler, but "Fire" and "Life" differ by two letters, and insurers of one group often have similar names.
- **Accept names over several lines:** in our trial, two of twelve had more text than the name.
- **Find the layout of a leaning page:** two more fields on 50 certificates, for much more code.
- **Ask the model again about the remarks:** it needs more of a small free limit, and the same model tends to repeat its mistake.

## Consequences

- A "yes" in remarks that are too damaged to read is empty now, so a person has to fill it in.
- On two of the 50 certificates, a policy number that was correct goes to a person now, because the scan has dirt in its box.
- "Doubt wins" (ADR 27) stays as it is. It is the largest cause that is left: 50 fields on ten of the scans.
