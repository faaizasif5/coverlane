# Coverlane

**Catch insurance gaps before work starts.**

Coverlane checks subcontractors' insurance certificates against an organization's requirements, flags issues, and drafts a follow-up email for a person to approve. Built with LangGraph, FastAPI and Next.js.

**Status:** in development. The web app only shows whether its API and database are available. Behind it, a worker reads a certificate with an LLM, pauses until a person confirms the fields, checks them against the organization's requirements with eight rules, has the LLM draft an email if there is an issue, pauses for approval, and sends the approved email to a fake inbox. Uploading, confirming and approving have no screen or API yet, so only tests use them. [What we measured](docs/evals.md)

## Run it locally

You need [Docker](https://docs.docker.com/get-started/get-docker/) (running), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [pnpm 11](https://pnpm.io/installation).

You also need a free [Groq API key](https://console.groq.com). Turn on Zero Data Retention in its data controls, then copy `.env.example` to `.env` and set `GROQ_API_KEY`.

```sh
pnpm dev
```

This installs dependencies, starts Postgres, applies database migrations, and starts the API, the worker and the web app. The first run also downloads Python, Node and the Postgres image, so it takes several minutes.

- Web app: <http://localhost:3000>
- API docs: <http://localhost:8000/docs>

Press Ctrl+C to stop the apps. Postgres keeps running until you run `pnpm exec supabase stop`.

## Commands

| Command | Purpose |
|---|---|
| `pnpm check` | Run every format, lint, type, test, build and license check. Needs Postgres running. |
| `pnpm eval` | Measure extraction and email drafts on synthetic certificates with live Groq calls. Takes several minutes and uses at least half of the free daily limit. |
| `pnpm api:types` | Regenerate the web app's API types after changing the API |

## Documentation

- [Specification](docs/spec.md)
- [Delivery plan](docs/plan.md)
- [Architecture decisions](docs/adr/)
- [Eval results](docs/evals.md)
- [Changelog](CHANGELOG.md)
