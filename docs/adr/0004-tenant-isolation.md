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
| Worker claiming jobs | A policy on `jobs` granted only to the worker role. The claimed job then sets the organization. |
| Checkpoints | Private schema, granted only to the worker role |
| File storage | Its key bypasses RLS, so paths come only from rows already read under RLS |

Composite foreign keys on `(organization_id, id)` prevent references across tenants.

Migrations are plain SQL run by the Supabase CLI. The one exception is LangGraph's own `setup()`, which creates its checkpoint tables as an explicit deploy step.

## Alternatives

- **Filters in application code only:** one forgotten filter leaks data.
- **A schema or database per tenant:** stronger separation, but migrations and temporary demo workspaces become costly.

## Consequences

- Every query runs inside a transaction that sets the organization.
- Tests must cover connection reuse, where a setting could leak between requests.
- LangGraph upgrades may change its tables, so they need review like a migration.
