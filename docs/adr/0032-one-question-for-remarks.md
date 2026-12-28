# 32. Ask one question about unexplained remarks

Status: accepted, 2026-12-26

## Context

A remark or another page can say that a policy ends earlier or covers less. So a date or an amount there that nothing explains makes the app doubt every date or limit it could belong to (ADR 27). On the real certificates that we read, it never changed one. It was the date of an event or beside a signature, a deductible, or a policy that we do not check. The person then had to tick up to 12 values one by one, and the page did not say why.

## Decision

- **The page shows such lines and asks once** whether they change or add a date or limit of the policies. The answers are "No, it is about something else" and "Yes, or I'm not sure". None is chosen at first.
- **"No" settles only the fields that have no other doubt.** An unconfirmed value then counts as found, and an unclear field as missing, so a missing policy still needs its own tick. After "Yes", each section with such values needs its answer (ADR 26), and every empty field its own.
- **The fields are saved as before,** and next to them the lines, their places and the names of those fields. So the doubt stays until a person removes it.
- **The API checks the answer too.** It accepts a value that was not compared only if the person said "No" and the saved list has that field. It refuses a "No" if there was no question.
- **A "No" has its own entry in the audit log,** before the confirmation.
- **A line on the certificate's page is asked about only if it is surely below the table.** On a scan, the label of the remarks can be unreadable. If the layout of the form (ADR 29) does not show their place either, those lines are not asked about, because a "No" could then set aside a row of the table. Lines on other pages are always asked about.
- **More than five lines are not asked about.** Nobody reads a long list with care, so each value needs its own answer then.

## Measured

On 13 of our 60 real certificates, the page asks this question, about 19 lines in total. None of them changed a policy. An answer is one tick or one typed value.

| | Before | With the question |
|---|---|---|
| Answers on these 13 | 176 | 81 |
| Answers on all 60 | 534 | 439 |

A "No" was right on all 13, and so was everything that it settles. The status and value of all 1,440 fields are the same as before until somebody answers. This does not make the reading more accurate, so it needed no test on new scans (ADR 30). It was counted by a script. Nobody has timed a person with it.

## Alternatives

- **Ignore such lines:** even fewer clicks, and right on all 60. But one that does end a policy early would go unnoticed.
- **One button that ticks every value:** simple, but it invites people to skip the look, and does not show the reason.
- **Let the model decide what a remark is about:** it could be wrong, or follow instructions in the document.

## Consequences

- **One wrong "No" accepts several values at once.** Before, each needed its own tick. The line, its place and the question itself are there to prevent that, but they cannot prove that somebody read them.
- We have no real certificate on which "Yes" is right. Tests use invented ones.
- Only the line with the date or amount is quoted. A sentence can start on the line above it, so the page asks people to read the lines around it.
- If another page has a table of policies, its rows can be among the lines that a person sets aside.
- On a scan, the quote can have wrong letters. The document beside it is right.
- **There is no question if only the text was read,** which includes the samples of the demo. A doubtful field has no value there, so somebody has to type it in any case.
