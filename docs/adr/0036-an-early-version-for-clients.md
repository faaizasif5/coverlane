# 36. An early version for clients, beside the demo

Status: accepted, 2026-12-28

## Context

The site called itself a demonstration and asked people not to upload real certificates. But it is meant for real ones, and clients are going to try it with their own. Since ADR 35, they can delete their data and send their emails themselves.

## Decision

- **Two kinds of visitors.** The demo stays as it is: samples only, no account, deleted after 24 hours. People with an account upload their own certificates, and the texts now invite them to.
- **The site calls itself an early version.** No page asks for made-up certificates. The upload form asks for certificates that the person may share, and says that an outside AI service reads them.
- **The privacy page says what could surprise a client:** the AI service gets the text as it is, a person's name can stay visible in the picture, there are no backups yet, and where to delete everything.
- **A short page with terms** says that the app can change, stop or lose data, that it can be wrong, and that it is not insurance or legal advice. The sign-in page links to both. A lawyer has not checked them.
- **What the demo shows stays marked as made up.**

## Alternatives

- **A separate site for clients:** clearer, but twice the hosting and setup for the same app.
- **Keep asking for made-up certificates until there are backups:** safer, but nobody can judge the app without their own certificates.
- **A box to tick for the terms at sign-in:** a clearer yes, but it needs a stored record of who agreed to which version. Worth it once a lawyer has written them.

## Consequences

- Real data is in a database without backups. A fault can lose it, and clients must keep their originals.
- Vercel's Hobby plan is only for personal or non-commercial use, and Vercel can remove a site from it. `docs/deploy.md` says so.
- Everyone shares one daily AI quota. If many clients upload on the same day, some are asked to try again later.
- A test reads every page outside the app and fails if one calls itself a demonstration again or asks for made-up certificates.
