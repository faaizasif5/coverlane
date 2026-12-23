# 12. Requirements are fixed when a check starts, and names must match

Status: accepted, 2026-12-23

## Context

The rules compare a certificate with an organization's minimum limits and with two company names. The limits can change while a check waits for a person. Certificates also rarely write a company's name exactly as it was typed into Coverlane.

## Decision

- **Requirements are versioned rows that never change.** A check records the newest version when it starts, just as it records `as_of`. It uses that version to the end.
- **Two names match if they are the same after tidying.** Capitals, punctuation and spacing are ignored. "Inc", "Co", "Corp" and "Ltd" equal their long forms, "&" equals "and", and "+" equals "plus", because "A+ Roofing" is not "A Roofing".
- **A missing or different legal form does not match.** "Example Roofing" and "Example Roofing LLC" can be different companies.
- **An umbrella policy never counts toward another limit.** A certificate does not show whether it covers the gap.

## Alternatives

- **Use the newest requirements when the rules run:** a check could be judged by limits nobody had set when it started.
- **Ignore the legal form, or accept similar names:** fewer false alarms, but it could accept another company's certificate without anyone noticing.
- **Ask an LLM whether names match:** an LLM never decides whether a rule passes.

## Consequences

- To apply new requirements to a certificate, start a new check.
- A missing "LLC" is reported as an issue. The person who reviews the email can reject it.
- Names are read when the rules run. The saved reason quotes both when they differ, so a later rename does not change what a person sees.
