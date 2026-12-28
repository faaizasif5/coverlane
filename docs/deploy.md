# Deployment

How Coverlane runs on free hosts, and how to set it up, change it and repair it. The reasons are in ADRs [6](adr/0006-free-hosting.md), [23](adr/0023-container-and-hosted-secrets.md) and [28](adr/0028-automatic-migrations.md).

| Part | Host | Settings in this repository |
|---|---|---|
| Web app | Vercel, Washington DC (`iad1`) | `frontend/vercel.json` |
| API and worker | Render, Virginia, one container | `render.yaml`, `Dockerfile` |
| Database, sign-in, files | Supabase, US East | `supabase/migrations/` |
| Bot check | Cloudflare Turnstile | none |

Only a merge to `main` deploys, and it deploys both apps. CI's `migrate` job applies new migrations to the database at the same time. Both hosts wait until that job and every other check on the commit have passed. Then the web app is usually first, because Render starts to build the API only at that point.

**So each migration must work with the version that is still running, and a new web app must work with the old API for some minutes.**

## Secrets

Enter them only on the host's own page. Never put one in a file, a chat or a command.

| Setting | Render | Vercel | Where it comes from |
|---|---|---|---|
| `API_DATABASE_URL`, `WORKER_DATABASE_URL` | yes | no | see below |
| `SUPABASE_SECRET_KEY` | yes | **never** | Supabase, API keys. It can read every file. |
| `GROQ_API_KEY` | yes | no | Groq, with Zero Data Retention on |
| `CRON_SECRET` | no | yes | 32 random letters and digits |
| Password of `postgres` | **never** | **never** | Supabase, database settings. GitHub has it for the `migrate` job (step 3). |
| `GOOGLE_CLIENT_SECRET` | no | yes, as "Sensitive" | Google Cloud, the client's page. Supabase has it too, so change both. |
| Turnstile secret key | no | no | only in Supabase |

A database address looks like this. Copy the host from "Connect", "Session pooler" in Supabase, because it cannot be guessed. Use only letters and digits in the password, or some characters need escaping.

```
postgresql://coverlane_api.PROJECT:PASSWORD@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full
```

The worker's address starts with `coverlane_worker.PROJECT`. The app refuses to start without `sslmode=verify-full`.

## First setup

1. **Supabase project.** Create it in US East. Turn off the Data API, and turn on SSL enforcement. Download the certificate from the database settings. If it differs from `backend/supabase-ca.crt`, replace that file and commit it before you deploy. It is public.
2. **Tables.** Run this in PowerShell in the repository. Fill in the project and host. The second line asks for the database password without showing it. The preview lists what the last command applies. Without `--remote`, `db push` changes the database on your computer. Never add `--include-seed`, because the seed sets public passwords. `BUN_OPTIONS` avoids a problem that we had from one computer: the server dropped the longer first message of TLS 1.3, and the tool said "Socket is closed".

   ```powershell
   $env:BUN_OPTIONS = '--tls-max-v1.2'
   $env:PGPASSWORD = [Net.NetworkCredential]::new('', (Read-Host -AsSecureString)).Password
   $db = 'postgresql://postgres.PROJECT@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=backend/supabase-ca.crt'
   pnpm exec supabase db push --remote=$db --dry-run
   pnpm exec supabase db push --remote=$db
   Remove-Item Env:PGPASSWORD, Env:BUN_OPTIONS
   ```

3. **Later migrations.** In GitHub's settings, create the environment `production` and allow only the branch `main` to use it. Give it two secrets:
   - `MIGRATION_DATABASE_ADDRESS`: `postgresql://postgres.PROJECT@HOST.pooler.supabase.com:5432/postgres`, without a password and without anything after it
   - `MIGRATION_DATABASE_PASSWORD`: the password of `postgres`
4. **Passwords for the two restricted roles.** `\password` encrypts them before they leave your computer. It needs local Supabase running. The first command gives it the certificate that proves who answers. Fill in the project and host in the second.

   ```sh
   docker cp backend/supabase-ca.crt supabase_db_coverlane:/tmp/supabase-ca.crt
   docker exec -it supabase_db_coverlane psql "postgresql://postgres.PROJECT@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=/tmp/supabase-ca.crt&ssl_max_protocol_version=TLSv1.2"
   ```

   Then type `\password coverlane_api`, and after it `\password coverlane_worker`.
5. **Bucket.** Create the private bucket `certificates`, which accepts only `application/pdf` of up to 4 MB.
6. **Branch.** Both hosts read their settings from the branch they deploy. Choose `main`, once a release with these files is on it. In Render, the branch is under the service's settings. In Vercel, it is under Settings, Environments, Production. Also choose "Only build production" under Settings, Build and Deployment, Ignored Build Step, or Vercel publishes a preview of every pushed branch.
7. **Render.** Create a Blueprint from this repository. Render reads `render.yaml` and asks for the secrets.
   - Render wants a payment card, even for the free plan. Set the spend limit for build minutes to $0. Traffic above 5 GB a month costs money, and we found no limit for it, so look at the service's bandwidth now and then.
   - The current service was made by hand with "New Web Service", from the values in `render.yaml`. **A change to that file does not reach it.** Make the same change in Render's settings. The form there preselects a paid plan, so choose Free. Set Auto-Deploy to "After CI Checks Pass", or a new API can start before its migrations.
