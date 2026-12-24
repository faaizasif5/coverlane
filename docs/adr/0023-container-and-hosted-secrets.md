# 23. One supervised container, and an encrypted database connection

Status: accepted, 2026-12-24

## Context

ADR 6 puts the API and the worker into one free container. That leaves open what happens if only one of them fails, what each may know, and how they reach a database on the internet.

## Decision

- **A small supervisor of our own is the container's main process.** If the API or the worker ends, it stops the other and exits with an error, and Render starts a new container. A container with only half of the app would look healthy.
- **It passes on a request to stop** and waits 20 seconds, because Render kills everything after 30. The worker finishes its job if it can. Otherwise the job continues after its lease ends.
- **Each process gets only its own settings.** The API never sees the Groq key or the worker's database address.
- **A database elsewhere needs `sslmode=verify-full`,** or the app does not start. Without it, someone on the way could pretend to be the database.
- **Render asks `/alive`,** which does not use the database. It restarts a service after a minute of failures, and that cannot repair a database. The web app still asks `/health`.
- **The Dockerfile has no build arguments.** Render offers every setting to the build, secrets included, and an argument could end up in the image.
- **`.dockerignore` lists what may get in,** not what must stay out. A new file is left out by default.
- **Vercel calls `/api/keep-awake` once a day** with a secret. It waits for `/health`, which queries the database.

## Alternatives

- **supervisord or s6:** more to configure than the hundred lines that we need, and both prefer to restart a process quietly instead of failing visibly.
- **A shell script that starts both:** hard to test, and it is easy to lose signals and exit codes.

## Consequences

- Splitting the settings prevents accidents, such as a key in the wrong log. It does not stop code that already runs in the container, because both processes have the same user.
- If one process fails, the other restarts too, and the app is away until both have started.
- The daily call makes it less likely that Supabase pauses the project. Supabase does not promise what counts as activity.
- `pnpm container:test` runs the real image with 512 MB. It needs Docker, so `pnpm check` leaves it out and CI has its own job.
