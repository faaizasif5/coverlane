# Coverlane

**Catch insurance gaps before work starts.**

General contractors must confirm that each subcontractor is insured before work starts. Coverlane reads the insurance certificate, compares it with the company's requirements, and drafts the follow-up email. A person confirms what was read and approves every email.

**[Open the live app](https://coverlane-beta.vercel.app)**

![The review screen: a certificate with a highlighted value on the left, and the fields to confirm on the right](frontend/src/app/review-screen.png)

It is a portfolio project. Every company, certificate and policy in it is invented, and its emails only reach a test inbox inside the app.

## Try it

1. Open the [live app](https://coverlane-beta.vercel.app) and choose **Try the demo**. It needs no account. After a quiet time, the first visit can take a minute, because the free host puts the app to sleep.
2. Check the sample **Expired policy**. Compare the fields with the document, then approve the email.
3. Choose **See each step, or break it**, and start **The worker crashes**. The crash is simulated, but the recovery is real: the run continues where it stopped.
4. Check **Corrected certificate** to see what it fixed, or **Hidden instructions**, which tries to talk the AI into a wrong result.

Samples use AI replies that we saved earlier from the real model, so they never use up the AI quota. Everything else runs live. The demo is deleted after 24 hours. With a Google account, you can also upload your own synthetic PDFs, which the AI reads live. Please never upload a real certificate.

![The overview: one vendor with issues found, one with no issues found, and one not checked yet](docs/images/overview.png)

## What it does

```mermaid
flowchart TD
    upload[Upload a certificate or pick a sample] --> extract[AI lists each field with its place in the document]
    extract --> verify[Code confirms each value against the document]
    verify --> confirm{{A person confirms or corrects the fields}}
    confirm --> rules[Code applies eight rules]
    rules -->|No issues found| finish[Finish]
    rules -->|Issues found| draft[AI drafts an email, and code checks its facts]
    draft --> approve{{A person approves, edits or rejects it}}
    approve -->|Rejected| finish
    approve -->|Approved| send[Send to the test inbox, exactly once]
    send --> finish
```

"No issues found" is a request to review, not a promise. A certificate alone does not prove coverage.

## How it works

```mermaid
flowchart LR
    browser[Browser] --> web
    browser -.->|Bot check| turnstile[Cloudflare Turnstile]
    subgraph Vercel
        web[Next.js web app]
    end
    subgraph Render[Render, one container]
        api[FastAPI]
        worker[Worker with LangGraph]
    end
    subgraph Supabase
        auth[Sign-in]
        db[(Postgres: data, job queue, checkpoints)]
        files[Private file storage]
    end
    web --> api
    web --> auth
    api --> db
    api --> files
    worker --> db
    worker --> files
    worker --> groq[Groq LLM]
```

The API saves an upload and its job in one transaction. The worker claims jobs from Postgres, runs the workflow, and saves its place after every step. While it waits for a person, no process is kept busy.

These choices matter most:

- **A crash never sends an email twice.** Each approval has one idempotency key, and the inbox refuses a second email with the same key. Tests kill the real worker before approval, after approval, and between sending and saving. ([ADR 2](docs/adr/0002-postgres-job-queue.md), [3](docs/adr/0003-langgraph-state.md), [5](docs/adr/0005-email-outbox.md))
- **The AI never decides whether a requirement is met.** It lists values and where they are. Code confirms them against the document and applies the rules, and a person confirms every field before that. ([ADR 9](docs/adr/0009-person-confirms-extraction.md), [12](docs/adr/0012-requirements-and-name-matching.md))
- **Documents are untrusted.** Each PDF is read in its own process with time and memory limits, and without any key. Text inside it is data, never an instruction. ([ADR 10](docs/adr/0010-read-pdfs-in-a-separate-process.md))
- **The AI's emails are checked too.** Code refuses a draft that leaves out one of the facts or adds an amount, a date or a link, and then uses fixed wording. It cannot judge meaning, so a person still approves every email. ([ADR 13](docs/adr/0013-llm-drafts-are-checked-by-code.md))
- **Companies cannot see each other's data.** Both the queries and Postgres row-level security enforce it, and the app's database roles cannot turn that off. ([ADR 4](docs/adr/0004-tenant-isolation.md))
- **You can break it on purpose.** The demo makes a step fail once, and the normal code recovers. Only the wait after a crash is shorter than usual. ([ADR 20](docs/adr/0020-break-a-run-on-purpose.md))

![The steps of a run that continued after a simulated worker crash](docs/images/recovered-run.png)

## Measured results

**On real certificates, 59% of the fields were correct without a person.** That is not good enough to skip the person, so someone confirms every certificate. We tested the version before v0.7.0 on 2026-12-25 with 10 public certificates that it had never read. Six are scans.

| Result | Text only (240 fields) | With the picture (240 fields) |
|---|---|---|
| Correct value, or correctly not stated | 117 (49%) | 141 (59%) |
| Filled in for a person to check, and right | - | 64 |
| Filled in for a person to check, but wrong | - | 11 |
| Left empty for a person | 102 | 23 |
| Reported missing, but stated | 19 | 0 |
| Wrong value shown as read | 2 | 1 |

Scans are the hard part: 42% correct, compared with 84% on the other four. A second test with ten other scans got 50% correct and showed no wrong value as read. Since v0.7.0, the app also finds the form's boxes by their usual places. On ten more certificates, only one of them a scan, that got 80% correct instead of 67%, again with no wrong value shown as read. On ten more scans, v0.7.0 got 58% correct and showed three wrong values as read, all on one certificate. The live app has read the picture since 2026-12-25, as far as Groq's free limit allows. After that, it reads only the text. [What fails and why](docs/evals.md)

**On our own synthetic certificates,** which have simple layouts, 638 of 696 fields were correct (91.7%), 11 contradictions were rightly left to a person, 47 fields were left to a person without need, and no wrong value was accepted. This says nothing about real ones.

On the real hosts on 2026-12-24, reading one certificate took 5.2 seconds and writing one email 0.8 seconds, each measured once. Waking the sleeping API took 23, 60 and 24 seconds. [All measurements](docs/adr/0006-free-hosting.md)

## Known limitations

- **It does not read real certificates well enough to skip the person.** The tests above are small, and two of them found wrong values that looked certain. If a scanner cut off the edge of a page, a limit of $500,000 can be read as $500.
- **Only PDFs with real text work.** Scans without text and filled-in PDF forms are refused with a message. Scans with recognized text are accepted, but that text often has mistakes, and it must confirm what the AI reads in the picture.
- **Emails are never really sent.** They go to a test inbox.
- **It is a demo, not a service.** It runs on free plans that sleep, without backups or monitoring. One worker handles one check at a time, and all users share one free AI quota.
- **Memory on the real host is unmeasured,** because the free plan does not show it. In a local test on 2026-12-22, before the final container was built, the API and worker used at most 377 MB of 512 MB.
- **The demo was never timed with a person.** The goal is to run, break and recover a sample in under two minutes. Only a script has done that so far.

## Run it locally

You need [Docker](https://docs.docker.com/get-started/get-docker/) (running), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [pnpm 11](https://pnpm.io/installation).

You also need a free [Groq API key](https://console.groq.com). Turn on Zero Data Retention in its data controls, then copy `.env.example` to `.env` and set `GROQ_API_KEY`.

```sh
pnpm dev
```

This installs dependencies, starts Postgres, Supabase Auth and Supabase Storage, applies database migrations, and starts the API, the worker and the web app. The first run also downloads Python, Node and the Supabase images, so it takes several minutes.

- Web app: <http://localhost:3000>. "Try the demo" needs no account. To upload certificates, sign in: enter any email address to create an account. Or choose "Use a password" for `sam@example.com` with `sample-password`, a sample account that exists only on your computer.
- Emails with sign-in links: <http://localhost:54324>. They never leave your computer.
- API docs: <http://localhost:8000/docs>

Press Ctrl+C to stop the apps. Supabase keeps running until you run `pnpm exec supabase stop`.

## Commands

| Command | Purpose |
|---|---|
| `pnpm check` | Run every format, lint, type, test, build and license check. Needs Postgres running. |
| `pnpm e2e` | Complete the whole workflow in a real browser, with recorded LLM replies. Needs Docker, and `pnpm --filter frontend exec playwright install --only-shell chromium` once. |
| `pnpm container:test` | Build the container for the API and worker, and run it as the host does. Needs Docker and Postgres running. |
| `pnpm eval` | Measure extraction and email drafts on synthetic certificates with live Groq calls. Takes several minutes and uses at least half of the free daily limit. |
| `pnpm api:types` | Regenerate the web app's API types after changing the API |

## Documentation

- [Specification](docs/spec.md)
- [Delivery plan](docs/plan.md)
- [Deployment](docs/deploy.md)
- [Architecture decisions](docs/adr/)
- [Eval results](docs/evals.md)
- [Changelog](CHANGELOG.md)
