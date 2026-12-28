# Coverlane

Checks subcontractors' insurance certificates and drafts follow-up emails for a person to approve.

- Scope and rules that must hold: `docs/spec.md`. If a request conflicts with it, say so before building.
- Order of work and current status: `docs/plan.md`
- Why things are the way they are: `docs/adr/`

## Commands

| Command | Purpose |
|---|---|
| `pnpm dev` | Start Postgres, Supabase Auth and Storage and a mail catcher, apply migrations, create the sample account, and run the API, worker and web app. Needs Docker. |
| `pnpm check` | Every check CI runs except secret scanning, API type drift, the browser test and the container test. Needs Postgres running. |
| `pnpm e2e` | Complete the workflow in a real browser, with recorded LLM replies and its own database and ports. Needs Docker, and `pnpm --filter frontend exec playwright install --only-shell chromium` once. |
| `pnpm container:test` | Build the real image and run it as the host does, with 512 MB. Needs Docker and Postgres running. |
| `pnpm api:types` | Regenerate the web app's API types. Run after any API change and commit the result. |
| `pnpm eval` | Measure extraction per field and email drafts with live Groq calls. Never tune anything on the held-out results. |
| `pnpm exec supabase db start` | Start only Postgres |
| `cd backend && uv run pytest tests/unit` | Fast backend tests, no Postgres |

Use `pnpm`, never `npm` or `npx`: npm refuses to run here unless the system Node is version 24.

## Working rules

1. **Explore, then plan.** For anything non-trivial, show a plan with files, tests and risks, and wait for approval.
2. **Branch** from an up-to-date `dev` as `type/short-description`. Every pull request targets `dev`, except the release one: use `gh pr create --base dev`, because GitHub's default branch is `main`.
3. **Test first.** Write a failing test, make it pass, then tidy up. Never weaken, skip or delete a test to make it pass.
4. **Verify** with `pnpm check`. For UI changes, also run the app and look at it. Show real output before saying something works.
5. **Review** before opening a pull request: `git diff dev...HEAD > .claude/review.diff`, then ask the `reviewer` agent to compare it with the spec. Fix gaps in correctness, security or requirements. Skip style.
6. **Open the pull request and stop.** The owner reviews and merges. Never merge.

- Commits follow Conventional Commits. Each is one logical change that passes the checks.
- Never add Claude attribution or co-author lines to commits or pull requests.
- Work on one phase at a time and stop at the end of it.
- After two failed attempts at the same problem, stop, explain what is known and suggest another approach.
- Never invent metrics. Mark unmeasured numbers as TBD.
- Record significant decisions as short ADRs, and keep `docs/plan.md` current.
- Ask before adding anything that could cost money, or a dependency whose license `pnpm check:licenses` rejects.
- Check current official docs before using LangGraph, Supabase or LLM SDK APIs. They change often.

## Decisions that are easy to undo by accident

