# 4. Tenant isolation through a restricted role and RLS

Status: accepted, 2026-12-22

## Context

A missing filter in one query must not expose another organization's data. Supabase's service-role connection bypasses row-level security (RLS), so using it in the backend would remove that safety net.

## Decision

The API and the worker connect as separate Postgres roles, and neither can bypass RLS. Each transaction sets the current organization with a transaction-local setting, and policies compare it to `organization_id`. If it is not set, no rows match.

| Path | Protection |
|---|---|
| Browser to Supabase | Auth only. The Data API is turned off. |
| API and worker to Postgres | Restricted roles, RLS, organization set per transaction, and explicit filters in queries |
| Finding a user's organization | A policy on `organization_members` that matches the verified user ID, set the same way |
| `organizations` | A policy on its `id`, since it has no `organization_id` |
| Creating a workspace, removing expired demo workspaces | Narrow database functions, each granted only to the role that needs it |
| Worker claiming jobs | Policies on `jobs`, granted only to the worker role, that apply only while no organization is set. The claimed job then sets the organization. |
| Checkpoints | Private `langgraph` schema, granted only to the worker role. The tables have no organization column, so RLS cannot separate them. They hold run IDs, step names and routing outcomes, never customer data. |
| File storage | Its key bypasses RLS, so paths come only from rows already read under RLS |

Composite foreign keys on `(organization_id, id)` prevent references across tenants. Tables live in a private `app` schema, because Supabase grants its public roles access to new tables in `public`.

Migrations are plain SQL run by the Supabase CLI, including LangGraph's checkpoint tables. We copy them from its `setup()` instead of running it, so there is one way to change the database and the app never needs an owner's connection.

## Alternatives

- **Filters in application code only:** one forgotten filter leaks data.
- **A schema or database per tenant:** stronger separation, but migrations and temporary demo workspaces become costly.

## Consequences

- Every query runs inside a transaction that sets the organization.
- Tests must cover connection reuse, where a setting could leak between requests.
- LangGraph upgrades may change its tables. A test compares ours with the installed version, and a difference needs a new migration.
