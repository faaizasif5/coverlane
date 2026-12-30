# Changelog

Notable changes to Coverlane, one entry per release.

## v0.11.2 - 2026-12-30

Two small fixes from testing v0.11.1. The upload form says below the file box how many uploads are left, and the button at the end of a check says which check it opens.

### Changed

- The number of uploads left today is below the file box, and screen readers read it together with the box
- At the end of a check, the button leads to another vendor's waiting check first. For the same vendor, it says "Review an earlier check" or "a newer check" with its time, because the vendor's name alone read like a link to the page that was open

### Migration

None.

### Known gaps

- For other vendors, that button knows only the check that the vendor list shows. An older one that still waits behind it is not offered.
- The gaps of v0.11.1 remain.

## v0.11.1 - 2026-12-29

Fixes from a second round of testing. The certificate shows only once next to the fields, the result is at the top after confirming, and the upload form says how many uploads are left today.

### Added

- The upload form shows how many uploads are left today, and from when more are possible if none is left ([ADR 19](docs/adr/0019-guest-demo-and-limits.md))
- A check says so if its certificate was read without its picture, for example because the AI's free limit was used up. It then reminds people to look before they say that a value is not on the certificate ([ADR 27](docs/adr/0027-reading-pictures.md))

### Changed

- Each user can upload 10 certificates a day, 5 before. The new setting `UPLOADS_PER_DAY` of the API changes that without a release
- On a computer, the certificate beside the fields moves to the section that a person is in. Its small copy above the fields is only on phones ([ADR 26](docs/adr/0026-please-check.md))
- Dates are typed and shown as MM/DD/YYYY in every browser ([ADR 22](docs/adr/0022-design-system.md))
- "Technical details" shows local times instead of UTC

### Fixed

- After "Confirm fields", the page starts at the top, where the result is
- The bar below the fields has no gap under it

### Migration

None. `UPLOADS_PER_DAY` is optional.

### Known gaps

- The AI's free limit is for all users together, an estimated 40 to 50 certificates a day. Ten uploads for each user do not make more possible in total.
- Checks that were read before this version do not say whether the picture was used.
- The gaps of v0.11.0 remain.

## v0.11.0 - 2026-12-28

The app is easier to follow. A day of testing with real public certificates showed that it did the work, but not what it was doing, what it needed or where to go next. Now an upload opens its check and shows each step live, a person confirms sections instead of single values, and a file that is not a certificate is refused.

### Added

- A check shows its steps while the app works, and four stages on top: Read, You confirm, Compare, Result ([ADR 39](docs/adr/0039-a-check-ends-with-its-result.md))
- The part of the certificate that a section is about, right above the values that need a look
- A picture of the chosen file before it is uploaded, with its number of pages. A password, more than 5 pages or more than 4 MB is reported before an upload is used up
- A "Review" or "View" button for each check in the lists, and a way back on every page of the app
- The name of the document that the app reads, ACORD 25, on the landing page, the sign-in page and the upload form

### Changed

- One button per section, "These match the certificate", answers for all its values marked "Please check". Before, each value had its own tick. Changing a value takes its answer back ([ADR 26](docs/adr/0026-please-check.md))
- The bar below the fields says what is left, such as "21 to compare, 1 to fill in, 2 of 6 sections ready"
- With an account, a check ends with its result. The email below it can be changed, copied, opened in an email app or ignored. Checks that already wait for a decision can still be decided, and the demo works as before
- A file that does not look like a certificate of liability insurance is refused before the AI reads it. A scan that is too damaged to judge is still read ([ADR 38](docs/adr/0038-only-certificates-are-read.md))
- If the name of the certificate holder seems to go on in the next line, a person compares it ([ADR 27](docs/adr/0027-reading-pictures.md))
- Only the demo has samples. Older sample checks of accounts stay visible

### Fixed

- Fields side by side line up, however long their labels are
- Fields are no longer gray on a computer with a dark design

### Migration

None.

### Known gaps

