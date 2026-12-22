---
paths:
  - "supabase/migrations/**/*.sql"
---

# Migrations

- Never edit a migration that is on `dev`. Add a new one.
- Every tenant-owned table has `organization_id not null`, row-level security enabled and forced, and policies for each role that uses it.
- Reference other tenant tables with a composite foreign key on `(organization_id, id)`.
- Grant each role only what it needs. Nothing is granted to `anon` or `authenticated`.
- Index every foreign key and every column a policy filters on.
- Functions marked `security definer` set `search_path = ''` and are granted to one role.
- Add a test that a second organization cannot read or write the new table.
