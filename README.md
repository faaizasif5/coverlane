# Coverlane

**Catch insurance gaps before work starts.**

Coverlane checks subcontractors' insurance certificates against an organization's requirements, flags issues, and drafts a follow-up email for a person to approve. Built with LangGraph, FastAPI and Next.js.

**Status:** in development. The whole workflow runs in the web app. You sign in with an emailed link, name your company and set your requirements. You add a vendor and upload its certificate, and a worker reads it with an LLM. You confirm or correct the fields next to the PDF, which highlights where each value was found. Eight rules then compare them with the organization's requirements. If there is an issue, the LLM drafts an email, which you edit and approve or reject. An approved email goes to a fake inbox. You can follow each step live. In the demo, you can also make a step fail on purpose and watch the run recover. The dashboard shows which vendors have issues or a policy that expires soon, and a corrected certificate shows what it fixed. [What we measured](docs/evals.md)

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
