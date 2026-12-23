# 15. Certificates in Supabase Storage, uploaded through our API

Status: accepted, 2026-12-23

## Context

Certificates are customer data. The API saves them and the worker reads them, possibly on different computers, so a local folder is not enough. The key that a server uses for Supabase Storage bypasses row-level security (ADR 4).

## Decision

- **One private bucket,** `certificates`, that accepts only PDFs of up to 4 MB. Vercel accepts request bodies of up to 4.5 MB by default, and form data adds a little.
- **Files go through the Next.js server and the API,** like every other request (ADR 14). The API checks the caller, the vendor, the size and the start of the file before saving it.
- **The API creates each path:** `<organization ID>/<random ID>.pdf`. The worker reads paths only from rows of the job's organization. A path never comes from a caller.
- **The file is saved before the rows that point to it,** so a run never points to a file that was not saved. If the rows are refused, the API tries to delete the file. If the database connection was lost, the rows may have been saved, so the file stays.
- **Only the API and the worker get the Storage key,** never the web server or the browser.
- **File names are not kept,** because they can contain personal data.

## Alternatives

- **The browser uploads straight to Storage:** saves our servers some work, but needs signed links and a second check of every file afterwards.
- **Policies on Storage's tables with the user's own token:** the database would enforce isolation for uploads. The worker has no user, so it would still need a key that bypasses them.
- **Files in Postgres:** one transaction for everything, but the free plan has 500 MB for the whole database.

## Consequences

- A file that nothing uses can stay in the bucket. Nobody can reach it through the app.
- Storage answers a missing file with status 400, and a wrong key looks like a missing bucket. Our code reads the error code in the reply, and only `NoSuchKey` counts as a missing file.
- A hosted project needs the same bucket. `supabase seed buckets --remote` creates it.
