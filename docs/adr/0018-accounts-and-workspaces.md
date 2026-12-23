# 18. People create their own account and workspace

Status: accepted, 2026-12-23

## Context

Until now there was one sample account. Anyone should be able to sign up, but the API's database role cannot add organizations or memberships, and it should stay that way (ADR 4). The browser must still never hold a token that page scripts can read (ADR 14).

## Decision

**Signing up**

- People sign up with Google or with an email address and a password. Each is off unless its setting is on: `GOOGLE_SIGN_IN_ENABLED` and `EMAIL_SIGN_UP_ENABLED`. When off, the page and its action both refuse.
- Google and confirmation emails return to one route, `/auth/callback`. It swaps a one-time code for a session, on our server. The code works only in the browser that asked for it.
- That route always continues to the dashboard. It takes no address from the link, so nobody can use it to send people to another site.
- `SITE_URL` says where to return to. The request's own host name is not trusted.
- An email address must be confirmed. Signing up with one that already has an account shows the same page as any other.

**Creating a workspace**

- A user without an organization is asked for their company's name. Certificates must name it as their holder.
- One database function, `app.create_workspace`, creates the organization, the membership and the first requirements together. It takes the user from the transaction, which the API sets from the verified token. Only the API may run it.
- A user still has one organization. The database enforces this, so two requests at once cannot create two.

**Changing requirements**

- Saving adds a version (ADR 12). The request names the version it is based on, and is refused if there is a newer one.

## Alternatives

- **Let the API's role insert organizations and memberships:** simpler, but one mistake in our code could then add a user to someone else's organization.
- **A database trigger on new Supabase users:** no extra step, but there is no company name yet, and it would tie our tables to Supabase's.
- **Take the company name from the email address or the Google profile:** often wrong, and a wrong name makes every certificate fail.

## Consequences

- With Google or a confirmation link, the browser visits Supabase for a moment on its way back. It never gets a token there, only the one-time code.
- A confirmation link opened in another browser confirms the address, but the person then has to sign in.
- Our settings only control our own pages. A hosted Supabase project has its own switches for Google and email sign-up, and they must match.
- There is no password reset yet. It has to exist before email sign-up is turned on for real users.
- Local Supabase cannot replace Google with a stand-in, so Google sign-in is proven only once it has real credentials, in Phase 5.
- Changing the company's name also affects checks whose rules have not run yet (ADR 12).
