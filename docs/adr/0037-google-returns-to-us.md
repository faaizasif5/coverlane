# 37. Google sends people back to our own address

Status: accepted, 2026-12-28

## Context

Google's page says where it sends people back to, until it has verified an app's brand. That was our Supabase project, so it said "to continue to PROJECT.supabase.co", which can look like a scam. We looked first: with an address of our own, the page shows our own.

## Decision

- **Google sends people back to `/auth/google` on our site.** Our server swaps the one-time code for Google's proof of who the person is, and gives it to Supabase with `signInWithIdToken`. Supabase checks the proof and creates the session, as before.
- **A way back works once, for ten minutes, and only in the browser that started.** Three random values are in a cookie that page scripts cannot read. They are Google's `state`, the `nonce`, which Supabase compares with the proof, and the PKCE verifier. The cookie is deleted before anything else happens.
- **The web app gets the ID and the secret of our app at Google.** If one is missing, signing in with Google is not offered.
- **No new library.** It is one address and one request, in `lib/google.ts`.
- `/auth/callback` now finishes only emailed links. The rules of ADR 18 hold for both: the address comes from `SITE_URL`, and nobody chooses where they lead.

## Alternatives

- **A custom domain in Supabase:** no code, but it needs a paid plan and a domain.
- **Google's own button, which gives the proof to the page:** less code on the server, but it loads Google's script and puts the proof into the page, against ADR 14.
- **Only verify the brand:** Google asks for proof that we own every address that is used, and we do not own Supabase's.

## Consequences

- Google shows `coverlane-beta.vercel.app`, not the name or the logo. That needs the verification, and probably a domain of our own.
- The secret is in two places, Supabase and Vercel. Both must change together.
- No automatic test signs in for real, because that needs Google. A person has to try it after a release that touches it. Supabase finds accounts by Google's ID of the person, in the same way for both ways of signing in, so people keep theirs. We read this in its source code.
- The bot check (ADR 21) does not apply to this call in Supabase. We read this in its source code too.
