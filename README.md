# Coverlane

**Catch insurance gaps before work starts.**

General contractors must confirm that each subcontractor is insured before work starts. Coverlane reads the certificate of liability insurance (ACORD 25), compares it with the company's requirements, and drafts the follow-up email. A person confirms what was read and decides on every email.

**[Open the live app](https://coverlane-beta.vercel.app)**

![The review screen: a certificate with a highlighted value on the left, and the fields to confirm on the right](frontend/src/app/review-screen.png)

This is an early version. You can try it with made-up samples, or sign in and check your own certificates.

## Try it

1. Open the [live app](https://coverlane-beta.vercel.app) and choose **Try the demo**. It needs no account. After a quiet time, the first visit can take a minute, because the free host puts the app to sleep.
2. Check the sample **Expired policy**. Compare the fields with the document, then approve the email.
3. Choose **See each step, or break it**, and start **The worker crashes**. The crash is simulated, but the recovery is real: the run continues where it stopped.
4. Check **Corrected certificate** to see what it fixed, or **Hidden instructions**, which tries to talk the AI into a wrong result.

Samples use AI replies that we saved earlier from the real model, so they never use up the AI quota. Everything else runs live. The demo is deleted after 24 hours.

To check your own certificates, sign in with Google. The AI then reads each PDF live, and you send the email from your own email app if you like. You can delete a vendor, or everything with your account. Every company and certificate in the demo is invented.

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
    draft -->|With an account| finish
    draft -->|In the demo| approve{{A person approves, edits or rejects it}}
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
- **The AI's emails are checked too.** Code refuses a draft that leaves out one of the facts or adds an amount, a date or a link, and then uses fixed wording. It cannot judge meaning, so a person approves or sends every email. ([ADR 13](docs/adr/0013-llm-drafts-are-checked-by-code.md))
- **Companies cannot see each other's data.** Both the queries and Postgres row-level security enforce it, and the app's database roles cannot turn that off. ([ADR 4](docs/adr/0004-tenant-isolation.md))
- **You can break it on purpose.** The demo makes a step fail once, and the normal code recovers. Only the wait after a crash is shorter than usual. ([ADR 20](docs/adr/0020-break-a-run-on-purpose.md))

![The steps of a run that continued after a simulated worker crash](docs/images/recovered-run.png)

## Measured results

**The app is built to know when it is unsure.** We tested it on 40 real, public certificates that it had never read, in four tests of ten. It read 81% to 88% of the fields correctly. Our code confirmed most of these against the document. The others are filled in and marked "Please check", because they can be wrong: between 12% and 37% of the marked values were. A few fields stay empty.

| Test (240 fields each) | Confirmed by code | Filled in to check, and right | Correct together | Wrong, but looked certain |
|---|---|---|---|---|
| Mostly clean PDFs, one scan | 80% | 8% | 88% | 0 |
| Six scans, four clean PDFs | 59% | 27% | 85% | 1 |
| Only scans, first test | 50% | 38% | 88% | 0 |
| Only scans, second test | 58% | 24% | 81% | 3 |

Percentages are rounded, and each test used the newest version at that time. Four of 960 fields looked certain and were wrong. We fixed the cause of each afterwards, which no new test covers yet. This is why a person confirms every certificate before the rules run. On our own synthetic certificates, which have simple layouts, code confirmed 92% of the fields and accepted no wrong value.

Reading a synthetic certificate from its text took about 5 seconds on the live hosts, measured once. Reading a picture was not timed there. [How we test, what fails and why](docs/evals.md)

**Tests:** more than 1,500 backend tests and 76 browser tests run on every pull request. Some of them kill the real worker in the middle of a run.

## Scope

- **A person stays in the loop.** We would only change that at 90% confirmed fields and no wrong value, on real certificates.
- **It reads one kind of document: certificates of liability insurance (ACORD 25),** as PDFs of up to five pages that contain text. Other documents, longer files, files with very much text, scans without a text layer and filled-in PDF forms are refused with a message.
- **It is an early version.** It runs on free plans without backups or monitoring, so keep your originals. It does not send emails itself: the demo has a test inbox, and people with an account send them from their own email app. When the shared free AI limit is used up, scans are read from their text only, with worse results.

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
