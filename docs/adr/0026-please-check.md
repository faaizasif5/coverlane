# 26. Show an unconfirmed value and let a person compare it

Status: accepted, 2026-12-25

## Context

On scans, most fields go to a person as "Unclear" with an empty box, because the text behind the picture is damaged. The person then types every value. In a trial, a model that reads the picture itself had most of those values right, so a person would only have to compare them. But a filled-in value that nobody is sure of can be confirmed without a look.

## Decision

- **A new status, `unconfirmed`,** for a value that was read but that nothing else on the certificate confirms. It always has a value, and its place on the page only if we know it. The database enforces both.
- **The review screen fills in the value and marks it "Please check".** It counts as needing a person until they correct it, remove it, or tick "I compared it with the certificate".
- **The API refuses a confirmation that leaves such a value unticked.** The screen is not the only guard.
- **Nothing produces this status yet.** Reading the picture comes next, with its own decision record. This part comes first, because both hosts must know the status before anything returns it.

## Measured

A trial outside the app read the pictures of the same 20 real certificates. A value counted as read only if the hidden text also had it, in the right place ([results](../evals.md)). 126 of the 151 unconfirmed values were right (83%), so 25 were wrong. On the 9 certificates that we did not use to choose the rules, it was 49 of 64 (77%). A person has to look at each one.

## Alternatives

- **Leave the box empty:** safest, but a person types what the app already knows, and typing brings its own mistakes.
- **Only a warning, without a tick:** faster, but one click on "Confirm fields" would accept every doubtful value.
- **Save which values were ticked:** the audit log already shows who confirmed the fields and whether any were changed. We can add it if someone needs it.

## Consequences

- A tick does not prove that somebody looked. It only makes skipping a deliberate act.
- **Reading the picture may only be turned on once this version runs on both hosts.** An older web app or API cannot show a check that has an unconfirmed value. For the same reason, neither host may be rolled back to before this version after that.
