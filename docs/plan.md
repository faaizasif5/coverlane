# Delivery plan

One phase at a time, stopping for approval at the end of each. Phases 0 and 1 are released together as `v0.1.0`, because Phase 0 has nothing to show on its own. Phases 3 to 5 are split into pull requests when they start.

## Phase 0: Foundation

**Done when** one documented command starts an empty app locally and CI passes.

| Status | Branch | Delivers |
|---|---|---|
| Done | `docs/spec-and-adrs` | Spec, plan, first ADRs, `.gitignore` |
| Done | `chore/project-foundation` | Backend and frontend tooling, health check, brand config, local Supabase, one start command, generated API types, CI |
| Done | `chore/claude-code-setup` | `CLAUDE.md`, rules, reviewer, tested hooks, secret scanning, license check, changelog |

## Phase 1: Reliable core (`v0.1.0`, with Phase 0)

Extraction and findings are hardcoded. There is no UI, and no API endpoint for checks until Phase 3 adds login. Each table is added by the branch that first uses it.

**Done when** tests kill the worker before approval, after approval, and after sending but before saving, and each approved run finishes with exactly one email.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/tenant-schema-and-queue` | First six tables, RLS, isolation tests, job queue, worker process |
| Done | `feat/check-workflow` | Checkpoint store, graph, findings, drafts, approval pause |
| Done | `feat/email-outbox` | Outbox, fake inbox, crash tests, linked runs, changelog |

### Risks this phase must test

| Risk | Test |
|---|---|
| A crash causes a duplicate or lost email, because our data, the checkpoint and the send cannot share one transaction | Kill a real worker at the three points above, restart it, and assert exactly one inbox message. Deliver the same job twice. |
| One tenant sees another's data, especially through a reused connection | Two organizations on real Postgres with a one-connection pool. Attempt cross-tenant reads and writes on every table. A missing organization returns nothing. |
| Recovery fails on a small host that sleeps | Stop every process mid-run, let the lease expire, restart and check completion. Test a stale worker that wakes late. Measure peak memory against 512 MB. |

## Phase 2: Extraction and rules

Synthetic data, extraction with evidence, the rules engine, LLM-written email drafts and evals. Measure memory again, because PDF handling adds to it. Start with a small trial of extraction quality within Groq's free token limit, the largest risk Phase 1 does not cover.

**Done when** one command runs the evals and saves accuracy per field.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/extraction-trial` | Synthetic PDFs, PDF reading, evidence checks, Groq adapter, a measured trial and a model decision |
| Done | `feat/certificate-extraction` | Extraction in the workflow, files read from a local folder, `extracted_fields`, a pause until a person confirms the fields, recorded responses for CI. PDFs are read with time and memory limits, because a small file can expand enormously. |
| Done | `feat/openrouter-trial` | Ten more synthetic certificates and a script that compares paid models with the current one. The trial could not finish without credits, so we stay with Groq (ADR 11). |
| Done | `feat/requirement-rules` | Requirements stored per organization, all eight rules, company names compared (ADR 12). Removes the `needs_review` outcome, which confirmed fields make unnecessary (ADR 9). |
| Done | `feat/drafts-and-evals` | LLM-written drafts, about 30 PDFs with a held-out set, one eval command, changelog. Tries to reduce what a person must correct, starting with the limits listed in ADR 9. |

The screen for confirming fields arrived in Phase 3.

## Phase 3: Review experience

Login comes first, because every screen needs to know the user's organization. Each branch leaves something to try in the browser.