- One answer per section protects less than one per value. In our trial, 17% of the values marked "Please check" were wrong.
- The refusal is not perfect: of nine other documents, one passed as a certificate. A refused file still counts toward the five uploads a day.
- On our 60 real certificates, one wrong name of a holder still counts as read.
- With an account, nothing records whether somebody used the email. Changes to it stay only in the browser tab.
- On old scans with damaged text, most values still need a look.

## v0.10.1 - 2026-12-28

Google's sign-in page says that people continue to Coverlane's own address. Until now, it named the address of our login service, which can look like a scam. Nothing else that people see changed.

### Changed

- Google sends people back to `/auth/google` on our site, and our server hands the result to Supabase. The way back works once, for ten minutes, and only in the browser that started ([ADR 37](docs/adr/0037-google-returns-to-us.md))
- Signing in with Google needs two new settings in the web app, `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Without them, the button is hidden

### Migration

None.

### Known gaps

- Google shows the address, not the name or the logo. That needs Google's verification, and probably a domain of our own.
- No automatic test signs in with Google for real. A person has to try it after the release.

## v0.10.0 - 2026-12-28

Clients can check their own certificates. Until now, the site called itself a demonstration and asked for made-up ones. People with an account can delete their data and send approved emails themselves, and the texts say what an early version means. How the app reads and checks certificates did not change.

### Added

- "Delete vendor" on its edit page, with its checks, certificates and emails, and "Delete everything" in the settings, with the account. Both ask first, and neither can be undone. Checks of a deleted vendor still count for the day's limits ([ADR 35](docs/adr/0035-clients-control-their-data.md))
- People with an account open an approved email in their own email app or copy its text. An email about a sample is never offered for sending, because the vendor can be real
- Terms, with a link on every page outside the app ([ADR 36](docs/adr/0036-an-early-version-for-clients.md))
- "Check your own certificate" on the landing page

### Changed

- The site calls itself an early version. The upload form asks only for certificates that a person may share, and says that an outside AI service reads them
- The privacy page says how to delete everything, that the AI service gets a certificate's text as it is, that a person's name can stay visible in the picture, and that there are no backups
- "Break it" is only in the demo, and only there do emails go to the test inbox that people see

### Migration

`20261228120000_delete_vendors_and_workspaces.sql` adds one table and the functions for deleting, and changes how `app.delete_ended_demos` is written, not what it deletes. It deletes nothing when it is applied, and v0.9.0 works with it.

### Known gaps

- There are no backups. A fault can lose data, so people must keep their originals.
- While a certificate is being read, nothing can be deleted. The app asks to try again in a minute.
- If someone uploads or decides in another tab in the moment of deleting, the files can be gone while the vendor or workspace stays. Deleting again removes the rest.
- An account that never named a company cannot delete itself. The privacy page says where to write.
- A deleted account can be created again on the same day, with a fresh upload limit.
- A lawyer has not checked the terms.

## v0.9.0 - 2026-12-28

The public pages show what the app finds, and corrected fields or a changed email are no longer lost when a person opens another page of the app. An audit of the live app found that the landing and sign-in pages looked plain, and nine bugs. All nine are fixed. How the app reads and checks certificates did not change.

### Added

- The landing page starts with the gap: one sample's four policies as bars, a line for the day when work starts, and one bar that ends before it. Below are the steps with parts of that certificate, its result and its email ([ADR 33](docs/adr/0033-the-gap-first.md))
- "Reject" asks first, because the email cannot be sent after it
- A page for a wrong address, for people who are signed in or in the demo, one for a crash outside the app, and a loading view as soon as a person opens another page of the app
- The Overview counts the vendors with "No issues found, please review"
- Shared links have a title and a picture, and phones have an icon for the app

### Changed

- Sign-in, "Welcome" and "Demo ended" look like the landing page. Sign-in says that new people get an account, shows clearly what went wrong, and offers the demo
- The privacy page is much shorter. It says who gets the data and why, such as an outside AI service, but no longer names these companies. It names only Google, because people sign in with it
- People with an account see "Open the app" on the public pages, instead of "Sign in" and "Try the demo"
- Results and new emails write dates as "Feb 28, 2026". The rules and the check of the AI's draft still use the exact form, so no instruction to the AI changed
- On a phone, a vendor's results come before the samples, and the demo notice takes two lines instead of four. On a large screen, the keyboard also reaches the results first, although the samples are on their left

### Fixed

- Corrected fields and a changed email stay while a person moves around in the app, only in the memory of the tab. Most browsers ask before a reload or closing the tab loses them. Signing out or leaving the app, such as with "Sign in to check your own", removes them without a question ([ADR 34](docs/adr/0034-typed-values-stay-in-the-tab.md))
- The search of the vendor list is still there after going back
- The keyboard keeps its place after saving, and goes to the field that is wrong
- A date in a result or a title no longer breaks across two lines

### Known gaps

- Other forms, such as a new vendor or the requirements, still lose what was typed when a person opens another page.
- Some browsers, such as Safari on iPhones, do not ask before a reload, so typed values are lost there. We know this from published browser data and did not try it on a phone.
- Emails that were drafted before this release keep their old dates.
- Nobody tested the app with a real screen reader. We ran an automatic accessibility test (axe) by hand on the changed screens, and it finds only a part of all problems.
- The picture of a shared link was not tried in a real chat, because it needs the live address.

## v0.8.0 - 2026-12-26

A person has less to answer if a certificate has a remark that the app cannot explain, such as the date of an event. On the saved readings of 60 real certificates, 13 have such a question. If a person answers "No", which was right on all 13, they give 81 answers on these instead of 176, and 439 instead of 534 on all 60. An answer is one tick or one typed value, and the question counts as one. The app reads certificates exactly as v0.7.1 does, so a person still confirms each one ([ADR 32](docs/adr/0032-one-question-for-remarks.md)).

### Added

- If a date or an amount outside the table of policies is the only reason to doubt some fields, the review page shows that line and asks once whether it changes or adds a date or limit. "No" settles these fields, but a missing policy still needs its own tick. "Yes, or I'm not sure" leaves each field to its own answer, as before
- A "No" is its own step in the history of a check, "Remarks set aside"

### Changed

- The review page no longer says that nothing confirms the values marked "Please check". That was not true for a limit that can be cut off

### Known gaps

- One wrong "No" accepts several values at once. Before, each needed its own tick.
- We have no real certificate on which "Yes" is right, so that was only tested with invented ones.
- The app does not ask if it read only the text, such as in the demo's samples or after Groq's free limit is used up. It also does not ask about more than five lines, or about a line on the certificate's page that could be a row of the table.
- If another page has a table of policies, its rows can be in the question. A wrong "No" can then set one aside.
- Certificates that were read before this release do not get the question.
- The answers were counted by a script. Nobody has timed a person.

## v0.7.1 - 2026-12-26

Fewer mistakes look certain on scans, and slightly more values need a person. On ten new scans, v0.7.0 showed three wrong values as read and suggested five wrong "yes" answers. On the same scans, this version shows no wrong value as read and suggests one wrong "yes". 57% of the fields are correct without a person, compared with 58% before ([results](docs/evals.md), whose table is from before the fix for limits).

### Changed

- A "yes" for additional insured or a waiver of subrogation that the AI takes only from the remarks is left empty if the text of the page has no remark about it ([ADR 30](docs/adr/0030-no-answer-without-support.md))
- When the app reads the picture, a policy number counts as read only if nothing else is in its box, or beside it if the form's layout is unknown. Otherwise, a person checks it. If the app fills in the number, they see all of that text

### Fixed

- If a scanner cut off the rest of $500,000, $500 no longer counts as read. On scans, and whenever the app reads the picture, a person checks each limit that ends its line with a comma or is under $10,000 ([ADR 31](docs/adr/0031-limits-cut-off.md))

### Known gaps

- We fixed the limits after we saw the ten scans, and did not test that on other new ones. A cut-off limit of $10,000 or more still counts as read if no comma is left at its end.
- Reading more values correctly on scans is still open. Four fixes helped on scans that we knew, but not on the ten new ones, so they are not in the app.
- On one of these scans, the app still reports an insurer as missing, although its letter is there.

## v0.7.0 - 2026-12-25

Fewer values on real certificates need a person, and pictures of the usual form show less to Groq. On 10 new certificates, 80% of the fields were correct without a person, compared with 67% before, and no wrong value was shown as read. These were easier than the ones that we tested for v0.6.0, because only one was a scan. It still misses our pass mark of 90%, so a person confirms every certificate ([results](docs/evals.md)).

### Added

- When the app reads the picture of the industry's standard form, it finds dates, limits, insurers and yes/no answers by their usual places, even if their own labels are unreadable. Enough other labels must be readable. Older editions, tilted pages and certificates read after Groq's free limit is used up are read as before ([ADR 29](docs/adr/0029-form-layout.md))
- Dates with dashes, such as 06-30-2027, are read in US order

### Changed

- If the form's layout is known, everything outside the boxes that the app reads is covered before a picture goes to Groq. Phone numbers that a scan split are then covered too, except in the table, and so are "Attn" lines in the boxes of the insured and the certificate holder. Some names can still be sent, and the privacy page says so
- If the form's layout is known, a date or limit counts as read only if it is in its own box, and is not just a part of what is there

### Fixed

- A page is no longer sent as a picture if the text behind it is upside down or sideways, because the wrong places were covered. The app reads its text instead. It still does not notice a turned scan with normal text behind it

## v0.6.1 - 2026-12-25

### Changed

- A release applies its own database changes to the live app. Before, someone had to do it by hand ([ADR 28](docs/adr/0028-automatic-migrations.md))
- The live app now reads scans and the industry's standard form from a picture of the page, as far as Groq's free limit allows

### Fixed

- The database commands in the deployment guide work on computers where the connection was cut off before
- The checks on GitHub no longer fail at random because another connection uses the database's or mail catcher's port

## v0.6.0 - 2026-12-25

Coverlane now handles real certificates better. We used 20 public ones to improve it and 10 new ones to test it. It still misses our pass mark, so a person confirms every certificate ([results](docs/evals.md)).

### Added

- Scans and the industry's standard form can be read from a picture of the page, which goes to Groq. Contact details and signatures are covered where the app finds them, but it can miss some. The text behind the picture must confirm each value. **This is off unless `GROQ_VISION_MODEL` is set, and still off in the live app.**
- If nothing confirms a value from the picture, the review screen fills it in and marks it "Please check". A person must correct it or tick that they compared it

### Changed

- More fields are read from the text of the industry's standard form, and uncertain ones on scans go to a person
- An AI reply that lacks some fields is used instead of refused
- The page says so if the bot check before a demo takes longer than three seconds
- A new logo

### Known gaps

- **The live app still reads only the text.** On the 10 new certificates, that got 49% of the fields right without a person, compared with 59% with the picture. Two wrong values looked certain, and 19 stated values were reported as missing. Reading the picture is turned on only after this release runs on both hosts.
- With the picture, one wrong value looked certain. That mistake is fixed, but not yet tested with new certificates.
- Scans stay the hardest. Even with the picture, 42% of their fields were right without a person.
- Files with more than five pages are refused. Of the first 20 real certificates, 17 were inside longer files, so we cut out their page first.
- Groq's free plan allows about one picture a minute, and an estimated 40 to 50 a day for all users together. After that, the app reads only the text.

## v0.5.0 - 2026-12-24

Coverlane is online at <https://coverlane-beta.vercel.app>, with a landing page and a new design. It runs on free hosts.

### Added

- A landing page and a privacy page
- One container for the API and worker on Render, the web app on Vercel, and a hosted Supabase project, with a [deployment guide](docs/deploy.md)
- A "waking up" message while the sleeping API starts, and a daily call that keeps the database in use
- A bot check with Cloudflare Turnstile before a new demo
- A menu, a Vendors page with search and filters, and an overview that counts what needs attention
- On the review screen: zoom and page buttons, a bar that leads to the next field that needs a person, and a view for phones
- A README with diagrams, measured results and known limitations

### Changed

- A new design for every screen
- The steps of a run are a timeline with technical details
- A database on another computer needs an encrypted connection with a checked certificate, or the app does not start
- Google sign-in now works with a real account

### Known gaps

- Accuracy on real certificates is unknown, and memory on the real host is unmeasured.
- No real person has been timed in the demo yet.

## v0.4.0 - 2026-12-23

Accounts, and a demo that anyone can try and break without one. It still runs only locally.

### Added

- Sign-in with an emailed link or Google, which also creates an account. Both are off by default. Google sign-in is not yet proven with real credentials.
- A page where a new user names their company, which creates their workspace
- Settings for the company name and its requirements. Changed requirements apply to new checks only, and the vendor page says if two compared checks had different requirements.
- "Try the demo", which opens a private workspace without an account and deletes it after 24 hours. Off by default.
- Three sample certificates with saved and labeled LLM replies: an expired policy, its corrected certificate, and a PDF with hidden instructions
- A "Break it" panel on the steps page of a sample. It starts a check in which one step fails on purpose, and shows how it recovers. Off by default.
- Limits: 5 uploads and 20 samples a day for each user and 3 retries for each check. If Groq's daily limit is used up, the check says so at once.

### Known gaps

- The goal is that a stranger can run, break and recover a sample in under two minutes. A script needed about 20 to 30 seconds for each fault, but no real person has been timed.

## v0.3.0 - 2026-12-23

The whole workflow in the browser, from uploading a certificate to an approved email. It runs locally with one sample account.

### Added

- Sign-in with Supabase Auth. The browser never holds a token that a script can read.
- Vendors, and certificate uploads to a private bucket in Supabase Storage
- A review screen that shows the PDF next to its fields and highlights where each value was found
- Confirming, correcting or ticking off every field that is missing or unclear
- Editing and approving an email in one step, or rejecting it
- A dashboard that groups vendors by issues found, expiring within 30 days, and no issues found
- Vendor history that shows what a corrected certificate fixed, left open or added
- A live page with each step of a check, when it happened and who did it
- `pnpm e2e`, one browser test of the whole workflow, which CI also runs

### Changed

- Text outside the visible part of a PDF page, and characters that nobody can see, are no longer read

## v0.2.0 - 2026-12-23

Certificate checks with a real LLM. There is still no user interface for them, and no result is final until a person confirms it.

### Added

- 29 synthetic certificates with known answers, ten of them held out from tuning
- Extraction of 24 fields with `openai/gpt-oss-120b` on Groq, each with the page and place it came from
- Code that accepts a value only if the document's own words confirm it, and otherwise marks the field unclear
- A pause until a person confirms or corrects the fields of every certificate
- PDFs read in a separate process with time and memory limits
- Requirements per organization and all eight rules, decided by code and never by the LLM
- Emails worded by the LLM and checked by code, with fixed wording if there is no usable draft
- `pnpm eval`, which measures extraction per field and how many emails pass the checks ([results](docs/evals.md))
- A script that compares paid models with the current one
- Recorded LLM replies, so tests and CI never call a live LLM

### Changed

- The sample rule is replaced by the eight rules, and `needs_review` is no longer an outcome

## v0.1.0 - 2026-12-22

Foundation and reliable core. There is no user interface for checks yet.

### Added

- Specification, delivery plan and architecture decision records
- API with validated settings, structured JSON logs and a health check that covers the database
- Web app shell with a single brand config and API types generated from the OpenAPI schema
- `pnpm dev` to start Postgres, the API, the worker and the web app, and `pnpm check` to run the checks
- CI for the backend, frontend, API types, secrets and dependency licenses
- Tenant tables with row-level security, restricted roles for the API and worker, and isolation tests
- Job queue in Postgres with leases, retries and recovery after a worker is killed
- Check workflow that evaluates a sample rule, drafts an email, pauses for approval and resumes after a crash
- Approved emails sent through an outbox to a fake inbox, exactly once even if the worker is killed between sending and saving
- Checks of corrected certificates linked to the earlier check
- Git hooks that block commits and pushes to `main` and `dev`
- Claude Code project rules, reviewer, permissions, check hooks and release steps
