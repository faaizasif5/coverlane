# Coverlane

**Catch insurance gaps before work starts.**

Coverlane checks subcontractors' insurance certificates against an organization's requirements, flags issues, and drafts a follow-up email for a person to approve. Built with LangGraph, FastAPI and Next.js.

**Status:** in development. The web app only shows whether its API and database are available. Behind it, a worker evaluates one sample rule, drafts an email if there is an issue, pauses for approval, and sends the approved email to a fake inbox. A separate trial reads synthetic certificates with an LLM, but the worker does not use it yet, and approving has no screen or API. [What we measured](docs/adr/0009-person-confirms-extraction.md)

## Run it locally

You need [Docker](https://docs.docker.com/get-started/get-docker/) (running), [uv](https://docs.astral.sh/uv/getting-started/installation/) and [pnpm 11](https://pnpm.io/installation).

```sh
pnpm dev
```

This installs dependencies, starts Postgres, applies database migrations, starts the API, the worker and the web app, and creates `.env` from `.env.example` if it is missing. The first run also downloads Python, Node and the Postgres image, so it takes several minutes.

- Web app: <http://localhost:3000>
- API docs: <http://localhost:8000/docs>

Press Ctrl+C to stop the apps. Postgres keeps running until you run `pnpm exec supabase stop`.

## Commands

| Command | Purpose |
|---|---|
| `pnpm check` | Run every format, lint, type, test, build and license check. Needs Postgres running. |
| `pnpm api:types` | Regenerate the web app's API types after changing the API |

## Documentation

- [Specification](docs/spec.md)
- [Delivery plan](docs/plan.md)
- [Architecture decisions](docs/adr/)
- [Changelog](CHANGELOG.md)