**Done when** the full workflow can be completed in the browser.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/login` | Sign in with a sample account, token checks in the API, organization lookup, signed-in layout (ADR 14) |
| Done | `feat/vendors-and-uploads` | Vendors, uploads to Supabase Storage, status of each check, a retry for failed ones (ADR 15) |
| Done | `feat/review-screen` | The PDF with highlighted evidence (ADR 16), confirming and correcting fields, findings, editing and approving the email |
| Done | `feat/runs-and-dashboard` | Live run page (ADR 17), vendor history, dashboard, and one Playwright test of the full workflow in CI |

## Phase 4: Accounts and demo

**Done when** a stranger can run, break and recover a sample in under two minutes. Only a script has done that so far.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/accounts-and-settings` | Sign-in by emailed link or Google (both off by default), which also creates accounts, naming your company, editing requirements (ADR 18) |
| Done | `feat/guest-demo` | "Try the demo" without an account, in a workspace that lasts 24 hours. Samples with saved and labeled LLM replies. Five uploads a day for each signed-in user, ten since Phase 12. "Try again later" when the LLM quota runs out. Deleting ended demos with their checkpoints and guest accounts (ADR 19). |
| Done | `feat/break-it` | A "Break it" panel that starts a sample's check with one fault: a tool timeout, a corrupted LLM reply, an email that is sent but times out, or a crash. Each happens once and affects only that visitor's run (ADR 20). |

## Phase 5: Launch

Landing page, deployment, README with architecture diagram, screenshots, measured results and known limitations.

**Done when** the live link works in a private browser window.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/landing-page` | Landing page, a "waking up" state while the API starts, a privacy page, and a bot check on the demo |
| Done | `feat/redesign-app` | Design system, menu, Overview, a Vendors page with search, vendor pages, forms and settings (ADR 22) |
| Done | `feat/redesign-review` | Certificate review with a PDF toolbar, progress and a phone view, and live steps as a timeline |
| Done | `feat/redesign-public` | Landing page, sign-in, welcome, demo ended and privacy, and new screenshots |
| Done | `feat/deploy` | One container for the API and worker (ADR 23), hosting settings, a [deployment guide](deploy.md), and a first test of the whole workflow on the real hosts |
| Done | `docs/launch` | README with live link, diagram, screenshots, measured results and known limitations, and the changelog |
| Done | `chore/automatic-migrations` | A release applies its own migrations to the live database (ADR 28), and CI no longer fails at random because of a used port |

## Phase 6: Real certificates

A first test with 20 public real certificates failed our pass mark. **Done when** the two fixes are in and measured on real certificates that we did not use while fixing.

The two fixes were not enough, because most mistakes come from the damaged text behind scans. So the app also learned to read the picture, in two pull requests: first how a person checks a doubtful value, then the reading.

On 10 new certificates, 59% of the fields were correct without a person, compared with 49% from the text alone ([results](evals.md)). One wrong value was shown as read. **This still fails our pass mark,** so a person confirms every certificate. We looked for a better second witness than the scanned text. Our own text recognition reached 69% in a trial, but does not fit the free host. In the visitor's browser it reached 68%. But on ten other new scans it was right on only 55% of the fields, compared with 50% today. That misses the 10 points more that we had asked for, so we do not build it.

That test also showed two gaps in the app. It did not understand dates written as MM-DD-YYYY, which `feat/form-layout` fixes. And on five of the ten certificates it would have sent something private, such as a phone number or a contact's name. `feat/cover-more` is for that.

**Our own check now costs more correct values than the text behind the scans or the model does** ([count](evals.md)). So it now finds the boxes by the form's layout too (ADR 29). On ten other new certificates, 80% of the fields were correct without a person, compared with 67% before, and no wrong value was shown as read. So it stays. Only one of the ten was a scan, and it still misses the pass mark of 90%.

| Status | Branch | Delivers |
|---|---|---|
| Done | `fix/standard-form` | A check that understands the industry's standard form, and policy numbers on scans left to a person (ADR 24) |
| Done | `fix/incomplete-replies` | A reply that lacks some fields is still used, yes/no columns are read, and more fields of a scan go to a person (ADR 25) |
| Done | `feat/please-check` | A value that nothing confirms is filled in, and a person must tick or correct it (ADR 26) |
| Done | `feat/read-pictures` | The app reads the picture and compares it with the text (ADR 27), and one test with 10 new certificates. On in the live app since 2026-12-25 |
| Done | `feat/form-layout` | The check finds the boxes of the form by its usual layout if their labels are unreadable (ADR 29), and dates can have dashes |
| Done | `feat/cover-more` | More private details are covered before a picture is sent, and one test of both with ten new certificates |

## Phase 7: Scans

On the scans that we knew, 61% of the fields were correct without a person, compared with 88% on normal PDFs. **Done when** fixes for the causes in our own check are tested once on ten new scans, and only what passes a rule that we set before stays.

They failed. The known scans rose to 67%, but on ten new ones 57% were correct, compared with 58% before ([results](evals.md)). So we took them out, and only two stricter rules stay (ADR 30). The test also showed that a limit is misread if the scanner cut off the edge of the page, and such a limit goes to a person now (ADR 31).

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/scan-details` | A "yes" from the remarks that the text does not support stays empty, a policy number must fill its box, and one test with ten new scans |
| Done | `fix/cut-off-limits` | A limit that a scanner can have cut off goes to a person (ADR 31) |

