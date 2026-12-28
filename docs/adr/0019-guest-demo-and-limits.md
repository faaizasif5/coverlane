# 19. Guests try saved samples in a demo that is deleted

Status: accepted, 2026-12-23

## Context

A visitor should see the whole workflow within two minutes, without an account. The app also runs on free plans: Groq's daily limit is shared by everyone, and the database may hold 500 MB.

## Decision

**Guests**

- A guest is an anonymous Supabase user, so sessions, token checks and tenant isolation work as for anyone else. The token says that it is a guest's.
- "Try the demo" creates an organization that ends after 24 hours, with one vendor and sample requirements. A guest can neither upload a file nor create a normal organization.
- **Access ends at that time,** even if the demo has not been deleted yet.
- `DEMO_ENABLED` turns the demo on. It is off by default, and both the web app and the API check it.

**Samples**

- The sample certificates are part of the app. A certificate is either an uploaded file or a sample, never both.
- The worker reads the PDF and checks the LLM's reply against it as usual. Only the reply is a saved one, recorded from Groq earlier. The check and its email say so.
- **A sample never stands for a real certificate.** Once a vendor has an uploaded certificate, the dashboard ignores its samples. Samples and uploads are never compared with each other.
- **A sample never calls Groq.** If no saved email fits, for example because someone changed a value, the email uses the fixed wording (ADR 13). The sample with hidden instructions always does: our checks refused what Groq wrote for it.
- Samples are always checked for 1 December 2026, so their results do not change over time.

**Deleting demos**

- The worker runs one database function, `app.delete_ended_demos`, every 10 minutes. It deletes only organizations that have an end, an hour after it, together with their checkpoints and guest accounts. It skips a demo whose check is running.
- The worker still has no permission to delete anything itself.

**Limits**

- A user can upload 10 certificates per UTC day, or as many as `UPLOADS_PER_DAY` says. It was fixed at 5 at first. Samples do not count, and deleting a vendor gives nothing back. The form shows how many are left, and when the next day begins if none is. Groq's free limit is for all users together (ADR 27), so a higher number for each does not make more certificates possible in total.
- A user can check 20 samples per UTC day. They do not use Groq, but everyone shares one worker and one small database.
- A failed check can be tried again 3 times. Otherwise retries would get around the limit on uploads.
- There can be 200 demos at once.
- If Groq asks us to wait longer than 10 minutes, its daily limit is used up. The check then fails at once and says so, instead of trying again.

## Alternatives

- **Our own guest cookie:** a second kind of session to secure.
- **Call Groq for samples too:** a few visitors could use up the day's limit for everyone.
- **Copy the sample files for each guest:** more to store and to delete.
- **Supabase Cron deletes demos:** also works while the API sleeps, but our tests and local databases do not have it, and access has ended by then anyway.

## Consequences

- If the extraction prompt or PDF text changes, the saved replies must be recorded again. A test fails until then.
- Groq does not document how to tell its daily limit from its limit per minute. The 10 minutes are our own estimate.
- Supabase allows 30 new guests an hour per IP address by default, and it sees only the web server's address. That limit is higher locally. Before deployment, it needs a higher limit with a bot check.
- One person could open all 200 demos until they end. The bot check helps against this too.
- A guest who signs in starts with an empty workspace. Nothing moves over from the demo.
