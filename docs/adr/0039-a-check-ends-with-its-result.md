# 39. With an account, a check ends with its result

Status: accepted, 2026-12-28. Replaces the part of ADR 35 about approving emails.

## Context

A check with issues waited until a person approved or rejected the email. But with an account, the app sends nothing: the person sends the email themselves, or asks for a new certificate in another way (ADR 35). A check then looked unfinished although its result was used, and "approve" promised something that the app does not do.

An upload also stayed on the vendor's page, so nobody saw what the app was doing unless they opened a separate page.

## Decision

**The email**

- **With an account, the check finishes once the email is written.** The email is below the result. A person can change it, copy it, open it in their own email app, or ignore it. The app never says that it was sent, because it cannot know.
- **The demo still waits for a decision,** then sends to the test inbox (ADRs 5 and 19). It shows how a run pauses and that an email is never sent twice.
- **The step after the draft reads from the database** whether the organization is a demo. The API is not asked, and an old saved run needs no change.
- **Checks that already wait keep their page** and can still be approved or rejected. The live data is not changed.
- **An email about a sample is still never offered for sending** (ADR 35).
- **Changes to the email are not saved.** They stay in the tab (ADR 34), and the browser asks before they are lost, until the text was copied or opened.

**The steps**

- **An upload opens its check.** While the app works, the page shows the same live steps as "See each step" (ADR 17), and loads the rest when there is something new.
- **A bar shows the four stages:** Read, You confirm, Compare, Result. Each says what was done or is needed. It counts what was found when the certificate was read, and not what a person still has to do, because that changes while they type. A phone shows only the names of the stages.

## Alternatives

- **Keep the approval and call it "Done":** one more click that changes nothing.
- **Ask "Did you send it?":** useful once there are reminders. Until then, nothing would use the answer.
- **Save changes to the email:** needs a new endpoint for text that people send from elsewhere.

## Consequences

- With an account, nothing records whether anyone read or used the email.
- If the app sends emails for clients one day, the approval must come back for them.
- An open check page now uses one of the live streams while the app works. If all are taken, it refreshes by itself, as before.
