# 18. People create their own account and workspace

Status: accepted, 2026-12-23

## Context

Until now there was one sample account. Anyone should be able to sign up, but the API's database role cannot add organizations or memberships, and it should stay that way (ADR 4). The browser must still never hold a token that page scripts can read (ADR 14).

## Decision

**Signing in**

- People sign in with Google or with a link that we email them. Both create an account for someone new, so there is no separate sign-up page. Each is off unless its setting is on: `GOOGLE_SIGN_IN_ENABLED` and `EMAIL_SIGN_IN_ENABLED`. When off, the page and its action both refuse. A return route refuses too when its way is off.
- **Nobody chooses a password.** Only the local sample account has one, and `PASSWORD_SIGN_IN_ENABLED` turns that way in on for development.
- Google and emailed links return to one route, `/auth/callback` (Google has its own since ADR 37). It swaps a one-time code for a session, on our server. The code works only in the browser that asked for it.
- That route always continues to the dashboard. It takes no address from the link, so nobody can use it to send people to another site.
- `SITE_URL` says where to return to. The request's own host name is not trusted.
- The answer is the same whether or not an address has an account.

**Creating a workspace**

- A user without an organization is asked for their company's name. Certificates must name it as their holder.
- One database function, `app.create_workspace`, creates the organization, the membership and the first requirements together. It takes the user from the transaction, which the API sets from the verified token. Only the API may run it.
- A user still has one organization. The database enforces this, so two requests at once cannot create two.

**Changing requirements**

- Saving adds a version (ADR 12). The request names the version it is based on, and is refused if there is a newer one.

## Alternatives

- **An email address and a password:** we built this first. A stranger could sign up with someone else's address, and Supabase kept the stranger's password after the real owner confirmed the address. We reproduced it. It also needs a password reset.
- **Let the API's role insert organizations and memberships:** simpler, but one mistake in our code could then add a user to someone else's organization.
- **A database trigger on new Supabase users:** no extra step, but there is no company name yet, and it would tie our tables to Supabase's.
- **Take the company name from the email address or the Google profile:** often wrong, and a wrong name makes every certificate fail.

## Consequences

- With an emailed link, and until ADR 37 with Google, the browser visits Supabase for a moment on its way back. It never gets a token there, only the one-time code.
- A link opened in another browser signs nobody in. The person asks for a new one there.
- Some mail systems open links to check them. That uses up a link before the person clicks it.
- Signing in by email needs a working mail service every time, not only once.
- Our settings only control our own pages. A hosted Supabase project has its own switches for Google and email, and they must match.
- Local Supabase cannot replace Google with a stand-in, so Google sign-in is proven only once it has real credentials, in Phase 5.
- Changing the company's name also affects checks whose rules have not run yet (ADR 12). The vendor page can then list the certificate holder as fixed, although only our own name changed. It has no note for this, unlike for changed requirements.
- Only the newest attempt to sign in counts. Until ADR 37, starting with Google also made an emailed link that was still waiting useless.