## Phase 8: Less to answer

Reading scans better did not work, but some answers that a person gives are not needed. A remark that nothing explains made the app ask about up to 12 values. **Done when** one question replaces them, and no field changes before somebody answers.

On 13 of our 60 real certificates, the page asks this question. A person now gives 81 answers on them instead of 176 (ADR 32). Nobody has timed it yet.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/remark-question` | The review page shows the remarks and asks once whether they change a policy |

## Phase 9: Public pages and UI bugs

An audit of the live app found that the landing and sign-in pages looked plain and did not show what the app finds, and nine bugs. The worst one loses what a person typed on the review page. **Done when** the pages show the gap first, the nine bugs are fixed, and each fix that a person can notice has a test.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/public-pages` | A landing page that starts with the gap, new sign-in, welcome and demo-ended pages, a short privacy page, a picture for shared links, and "Open the app" for people who are signed in (ADR 33) |
| Done | `fix/ui-bugs` | Typed values stay while a person moves around (ADR 34), "Reject" asks first, own pages for a wrong address and a crash, a loading view, the keyboard focus after saving, one style for dates, also in emails, and the phone view of the demo |

## Phase 10: Early version for clients

The app called itself a demonstration and asked for made-up certificates, although it is meant for real ones. **Done when** a client can delete their data and send an approved email themselves, and no text of the app asks for made-up certificates.

| Status | Branch | Delivers |
|---|---|---|
| Done | `feat/client-data` | Deleting a vendor or the whole account, approved emails to copy or open in one's own email app, and "Break it" only in the demo (ADR 35) |
| Done | `feat/early-version-texts` | Texts for clients on every page, a longer privacy page, and terms (ADR 36) |
| Done | `feat/google-own-address` | Google's sign-in page shows our own address instead of Supabase's (ADR 37) |

## Phase 11: Easier to follow

The owner tested the live app with real public certificates. The app did the work, but did not show what it was doing, what it needed or where to go next, and a scan asked for up to 22 ticks. **Done when** an upload shows the steps as they happen, a person confirms sections instead of single fields, a check with an account ends with its result, and a file that is not a certificate is refused.

| Status | Branch | Delivers |
|---|---|---|
| Done | `fix/find-your-way` | A button for each check that waits, a way back on every page, fields that line up, no gray boxes on a dark computer, and the name of the document that the app reads |
| Done | `feat/upload` | A picture of the chosen file, samples only in the demo, and a refusal for a file that is not a certificate (ADR 38) |
| Done | `feat/visible-steps` | The steps on the check itself, and a check that ends with its result for people with an account (ADR 39) |
| Done | `feat/confirm-by-section` | One confirmation per section with its part of the certificate, a counter that says what is left to compare, and a doubt if the holder's name goes on (ADRs 26 and 27) |

## Phase 12: Second round of testing

The owner tested v0.11.0 live and made seven more remarks. **Done when** a computer shows the certificate once, dates look the same in every browser, the limit of uploads is a setting that people can see, and a check says if it was read without its picture.

| Status | Branch | Delivers |
|---|---|---|
| Done | `fix/review-details` | One certificate on a computer that follows the fields, US dates in every date field, a bar that ends at the bottom, the result at the top after confirming, and local times in the technical details (ADRs 22 and 26) |
| Done | `feat/uploads-left` | A setting for uploads per day, how many are left, and a note if a certificate was read without its picture (ADRs 19 and 27) |
| Done | `fix/uploads-left-place` | The uploads left below the file box, and a button to the next check that says which one it opens |
