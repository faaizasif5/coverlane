# 28. Apply migrations to the live database after a release

Status: accepted, 2026-12-25

## Context

Someone had to apply each migration to the live database by hand, before merging the release. That is easy to forget, and the new API would then run on an old database. For v0.6.0, the command also failed at first, because of the connection from the owner's computer.

## Decision

- **CI's `migrate` job applies new migrations on every push to `main`.** Render and Vercel publish a commit only after all its checks passed, so a new version starts after the database is ready. If the job fails, both keep the old one.
- **The owner's merge is the approval.** The release pull request names each new migration and says if it deletes or rewrites data.
- **The job starts at once.** The release pull request already ran the tests on the same files. We also could not confirm that a job which waits for others is visible to the hosts from the start.
- **The password is a secret of the GitHub environment `production`,** which only `main` can use. Only the step that applies the migrations gets it, after everything is installed.
- **The job shows only known harmless lines, and only the code of a database error.** The logs of a public repository are public, and Postgres quotes customers' data in its errors.
- **The connection needs `sslmode=verify-full`,** as everywhere else (ADR 23).

## Alternatives

- **By hand:** no password at GitHub, but it depends on one person's memory and computer.
- **A button to approve each run:** one more look at what the merge already approved, and a release would wait until someone presses it. For private repositories, GitHub's free plan does not offer it.
- **Supabase's own GitHub connection:** no password at GitHub either, but we do not know whether Render would wait for it. It would also apply the storage settings of `supabase/config.jsonc`, which are for a developer's computer.

## Consequences

- **The password can change everything in the database.** Whoever can push to `main` could use it. Branch protection matters more now.
- **A migration must work with the version that is still running.** The database changes first. The web app and the API follow, usually minutes apart, so a new web app must also work with the old API.
- **A migration that deletes data runs without another question,** and the live database has no backups.
- **Vercel waits only for the jobs that its settings name.** The [guide](../deploy.md) says how to add or rename one.
- If the repository becomes private, GitHub's free plan ignores the environment. The job then fails and says what is missing. The [guide](../deploy.md) says what to change.
