# Coverlane specification

> Catch insurance gaps before work starts.

This is the agreed scope. Change it through a pull request. Decisions and their reasons are in [`adr/`](adr/); the order of work is in [`plan.md`](plan.md).

## 1. Goal

General contractors must confirm that each subcontractor has valid insurance before work starts. Many do this by reading PDF certificates and chasing corrections by email. Coverlane extracts the certificate, checks it against the organization's requirements, and drafts the follow-up email. A person decides whether to use it.

It is an early version that clients try with their own certificates (ADR 36). Constraints:

- The budget is $0: free tiers and open-source tools only. The one exception was a trial of paid models, capped at $1 and not finished (ADR 11).
- The code should be easy to follow, well tested and free of unnecessary cleverness.
- The name, tagline and logo live in one config source.

## 2. Core workflow

1. The user uploads a certificate PDF, or picks a sample in the demo. A file that is not a certificate is refused before any AI call (ADR 38).
2. Extract the fields, each with the page and bounding box it came from.
3. Pause for a person to confirm or correct the fields. This happens for every certificate, with unconfirmed, unclear and missing fields highlighted (ADR 9).
4. Check the confirmed fields against the organization's requirements in deterministic code. The LLM never decides whether a rule passes.
5. If there are issues, an LLM drafts an email asking the vendor for a fix. Code checks its facts, and fixed wording is used if there is no usable draft (ADR 13).
6. With an account, the check then finishes. The person can change the draft and send it from their own email app, or ignore it (ADR 39).
7. In the demo, pause for a person to approve, edit or reject the draft. On approval, send it to a fake in-app inbox.
8. When a corrected certificate arrives, start a new check linked to the vendor's newest check that has a result.
9. After a crash at any point, resume without repeating a completed side effect.

```
Upload -> API: save certificate + run + job in one transaction
                       |
                 Postgres queue -> worker runs the graph
                       v
load -> extract -> verify evidence -> PAUSE: confirm fields
                       v
                 evaluate rules
                       |
                       +-----------------+
                     issues          no issues
                        v                v
                   draft email -----> finish
                        |     account
                        v demo
                     PAUSE: approval -- reject -> finish
                        | approve (exact draft version)
                        v
                     write outbox -> send with key -> mark sent -> finish
```

## 3. Stack

| Area | Choice |
|---|---|
| Backend | Python, FastAPI, Pydantic, LangGraph with the Postgres checkpointer |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui |
| Database, auth, files | Supabase. Certificates are in a private bucket (ADR 15). |
| LLM | Groq, behind one interface |
| Live updates | Server-sent events |
| PDF text and coordinates | pdfplumber |
| Quality | Ruff, Pyright (strict), import-linter, pytest, ESLint, Prettier, `tsc`, Playwright, GitHub Actions |

Dependencies are pinned with lockfiles. Check the license of each significant dependency and avoid AGPL libraries. Check current official docs before using LangGraph, Supabase or LLM SDK APIs.

## 4. Architecture

A modular monolith: one backend codebase with two entry points, an API and a worker. No microservices and no multi-agent design. Dependencies point inward:

- **domain**: entities and the rules engine. Pure Python, with no framework, database or LLM imports.
- **application**: use cases and the interfaces they need.
- **workflow**: the LangGraph graph. Nodes stay thin and call use cases.
- **infrastructure**: Postgres, storage, LLM and email adapters.
- **api** and **worker**: validate input and call use cases.

Interfaces exist only for what we expect to swap or must fake in tests: LLM, email and storage.

### Rules that must hold

1. **Multi-tenant from day one.** Every tenant-owned table has `organization_id`. The backend and row-level security both enforce isolation. Every access path has documented protection, and tests prove one organization cannot read another's data.
2. **Checkpoints are customer data.** Checkpoint tables are never exposed through a public API.
3. **Requirements are data**, stored per organization.
4. **Runs happen in the worker** through a Postgres-backed queue, never inside a web request.
5. **Side effects are safe to retry.** An approval or a confirmation of the fields and the job that resumes the run are saved in one transaction. Side effects sit in their own node after approval and use an outbox with a unique idempotency key per approved email.
6. **The hard case is covered.** A crash after sending but before saving must not send twice. The fake inbox enforces the key.
7. **Everything important is audited**: each finding, correction, confirmation, remark set aside, edit, approval and send, with who and when.
8. **Demo features are switchable.** Guest mode and fault injection sit behind config flags that default to off.
9. **Documents are untrusted.** Text inside a PDF is data, never instructions. Prompt injection is tested.

