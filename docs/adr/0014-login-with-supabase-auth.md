# 14. Login with Supabase Auth, checked by our API

Status: accepted, 2026-12-23

## Context

Every endpoint must know which organization the caller belongs to. If the caller could send that ID, one organization could read another's data.

## Decision

- **Supabase Auth signs users in.** The Next.js server talks to it and keeps the session in cookies that page scripts cannot read.
- **The browser calls neither the API nor Supabase.** The Next.js server calls the API with the user's access token.
- **The API checks each token itself** with Supabase's public keys: signature (ES256 only), issuer, audience and expiry. It keeps the keys in memory for five minutes.
- **The organization comes from our own table,** `organization_members`, by the verified user ID and under row-level security. A user has one organization.
- **Until Phase 4 there is one sample account,** which exists only on a developer's computer. Open sign-up is off. ADR 18 lets people create accounts.

| Situation | Response |
|---|---|
| No token, or one that is invalid or expired | 401 |
| Valid user without an organization | 403 |
| Supabase's public keys cannot be loaded | 503 |

## Alternatives

- **The browser calls the API directly:** one step fewer, but page scripts could read the token, and the API would have to accept requests from other sites.
- **The API asks Supabase about every token:** notices a sign-out at once, but adds a network call to every request.
- **The organization ID inside the token:** saves a query, but a change would apply only after the token is renewed.

## Consequences

- An access token works until it expires, even after its user signs out.
- `organization_members` has no foreign key to Supabase's `auth.users`, because databases that we build only from our migrations do not have it. Deleting a user must also delete the membership.
- While Supabase Auth is down, a user whose session needs renewing sees an error after about ten seconds: five in the proxy and five in the page. They are not signed out.
- Supabase limits sign-in attempts per IP address, and it sees only the address of the Next.js server. Before deployment, all users must not share one limit.
- Files and live updates also have to pass through the Next.js server, or need a decision of their own.
