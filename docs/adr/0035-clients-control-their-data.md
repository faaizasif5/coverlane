# 35. Clients delete their own data and send their own emails

Status: accepted, 2026-12-28. The approval by people with an account was replaced by ADR 39.

## Context

People with an account upload real certificates. Until now, they had to write to us to get anything deleted, and an approved email only reached a test inbox. The live database has no backups, and our storage key can delete every organization's files.

## Decision

**Deleting**

- **A person can delete a vendor** with its checks, files and emails, or their **whole workspace with their account**. The app asks first. For the workspace, they also type the company's name. Neither can be undone.
- **Files go first, then the rows.** The database function `app.delete_vendor` or `app.delete_workspace` answers with the files that are still there. The API deletes them, names them, and asks again. Only then are the rows deleted. So a failure never leaves a file that no row knows of, trying again finishes the job, and no lock is held while storage answers.
- **The database decides whose data it is:** from the organization or the user of the transaction, never from an ID that our code passes for them. The API's role still has no permission to delete rows itself.
- **While a check is running, nothing is deleted.** Its worker saves progress without holding its lease, and would leave some behind. The app says so and asks the person to try again in a minute. A check that only waits is held back for two minutes, so that it cannot start between its file and its rows.
- **Deleting everything again also succeeds,** because the first answer can get lost.
- **Checks of a deleted vendor still count for the day's limits.** Otherwise deleting would give back uploads, and everyone shares one LLM quota. `app.deleted_checks` keeps only who started a check, when, and whether it was a sample. Rows of earlier days are removed at the next deletion.
- Guests can delete a vendor, but not the workspace, which ends by itself (ADR 19).

**Emails**

- **People with an account send an approved email themselves,** with "Copy text" or "Open in email app". The page says so before and after they approve. Email apps cut off long links, so a long email can only be copied.
- **An email about a sample is not offered for sending.** Its certificate is made up, but the vendor can be real.
- Approval, the outbox and the test inbox work as before (ADR 5). Guests still see the test inbox.
- "Break it" is only for guests (ADR 20). The API decides that.

## Alternatives

- **Mark rows as deleted and remove them later:** a mistake could be undone, but "deleted" would not be true at first, and every query would need another filter.
- **`on delete cascade`:** less to write, but then any deletion in the wrong place takes much more with it.
- **Send emails through a provider:** needs a domain and rules for abuse and bounces. It fits behind the same interface later.

## Consequences

- If someone uploads or decides in another tab in the second between the files and the rows, that check can still stop the deletion. The files are then gone, and trying again removes the rows.
- A new table must be added to `app.delete_organizations`, and to `app.delete_vendor` if it holds a vendor's data. A test fails until then.
- We do not know whether a person really sent an email.
- A file whose rows could not be saved (ADR 15) is not found by a deletion either.
- Someone who is signed in on a second device can still use that session for up to an hour after deleting their account. It shows nothing, but could create a new, empty workspace that nobody can open later.
- A deleted account can be created again on the same day, with a fresh upload limit.