### Data model

Every table except `organizations` has `organization_id`. Composite foreign keys stop a row from pointing at another organization's data. Each table and column is added when the first code that uses it is built.

| Table | Purpose and key constraints |
|---|---|
| `organizations` | Name, and `ends_at` for a demo (ADR 19) |
| `organization_members` | Links a user to an organization; one organization per user (ADR 14) |
| `requirement_sets` | Versioned limits and flags, never changed; each run records the version that was newest when it started (ADR 12) |
| `vendors` | Name and contact email |
| `certificates` | Storage path or name of a sample, SHA-256, `supersedes_id` |
| `check_runs` | Status, `as_of`, `previous_run_id`, a fixed `failure_reason` code, the `fault` a visitor chose and when it happened (ADR 20), the `remarks` to ask a person about (ADR 32); its ID is the LangGraph thread ID |
| `extracted_fields` | What the LLM reported: value, status, page, box, quote. Never changed. |
| `field_confirmations` | Person, time and the exact field values they confirmed; one per run |
| `findings` | Outcome, reason, evidence; unique per run and rule |
| `email_drafts` | Versioned text and who wrote it; unique per run and version |
| `approvals` | Decision, person, exact draft; one per run |
| `outbox_emails` | Unique `approval_id` and unique idempotency key |
| `inbox_messages` | The fake provider's own store; unique idempotency key |
| `jobs` | Status, attempts, lease owner, lease expiry and token |
| `audit_events` | Append-only: actor, action, time |

## 5. Code quality

- Clear names, small focused functions, and types on every public boundary.
- Validate input at the edges and keep the core free of defensive clutter.
- Typed domain errors, mapped to consistent API error responses. Never swallow an exception.
- Timeouts on every external call. Retry only failures that are safe to retry.
- Structured logs with run and organization IDs. Never log document contents, secrets or personal data.
- Database changes only through reviewed migrations.
- Settings loaded and validated in one place, failing fast at startup.
- Frontend API types generated from the OpenAPI schema.
- Comments explain why, not what.
- No dead or commented-out code, vague `utils` files, or TODOs without an issue.
- No abstraction without a current use.

### Testing

| Level | Covers |
|---|---|
| Unit | Rules engine and domain logic, including edge cases |
| Integration | Real Postgres for repositories, queue, outbox, RLS and checkpoints |
| Recovery | Kill a real worker process and prove that it resumes |
| End to end | One Playwright test of the full workflow |
| Evals | Extraction accuracy per field and drafts that pass the checks, run separately |

Test behavior, not implementation details. Never weaken, skip or delete a test to make it pass. CI uses recorded LLM responses and never calls a live LLM.

## 6. Extraction and rules

Fields: insured name, certificate holder, insurers, policy numbers, effective and expiry dates, general liability limits, auto limit, workers' compensation, umbrella limit, additional insured, waiver of subrogation.

