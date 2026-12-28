# 38. Only certificates are read, and samples stay in the demo

Status: accepted, 2026-12-28

## Context

The owner tested the live app with real certificates. Three things about uploads were unclear.

- An invoice gave 24 empty fields without an explanation. A policy's first page was read as if it were a certificate.
- Someone with an account was offered made-up certificates beside their real vendors.
- After choosing a file, only its name was shown. A file with too many pages or a password still used up one of the day's uploads.

## Decision

- **Plain code decides whether a file is a certificate,** in `recognition.py`, after the PDF is read and before any AI call. A certificate has a title with little else on its line, or three of the labels that the standard form prints. Anything else stops with `not_a_certificate`, and a retry is not offered.
- **A scan gets the benefit of the doubt.** Its text can be damaged. So its title may have mistakes, or it passes with two whole sentences of the form, of which 30% of the letters may be wrong. It passes also if too few ordinary words are left to say what it is.
- **Only guests of the demo can start samples.** The API refuses them for accounts. Checks of samples that an account already has stay visible and labeled.
- **The browser draws the first page of the chosen file** and counts its pages. It refuses too many pages, a password and a large file before the upload. If it cannot draw a file, it stays silent, because only the API decides. If it is still loading, the upload waits up to 5 seconds for it.

## Evidence

Measured on this computer with real, public certificates, which are not in the repository.

| Files | Refused |
|---|---|
| 65 different real certificates, 44 of them scans | 0 |
| 260 copies of them as scans, for each of eight shares of damaged letters from 2% to 60% | 0 |
| 6 pages of contracts and council papers, and 3 made-up documents (an invoice, a policy page, a property form) | 8 of 9 |

The real certificates had at least 5 of the 8 labels. None of them has an insurer's own layout, so those are covered only by made-up tests.

## Alternatives

- **Only warn:** nobody loses an upload to a mistake of the rule. But the owner prefers a clear answer, and the page could still show 24 empty fields.
- **Ask the model:** it could judge any layout, but it costs part of the daily limit, and text inside the file could talk it into a yes.
- **Count the policies a text names:** a contract that lists the insurance it asks for names as many as a certificate does.

## Consequences

- A certificate in a layout of its own, without the title or the labels, is refused. The plain layouts of our evals are like that. They still measure the reading, which the evals call directly.
- A scanned page of another kind can still pass if it is short or has few of the ordinary words, like one council paper above. It then shows empty fields as before.
- A refused file counts toward the day's uploads (ADR 19).
