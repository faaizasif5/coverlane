# 21. Wait for a sleeping API, and check for bots before a demo

Status: accepted, 2026-12-24

## Context

The free host puts the API to sleep after 15 minutes without visitors, and waking it can take about a minute (ADR 6). A request gives up after five seconds, so the first visitor would only see errors.

Anyone can open a demo without an account. A script could open all 200 at once, and Supabase cannot tell guests apart by address (ADR 19).

## Decision

**Waking up**

- The landing page asks our own web server whether the API answers. Asking also wakes it. The page asks every three seconds for up to three minutes, then offers to try again.
- "Try the demo" can be pressed at once. It waits, then opens the demo.
- A page that could not load its data waits in the same way, and then reloads the data **once**. If that fails too, something else is wrong, and it says so.

**Bot check**

- Cloudflare Turnstile checks visitors before a new guest account. It is free, and shows something only if the visitor has to act.
- The browser gets a token from Cloudflare. Our server passes it on, and **Supabase checks it** with the secret key. Neither the web app nor the API has that key.
- `TURNSTILE_SITE_KEY` turns the check on in the web app. Supabase has its own switch, and both must match.
- Cloudflare's script loads only when someone opens a new demo. Our server decides that, so a visitor who already has a session needs no check.
- If the check takes longer than three seconds, the page says what it is waiting for. On the live site, one check took about 37 seconds on 2026-12-24.

## Alternatives

- **An outside service that keeps the API awake:** no waiting, but it uses nearly all free hours, and the host may suspend services with much traffic to an outside database.
- **Our own limit on demos per address:** easy to get around, and everyone in one office would share it.
- **hCaptcha:** Supabase supports it too, but we did not need a second option.

## Consequences

- The first visitor after a quiet time still waits.
- `/api-status` is public. It answers only whether the API is available.
- Supabase's switch covers emailed links and passwords as well. If either is used on the hosted project, its form needs the bot check first. Google sign-in does not go through that check.
- Someone who blocks Cloudflare cannot open a demo. The page says so, and signing in still works.
- The browser tests use a stand-in for Cloudflare's script, so they need no internet. On 2026-12-24 we also tried the real script with Cloudflare's test keys against local Supabase: one token was accepted, and one was refused.