8. **Vercel.** Import the repository with `frontend` as its root directory, and allow files outside it. Set `API_URL`, `SITE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `CRON_SECRET`, `TURNSTILE_SITE_KEY`, `DEMO_ENABLED=true`, `BREAK_IT_ENABLED=true`, `GOOGLE_SIGN_IN_ENABLED=true`, `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Without the last two, nobody can sign in with Google. **Choose only the Production environment for each.** If previews are ever turned on, an unreviewed branch must not reach the live data. A changed setting works only after a new deployment. Once CI has run on `main`, add all its jobs under Settings, Build and Deployment, Deployment Checks: choose GitHub, and turn on "Show All Checks". Without them, a new web app can go live before its database is ready, or although a check failed.
9. **Sign-in.** In Supabase, set the site URL, and allow only `SITE_URL/auth/callback` to send people back. Turn off email. For Google, make a project in Google Cloud:
   - On its branding page, enter the address of the site, of its privacy page and of its terms (`/terms`), and add the site's domain.
   - Publish the app on the audience page. Otherwise only listed test users can sign in.
   - Create a client of the type "Web application". Its redirect addresses are `SITE_URL/auth/google` (ADR 37), and `https://PROJECT.supabase.co/auth/v1/callback`, which v0.10.0 and older versions need after a rollback.
   - Turn on Google in Supabase with the client's ID and secret. Leave "Skip nonce checks" off.
10. **Bot check.** Keep this order, or the demo stops working or stays unprotected: create the Turnstile widget, set its site key in Vercel and redeploy, turn on the check in Supabase with its secret key (choose Turnstile, because hCaptcha is preselected), and only then turn on anonymous sign-ins and raise their limit to 1000 an hour. The limit counts per address, and all visitors share those of Vercel.

Never run `supabase config push`. `supabase/config.jsonc` has the settings for this computer and would replace the live ones.

## Changing it

- **Uploads per day (ADR 19):** 10 for each user. To change it, set `UPLOADS_PER_DAY` in Render, which restarts the API. The web app needs no change.
- **Reading pictures (ADR 27)** has been on since 2026-12-25, after both hosts ran v0.6.0. To turn it on for a new service, set `GROQ_VISION_MODEL=qwen/qwen3.8-27b` in Render. The worker's log then says `reads_pictures: true` when it starts. Upload a made-up scan and check that the log has no `picture_not_used`, which would mean that the text was read instead. To turn it off, remove the setting.
- **New migration:** nothing to do by hand. The `migrate` job applies it when you merge the release. Its log names the server and each migration that it applies, or says that the database is up to date.
- **Add or rename a CI job:** Vercel, GitHub's branch protection and the release steps in `.claude/skills/release/SKILL.md` know a job only by its name. Vercel offers a new name only after the job has run on `main`. So remove an old name there before the release, and add the new one after it. Vercel does not wait for that job in between.
- **Make this repository private:** GitHub's free plan then ignores the environment, and the job fails. Store the same two secrets as repository secrets, and remove the line `environment: production` from `.github/workflows/ci.yml`. Any branch can use them then, so let nobody push whom you would not give the database.
- **Undo a deployment:** never go back past ADR 26 once the app reads pictures, because older versions cannot show the values it saves. Vercel has "Instant Rollback", and Render has "Rollback" on an earlier deployment. Neither undoes a migration. Write a new one instead. **After a rollback, neither host publishes new releases by itself.** Once the fix is merged, set Auto-Deploy to "After CI Checks Pass" again in Render's settings, and promote the fixed deployment in Vercel.
- **Google sign-in through our own address (ADR 37, v0.10.1):** before the release, add `SITE_URL/auth/google` to the client's redirect addresses in Google Cloud, and `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in Vercel. Without the settings, the Google button disappears, and nobody can sign in to their account. Afterwards, sign in with an account that has vendors, and check that they are still there.
- **Replace a secret:** create the new one, enter it on the host, wait for the deployment, and then delete the old one. A new role password stops the running app until the host has the new address. After a new password for `postgres`, change `MIGRATION_DATABASE_PASSWORD` in GitHub.

## If something is wrong

| Sign | Meaning |
|---|---|
| "Waking up" for more than three minutes | Open `/alive` on the Render address. If it answers but `/health` does not, the problem is the database. |
| `/health` says "unavailable" | Supabase may have paused the project. Restore it in its dashboard. The data stays. If it is running, the database address or the certificate in the image is wrong. |
| Render restarts again and again | Its log says `program_ended` and which program it was. A refused setting is named above that line. |
| The `migrate` check failed | Both hosts keep the old version. A migration that failed left nothing behind, and earlier ones stay. Its log says which of the cases below it is. **After the repair, wait until all checks have passed, and see if both hosts published the commit. If not, use "Manual Deploy" in Render, and "Force Promote" in Vercel, which skips the checks.** |
| Its log says "missing" or "No line was safe to show" | Check the two secrets from step 3. |
| "failed to connect" | If it is the connection and not the password, run the failed job again. |
| Only a code, such as "SQLSTATE 23505" | The log is public, so it hides the database's message. Run the preview and then `db push` from step 2 on your computer to see it. Fix it in a new release. |
| "Found local migration files to be inserted before" | A migration is older than the newest applied one. If neither needs the other, apply it with `--include-all` in the preview and in `db push`, and then run the failed job again. |
| Checks stay on "Checking" | Look for `worker_crashed` or `job_failed` in Render's log. |
| The daily call failed in Vercel | Read its answer. 401 means that `CRON_SECRET` changed without a new deployment, and 503 that the API did not wake up. |

## Limits of the free plans

- **No backups.** Free Supabase projects have none, and clients upload real certificates. The privacy page and the terms say so. A deleted or broken row is gone.
- **Vercel's Hobby plan is only for personal or non-commercial use** ([terms](https://vercel.com/legal/terms)), and Vercel can remove a site from it.