- **TypeScript stays on 5 and ESLint on 9.** `openapi-typescript` and the React lint plugin do not support newer versions yet.
- **`pnpm dev` reloads the API with `watchfiles`, not `uvicorn --reload`.** On Windows, Uvicorn's reload sends Ctrl+C to the whole console and stops the web app too.
- **`pnpm dev` starts the worker as `coverlane-worker`, not `python -m`.** Under `watchfiles` on Windows, `python` resolves to one without our packages.
- **The backend is synchronous** (ADR 1). Do not add async database code.
- **A live stream yields on every tick,** even without a change (ADR 17). Otherwise a closed browser keeps its thread for minutes.
- **The API and worker connect as separate restricted roles,** never as `postgres` or the Supabase service role, which can bypass row-level security (ADR 4).
- **Endpoints get the organization from `CurrentOrganization`,** never from the caller (ADR 14).
- **The browser calls only the Next.js server,** which sends the access token to the API (ADR 14).
- **New pages need a signed-in user** unless `proxy.ts` lists them as public.
- **Nothing is deleted while a check is running, and files go before rows** (ADR 35). The API's role never gets a grant to delete.
- **An email about a sample is never offered for sending** (ADR 35). The vendor can be real.
- **Only `app.create_workspace` adds organizations and memberships** (ADR 18). The API's role must never get those grants.
- **Every way to sign in is off by default,** and both the page and its action check the setting. Never let people choose a password before their address is confirmed (ADR 18). `/auth/callback` and `/auth/google` never take a destination from the link.
- **`app.delete_organizations` deletes from every table by name** (ADR 35). A new tenant table must be added to it, and to `app.delete_vendor` if it holds a vendor's data. `app.delete_ended_demos` must only ever touch organizations that have an end (ADR 19).
- **The sidebar shrinks through the `rail` variant in `globals.css`,** which only applies inside `data-sidebar`. The phone menu shows the same content outside it, so its labels stay visible.
- **`LoadProblem` reloads a page's data once,** after the API answers (ADR 21). Reloading again would never end if something else is wrong.
- **Turning on the bot check in Supabase also affects emailed links and passwords** (ADR 21). Their forms send no token yet.
- **A sample never calls the LLM** (ADR 19). Code that reads certificates or writes emails for a sample must use `SavedReplies`.
- **A fault on purpose is decided by the database** (ADR 20). `take_fault` makes it happen once, and only `POST /vendors/{id}/samples` can set one. Never wait or sleep in a fault: one worker serves everyone.
- **The Dockerfile never gets an `ARG`** (ADR 23). Render passes every secret to the build as one.
- **A setting that only the API or the worker needs belongs in its own settings class.** The supervisor hides it from the other one.
- **A merge to `main` changes the live database** (ADR 28). CI's `migrate` job applies new migrations while the old version still runs. Its logs are public, so its output is shown only through `publicLines`. Never run `supabase config push` or push the seed to a hosted project.
- **`logging.serverFunctions` stays off in `next.config.ts`.** `next dev` would otherwise print passwords.
- **Every write made for a job calls `require_lease()` first,** in the same transaction. Otherwise a worker that lost its lease could overwrite newer work.
- **A workflow node can run more than once.** Keep each side effect in its own node with an idempotency key (ADRs 3 and 5).
- **Workflow nodes use the database only inside `_step()`.** LangGraph saves the text of a node's error, which could contain customer data.
- **Refusing a real certificate is worse than reading a wrong file** (ADR 38). Measure any change to `recognition.py` on real certificates, and on damaged copies of them.
- **A person confirms every certificate before the rules run** (ADR 9). One eval run met our pass mark, but only on simple synthetic layouts, so never skip this when all fields look certain.
- **The worker reads PDFs only through `read_pdf_safely`** (ADR 10). `read_pdf` has no time or memory limit.
- **A storage path is made by our server or read from a row of the current organization,** never taken from the caller. The storage key can read every file (ADR 15).
- **A picture leaves the app only through `draw_page_safely`,** which covers private areas (ADR 27). A new layout or label needs a look at real pictures, not only tests.
- **A copied value is `found` only if the text has it in its own place** (ADR 27). Never loosen this to raise the share of values that need no person.
- **The model invents a "yes" for remarks that say nothing** (ADR 30). Never fill one in that the text does not support.
- **A fix for damaged scans needs a test on new ones before it stays** (ADR 30). Four fixes raised the scans that we knew from 61% to 67% and gained nothing on ten new ones.
- **The places in `form_layout.py` belong to one edition of the form** (ADR 29). Never widen them for another one. A page that does not fit is compared by its labels.
- **Neither host may go back to before v0.6.0** (ADR 26). The live app reads pictures, and older versions cannot show the values that this saves.
- **Storage answers a missing file with status 400.** Read the `code` in its reply, never only the status.
- **Only a demo's check waits for a decision on the email** (ADR 39). Older checks of accounts can still be waiting, so keep their form. The app never says that such an email was sent.
- **Decisions are read from `approvals`, not passed to LangGraph** with `Command(resume=...)` (ADR 3).

## Gotchas

- `supabase db start` applies migrations only to a new database. A change to `supabase/config.jsonc` needs `pnpm exec supabase stop` first. `pnpm dev` also runs `supabase db push --include-seed` for existing ones. That runs new seed files but never changed ones, so add a file instead of editing one.
- Backend tests build their own `coverlane_test` database from the migrations, so a running worker cannot take their jobs. Two runs at once clash unless one sets a different `TEST_DATABASE`.
- Ruff runs with `--no-cache` in `pnpm check`. Its cache keeps an old import order for a test written before the module it imports, and CI then fails.
- `pdfjs-dist` must be exactly the version that `react-pdf` depends on, or the certificate does not load. Update both together.
- Starlette's test client uses `httpx2`, not `httpx`.
- The shadcn CLI fails under pnpm (seen with 4.24). Copy component source from its registry: `https://ui.shadcn.com/r/styles/new-york-v4/<name>.json`.
- Git hooks block commits and pushes to `main` and `dev`. Do not bypass them with `--no-verify`.
- Tests replace the current date through `current_date` in `api/caller.py`. The sample certificates expire in 2027, so never let a test depend on the real one.
- If the extraction prompt or PDF text changes, tests fail with `NoRecordingError`. `tests/integration/recorded.py` explains how to record replies again. The samples then fail too, and `scripts/record_samples.py` records theirs.
- `.env` is never read or printed. Add new settings to `.env.example` and `settings.py`.
