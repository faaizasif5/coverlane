# 26. Show an unconfirmed value and let a person compare it

Status: accepted, 2026-12-25. Since 2026-12-28, one answer covers a whole section.

## Context

On scans, most fields go to a person as "Unclear" with an empty box, because the text behind the picture is damaged. The person then types every value. In a trial, a model that reads the picture itself had most of those values right, so a person would only have to compare them. But a filled-in value that nobody is sure of can be confirmed without a look.

## Decision

- **A new status, `unconfirmed`,** for a value that was read but that nothing else on the certificate confirms. It always has a value, and its place on the page only if we know it. The database enforces both.
- **The review screen fills in the value and marks it "Please check".** It counts as needing a person until they correct it, remove it, or say that they compared it.
- **One button per section, "These match the certificate",** answers for all its values that are marked "Please check". At first, each value had its own tick. On an old scan that meant 21 ticks, which the owner found tiring, and people who are tired tick without looking. Now it is at most 6 clicks. A corrected value needs nothing more, and an empty field still needs its own answer. Changing a value takes back the answer for it.
- **The certificate is next to these values.** On a large screen, the whole document beside the fields goes to the section that a person reaches and marks the values to compare. At first, every section also had a small window onto the page there. The owner saw the same document twice, and the window caught the mouse wheel.
- **A small screen has no room for both,** so every section with a doubt shows a window onto the page, moved to the marked values. Choosing a field brings it back to them. Values that are far apart, such as both names, get a window each. It says when a policy is wider than a phone, and which page it shows if there are several.
- **Both say when the app does not know a place.**
- **The bar counts honestly:** "21 to compare, 1 to fill in, 2 of 6 sections ready". Before, a filled-in value that needed a look counted as not filled in. "Ready" means that nothing is open, not that somebody looked (ADR 22).
- **The API refuses a confirmation that does not name each such value as compared.** The screen is not the only guard.
- **Reading the picture produces it (ADR 27).** This part came first, because both hosts must know the status before anything returns it.

## Measured

A trial outside the app read the pictures of the same 20 real certificates. A value counted as read only if the hidden text also had it, in the right place ([results](../evals.md)). 126 of the 151 unconfirmed values were right (83%), so 25 were wrong. On the 9 certificates that we did not use to choose the rules, it was 49 of 64 (77%). A person has to look at each one.

## Alternatives

- **Leave the box empty:** safest, but a person types what the app already knows, and typing brings its own mistakes.
- **One button for the whole page:** the fewest clicks, but it covers up to 21 values that nobody has to look at.
- **Only a warning, without an answer:** faster, but one click on "Confirm fields" would accept every doubtful value.
- **Save which values were compared:** the audit log already shows who confirmed the fields and whether any were changed. We can add it if someone needs it.

## Consequences

- **One click per section protects less than a tick per value.** 17% of the unconfirmed values in our trial were wrong. The marked document next to them is there to make the look easy. We have not measured how many mistakes people find either way.
- No click proves that somebody looked. It only makes skipping a deliberate act.
- **Reading the picture may only be turned on once this version runs on both hosts.** An older web app or API cannot show a check that has an unconfirmed value. For the same reason, neither host may be rolled back to before this version after that.