- Each field has a status: `found`, `unconfirmed`, `missing` or `unclear`. A `found` value always has its location on the page. An `unconfirmed` value was read, but nothing else on the certificate confirms it, or it may not be whole (ADR 31). Its location is not always known (ADR 26). The others have no value.
- The LLM lists every place that states a field, each with a value, a quote and a line number, never coordinates. Our code finds the value at that line, computes the box, and parses the value from the document's own words. For dates, amounts and yes/no answers, the value on that line is enough if the quote is worded differently.
- A reply that lacks some fields, or has a field we do not know, is still used. If it lists nothing at all, every field is `unclear` (ADR 25).
- A field is `unclear` if any place cannot be confirmed, if places disagree, or if the document has a date, amount or yes/no label of that kind that the LLM did not list. If the line with that date or amount names a policy, this affects only that policy's fields and any the LLM reported missing. A line about all policies, or about excess cover, still affects every policy.
- On the industry's standard form, only the remarks are searched for values left out, because the form always prints dates, amounts and labels that belong to no field (ADR 24). There, a date, limit or policy number from another policy's row is `unclear`, and so is a limit without its own label nearby. If a policy's row has an unexplained date, its dates and its empty fields are `unclear`. If the LLM found only a part of a policy, the policy's empty fields are `unclear`, and so are a missing insured or certificate holder. The yes/no columns are read by position, and an insurer is `unclear` if its letter differs from its policy's (ADR 25). On a scan with recognized text, every policy number, insurer and certificate holder that was read is `unclear`, and so is a limit that can be cut off (ADR 31).
- If a picture model is set, scans and the standard form are read from a picture of the page (ADR 27). If the picture cannot be used, the check says so. A copied value is `found` only if the text behind the picture has it in the right place, and `unconfirmed` otherwise. The place is found by the label beside it, or by the usual layout of the form if enough of its labels can be read (ADR 29). If the box of a policy number has other text, or its place on the line if the layout is unknown, the number is `unconfirmed`, and the person sees all of that text. A "yes" that the model took only from the remarks is `unclear` if the text of the page has no remark about it (ADR 30). A limit that ends its line with a comma or is under $10,000 is `unconfirmed`, because a scanner can have cut it off (ADR 31). If the model copied two different values, the field is `unclear`. The contact box, the signature, phone numbers and email addresses are covered before the picture is sent, as far as they can be located. If the layout of the form is known, so is everything else outside the boxes that are read, and a line for a person's attention in the boxes of the insured and the certificate holder. A person's name elsewhere stays visible, such as in the remarks or on a line of its own in those boxes. If the model fails, the text is read as described above.
- After reading from a picture, the lines outside the table with a date or an amount that nothing explains are saved too, with the fields that have no other doubt (ADR 32). If the person says that these lines are about something else, those fields count as `found`, or as `missing` if they are empty. A line on the certificate's page counts only if it is surely below the table. If there are more than five such lines, nothing is asked. A doubtful field that the question does not cover needs its own answer.
- A person confirms or corrects every field before any rule runs. A missing value is never guessed, and the reviewer sees that `missing` is the LLM's unverified claim.
- PDFs need a text layer. Scans without recognized text and filled-in PDF forms get a clear "not supported yet" message.
- PDFs are read in a separate process with time and memory limits. A 2 KB file can need 500 MB.

### Rules

1. General liability is present and in force
2. General liability per-occurrence limit meets the minimum
3. General liability aggregate limit meets the minimum
4. Workers' compensation is present and in force
5. Auto liability is present, in force and meets the minimum
6. Insured name matches the vendor
7. Certificate holder matches the organization
8. Additional insured is indicated when required

Rules only see confirmed fields. Each returns `pass` or `issue`, plus a reason and the names of the fields it used, which lead to their evidence. Rules take an explicit `as_of` date. A policy is in force when its effective date is on or before `as_of` and its expiry date is on or after it. "Expiring" is calculated when viewed, because a passing certificate can expire later. Names match if they differ only in capitals, punctuation, spacing or common short forms such as "Inc." (ADR 12). An umbrella policy never counts toward another limit. Default limits are sample settings, not advice.

**Wording:** say "issues found" or "no issues found, please review". Never say a vendor is safe, covered or guaranteed compliant. A certificate alone does not prove coverage.

### Test data

- About 30 synthetic PDFs with ground-truth JSON, using invented companies and policy numbers.
- Our own layouts with equivalent fields. Do not copy the ACORD form, logo or wording.
- Several layouts, covering expired, low-limit, missing, conflicting, wrong-name and prompt-injection cases.
- A held-out set that is never used to tune prompts.
- Results are labeled as synthetic everywhere. They do not prove accuracy on real certificates.
- Real certificates that are already public can be used to measure accuracy, by hand and on a developer's computer. They, their company names and their policy numbers are never committed. Skip any that show a private person's data, and remove phone numbers and email addresses before anything goes to the LLM. In pictures, cover the contact box and the signature too, and look at each one before it is sent. Report their results separately.

## 7. Product

