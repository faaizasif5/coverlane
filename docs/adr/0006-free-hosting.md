# 6. Free hosting with the API and worker in one container

Status: accepted, 2026-12-22

## Context

The budget is $0. Render's free plan has no background workers, and its free web services sleep after 15 minutes without inbound traffic. Limits below were checked on 2026-12-22.

## Decision

| Part | Host | Limits that matter |
|---|---|---|
| Frontend | [Vercel Hobby](https://vercel.com/docs/plans/hobby) | Personal, non-commercial use |
| API and worker | [Render Free](https://render.com/docs/free) | 0.1 CPU, 512 MB, 750 hours a month, about one minute to wake |
| Database, auth, files | [Supabase Free](https://supabase.com/pricing) | 500 MB database, 1 GB files, no backups, pauses after a week of low activity |
| CI | GitHub Actions | Free for public repositories |

The API and worker run as separate processes in one container under a small supervisor. They sleep and wake together, and a request that creates a job also wakes the worker. Jobs and leases are in Postgres, so interrupted work resumes after waking.

To soften the limits, the landing page wakes the API on load, the UI shows a "waking up" state, live streams reconnect every few minutes, and a daily check queries the database.

## Alternatives

- **An always-on Oracle free VM:** no sleeping, but we would maintain a server, and idle instances may be reclaimed.
- **Cloud Run:** its free allowance suits short requests better than a polling worker.

- **Other free container hosts,** checked on 2026-12-24: Koyeb, Northflank and Fly.io also want a payment card. Railway's free use ends. A Docker app on Hugging Face needs a paid plan.

## Consequences

- Render wants a payment card even for its free plan. Traffic above 5 GB a month costs money, and we found no way to cap it. The app sends little, but someone could cause traffic on purpose.
- This suits a demo, not production use. Render says so for its free plan.
- Both processes must fit in 512 MB. See the measurement below.
- The image must compile Python files when it is built, or starting takes much longer.
- The API and worker can be deployed as separate services from the same image.

## Measured on 2026-12-22

The API and worker ran together in a `python:3.13-slim` container limited to 512 MB, on a development machine with a local database.

| Measurement | Result |
|---|---|
| Peak container memory over 100 runs, each approved and sent, with constant health checks | 159 MB |
| Time to start at 0.1 CPU, compiled files | API 37 s, worker 45 s |
| Time to start at 0.1 CPU, no compiled files | API 56 s, worker not started when the test stopped |

Start times are from one run each. They exclude the time Render takes to start a container.

Measured again on the same day after the worker began reading PDFs, with recorded LLM replies:

| Measurement | Result |
|---|---|
| Peak container memory, 25 certificates | 243 MB |
| Peak container memory, stopping a hostile 2 KB PDF (ADR 10) | 377 MB |
| Time to read one PDF at 0.1 CPU | 7 s |

## Measured on the real hosts on 2026-12-24

Waking the API after it had slept took 23, 60 and 24 seconds. The first is the answer of `/alive`, the others of `/health`.

One check of a synthetic certificate with the live LLM, and one with a saved reply. Each time is from a single run, and includes waiting for the worker.

| Measurement | Result |
|---|---|
| Certificate read, live LLM | 5.2 s |
| Certificate read, saved reply | 2.6 s |
| Email written, live LLM | 0.8 s |
| Email sent to the test inbox | 1.1 s |
| Continued after a worker crash on purpose | 10 s |

Render shows memory only on its paid plans, so memory on the real host is unmeasured.
