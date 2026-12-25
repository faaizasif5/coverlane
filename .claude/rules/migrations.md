---
paths:
  - "supabase/migrations/**/*.sql"
---

# Migrations

- Never edit a migration that is on `dev`. Add a new one, with a newer timestamp than every other.
- A merge to `main` applies it to the live database at once, while the old version still runs (ADR 28). It must work with both: add first, and remove in a later release.
- It must be able to run in a transaction, so no `create index concurrently`. A failure then leaves nothing behind.
- Say in the pull request if it deletes or rewrites data. The live database has no backups.
- Create tables in the `app` schema, never `public`.
- Roles belong to the whole server, so create them only if they are missing. Never put a password in a migration.
- Every tenant-owned table has `organization_id not null`, row-level security enabled and forced, and policies for each role that uses it.
- Reference other tenant tables with a composite foreign key on `(organization_id, id)`.
- Grant each role only what it needs. Nothing is granted to `anon` or `authenticated`.
- Index every foreign key and every column a policy filters on.
- Functions marked `security definer` set `search_path = ''` and are granted to one role.
- Add the new table's grants to `test_schema.py` and a row to `tenants.py`. The isolation tests then cover it.