| Screen | Content |
|---|---|
| Landing page | One sample's policies as bars against the day when work starts, with the gap marked (ADR 33). "Try the demo" at the top and at the end, the three steps with parts of that sample, a picture of the review screen, and what to expect. People with an account see "Open the app" instead. |
| Sign-in | Google, what a new person gets, what went wrong if signing in failed, and the demo. Shares its frame with welcome and demo ended. |
| Privacy | What is stored, for how long, how to delete it, and who else gets it and why. It says that the text is sent as it is, what can stay visible in a picture, and that there are no backups. It names no company that we use to run the app, except Google for signing in. |
| Terms | That this is an early version, that it can be wrong, that it is not insurance or legal advice, and what may be uploaded (ADR 36) |
| Overview | How many vendors there are, have issues, expire soon, have no issues or were not checked. Vendors grouped by their newest result: issues found, expiring within 30 days, or no issues found. A newer certificate that has no result yet is shown as a note, so known issues stay visible. |
| Vendors | All vendors with status, first issue and latest check. Search by name or email, and filter by status. The search is still there after going back. |
| Vendor page | Policies that have expired since the newest result or will within 30 days. Each check with its issues, and what a corrected certificate fixed, left open or added. It says if the requirements changed in between. |
| Review screen | Document with highlighted evidence on the left (ADR 16), with zoom and page buttons. On the right, the fields to confirm or correct, then the findings and the email. An unconfirmed value is filled in and marked "Please check", and needs a correction or "These match the certificate", one button for each section, which the API also requires. The document goes to the section that a person reaches. A small screen shows that part of the certificate right above the values (ADR 26). If remarks are the only doubt about some fields, the page shows those lines first and asks once whether they change a policy (ADR 32). Every unclear field needs a value or a "Not on the certificate" tick, and so does every policy with missing fields. A bar counts what is left to compare and to fill in, and leads to the next one. After the confirmation, the page starts at its top, where the result will be. Dates are always typed and shown as MM/DD/YYYY in fields. What a person typed stays while they look at other pages of the app, and most browsers ask before a reload loses it (ADR 34). A bar above both shows the four stages and what each one did or needs. While the app works, the live steps are on the right. The email's address, subject and text can be edited. With an account, people copy it or open it in their own email app, except for a sample's, and the check is already finished (ADR 39). In the demo, they approve or reject it. Rejecting asks first, because that ends the check. A finished check shows the confirmed policy dates against the day it is about. A small screen shows either the document or the fields. |
| Agent run page | Live steps (ADR 17), how long the automatic ones took, their technical details, and for guests a "Break it" panel |
| Welcome | Asks a new user for their company's name |
| Edit vendor | The vendor's name and address, and deleting it with its checks, files and emails (ADR 35) |
| Settings | The company's name and its requirements. Changes to requirements apply to new checks. People with an account can delete everything, including the account (ADR 35). |
| Wrong address, crash | Says what happened and offers a way on. Every page of the app shows a loading view at once after a click. |

**Accounts.** The browser talks only to the Next.js server, which calls the API with the user's access token (ADR 14). Google sign-in and guest mode at launch. Google sends people back to our own server, which hands the result to Supabase (ADR 37). Sign-in by emailed link is built but switched off until SMTP is configured, because Supabase's built-in email reaches only the project team. There are no passwords, except for the local sample account. A new user names their company once, which creates their organization with sample requirements (ADR 18).

**Guest mode.** "Try the demo" opens an isolated temporary workspace with sample data and no signup. It ends after 24 hours and is then deleted. Guests use samples only, and only guests can (ADR 38). Signed-in users upload their own certificates, up to ten a day unless a setting says otherwise. The form shows how many are left (ADR 19). The form asks for ones that they may share, and says that an outside AI service reads them (ADR 36). It shows the first page of the chosen file, and refuses too many pages or a password before the upload.

**LLM quota.** Samples use saved LLM replies, are clearly labeled, and never call the LLM. When the quota runs out, uploads show a "try again later" state (ADR 19).

**Break it panel.** A tool timeout, corrupted LLM output, an email that sends but times out, and a mid-run crash. Each starts a new check of a sample, happens once, and aborts only that visitor's run, never the shared worker (ADR 20).

**Design.** Calm and professional, one set of colors and shared parts (ADR 22), consistent spacing, accessible, responsive, with real loading, empty and error states. No fake testimonials, customer logos or usage numbers.

**Out of scope:** billing, team invites, roles, admin panel, real email, scheduled reminders, scans without recognized text, other certificate types, endorsement analysis, multi-agent, mobile app.

## 8. Git workflow

- `dev` is the integration branch. Every change starts from an up-to-date `dev` on a short-lived branch named `type/short-description` and returns to `dev` through a pull request. Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.
- `main` holds finished phases and always works. At the end of each phase, or a group of phases named in [`plan.md`](plan.md), one release pull request brings `dev` into `main` with a merge commit, so the two branches keep a shared history.
- Each phase is delivered as a few grouped pull requests. Each commit is one small logical change that passes the checks, so a larger pull request can be reviewed commit by commit.
- Commits follow Conventional Commits, such as `feat(outbox): enforce idempotency key`.
- Pull requests say what changed, why, how it was tested, and any risks. UI changes include screenshots.
- CI must pass and the owner approves and merges. Squash merge into `dev`, then delete the branch.
- Rebase unmerged branches on `dev`. Never force-push `dev` or `main`.
- Tag each release on `main`, from `v0.1.0`, and update `CHANGELOG.md`.
- Never commit secrets. Keep `.env.example` current.
