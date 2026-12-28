# 27. Read the picture of a certificate, with its text as a second witness

Status: accepted, 2026-12-25

## Context

Most real certificates are scans: a picture with hidden text behind it that scanning software guessed. We read only that damaged text, and got 42% of the fields of 20 real certificates right (ADR 25). More rules did not help much, because the letters themselves are wrong.

A model that reads the picture has other problems. It is sure of itself when it is wrong, for example about one character in a policy number, and it gives no place on the page.

## Decision

- **The AI copies the boxes of the form from a picture of the page.** Our code looks up each policy's company by its letter, because the model got that wrong when we asked for it.
- **A value is `found` only if the hidden text has it in the right place:** a date in its policy's row and column, a limit beside its label, a name in its box. The text may only have mistakes that cannot be mistaken for another value, such as O for 0 in a date. Every other copied value is `unconfirmed`, and a person compares it (ADR 26).
- **Doubt wins.** If a remark or another page has a different date or amount for a policy, its dates or limits are `unconfirmed`. If the model skipped a row of a policy, its number, insurer and dates are. If it copied a limit for only one of two policies of the same kind, that limit is. If it copied two rows that differ, the field is `unclear` and stays empty. A policy that it skipped completely is `unclear`, not `missing`, if the text has a date that can belong to it.
- **A row must not belong to another policy.** If the text names another one beside it, nothing in the row is `found`. If the name is unreadable, which is common on scans, we accept what the model says. Refusing those rows too would leave 60 of the 480 fields of our real certificates to a person without need.
- **The picture is used for scans and for the industry's form.** Other layouts are read from their text, as before. If a scan has several pages and we cannot tell which one is the certificate, the text is read too.
- **Private areas are covered before the picture leaves the app:** the agent's contact box, the signature, and phone numbers and email addresses in the text. The labels around them show where they are. Without a readable label, the usual place on the form is covered. A page that is shown sideways or upside down is not sent, if the text behind it is turned with it.
- **One gray page, as two overlapping halves.** Halves were read much better than one whole page. The page is drawn in the same limited process that reads PDFs (ADR 10).
- **Nothing depends on this model.** It is `qwen/qwen3.8-27b` on Groq, a preview that can disappear. If it fails or its limit is used up, the text is read as before.
- **It is off unless `GROQ_VISION_MODEL` is set.** Both hosts must run ADR 26 first.
- **A holder whose name seems to go on in the next line is for a person** (since 2026-12-28). The model can stop after the first line. An address, a post box or "Attn" there is no doubt. On our 60 real certificates, 39 holders counted as read, and 30 still do. One of the other nine was wrong. No other field changed.

## Measured

One run on 10 new real certificates, which nothing was tuned on ([details](../evals.md)):

| | Text only | With the picture |
|---|---|---|
| Fields correct without a person | 49% | 59% |
| Stated values filled in correctly | 58 of 172 | 158 of 172 |
| Reported missing, but stated | 19 | 0 |
| Wrong values shown as read | 2 | 1 |

**This misses the pass mark of ADR 9** (no wrong value, 90% correct), so a person still confirms every certificate. On scans, only 42% was correct. The model was right on 92% of all fields, but the damaged text confirms too few of them. A better second witness would help more than a better model.

The wrong value was a yes that the model made up. A column now confirms only an answer that was copied from it. We did not test that change on new certificates.

## Alternatives

- **Trust the picture alone:** more values would need no person, but wrong ones would look certain. On 6 scans, 3% were wrong.
- **Read the scan again with our own text recognition:** in [a trial](../evals.md) it raised the share of correct fields from 59% to 69% on the new certificates. But it needs more memory than the free host has beside the app, and minutes for each page there. The visitor's browser could do it instead, and a trial there reached 68%. But a fair test with ten other scans gave only 55%, compared with 50% today. We had asked for 10 points more, so we do not build it. The page also froze in Safari's engine, and one page took up to 900 MB of memory.
- **A paid model:** may read better. We would first ask for a budget.

## Consequences

- Groq now receives pictures. **Covering can miss something:** a crooked scan can have its labels elsewhere, and a scan of another layout has the agent's name and the signature in other places. On a turned scan, some scanning software writes nonsense as normal text. The app then does not notice that the page is turned, and covers the wrong places. The privacy page says so, and the app still asks people not to upload real certificates (changed by ADR 36).
- Groq's free limit is about one certificate a minute and an estimated 40 to 50 a day, for all users together. After that, scans are read from their text, with worse results. The check then says so, and asks the person to look before they say that a value is not on the certificate. The audit log keeps this as `read_without_picture`, which needed no new column.
- The samples and CI use no pictures from the real model. CI uses invented replies, because the same page can give slightly different picture files on different computers.
- Scans without hidden text are still refused. Nothing could confirm what the model reads there.
