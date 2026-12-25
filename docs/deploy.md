# Deployment

How Coverlane runs on free hosts, and how to set it up, change it and repair it. The reasons are in ADRs [6](adr/0006-free-hosting.md) and [23](adr/0023-container-and-hosted-secrets.md).

| Part | Host | Settings in this repository |
|---|---|---|
| Web app | Vercel, Washington DC (`iad1`) | `frontend/vercel.json` |
| API and worker | Render, Virginia, one container | `render.yaml`, `Dockerfile` |
| Database, sign-in, files | Supabase, US East | `supabase/migrations/` |
| Bot check | Cloudflare Turnstile | none |

Only a merge to `main` deploys, and it deploys both apps. Render waits until every check on that commit has passed, but Vercel does not. **Neither applies migrations.** Do that first, and keep each migration compatible with the version that is still running.

## Secrets

Enter them only on the host's own page. Never put one in a file, a chat or a command.

| Setting | Render | Vercel | Where it comes from |
|---|---|---|---|
| `API_DATABASE_URL`, `WORKER_DATABASE_URL` | yes | no | see below |
| `SUPABASE_SECRET_KEY` | yes | **never** | Supabase, API keys. It can read every file. |
| `GROQ_API_KEY` | yes | no | Groq, with Zero Data Retention on |
| `CRON_SECRET` | no | yes | 32 random letters and digits |
| Google client secret, Turnstile secret key | no | no | only in Supabase |

A database address looks like this. Copy the host from "Connect", "Session pooler" in Supabase, because it cannot be guessed. Use only letters and digits in the password, or some characters need escaping.

```
postgresql://coverlane_api.PROJECT:PASSWORD@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full
```

The worker's address starts with `coverlane_worker.PROJECT`. The app refuses to start without `sslmode=verify-full`.

## First setup

1. **Supabase project.** Create it in US East. Turn off the Data API, and turn on SSL enforcement. Download the certificate from the database settings. If it differs from `backend/supabase-ca.crt`, replace that file and commit it before you deploy. It is public.
2. **Tables.** Run this in PowerShell in the repository. Fill in the project and host. The first line asks for the database password without showing it. The preview lists what the last command applies. Without `--remote`, `db push` changes the database on your computer. Never add `--include-seed`, because the seed sets public passwords.

   ```powershell
   $env:PGPASSWORD = [Net.NetworkCredential]::new('', (Read-Host -AsSecureString)).Password
   $db = 'postgresql://postgres.PROJECT@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=backend/supabase-ca.crt'
   pnpm exec supabase db push --remote=$db --dry-run
   pnpm exec supabase db push --remote=$db
   Remove-Item Env:PGPASSWORD
   ```

3. **Passwords for the two restricted roles.** `\password` encrypts them before they leave your computer. It needs local Supabase running. The first command gives it the certificate that proves who answers. Fill in the project and host in the second.

   ```sh
   docker cp backend/supabase-ca.crt supabase_db_coverlane:/tmp/supabase-ca.crt
   docker exec -it supabase_db_coverlane psql "postgresql://postgres.PROJECT@HOST.pooler.supabase.com:5432/postgres?sslmode=verify-full&sslrootcert=/tmp/supabase-ca.crt"
   ```

   Then type `\password coverlane_api`, and after it `\password coverlane_worker`.
4. **Bucket.** Create the private bucket `certificates`, which accepts only `application/pdf` of up to 4 MB.
5. **Branch.** Both hosts read their settings from the branch they deploy. Choose `main`, once a release with these files is on it. In Render, the branch is under the service's settings. In Vercel, it is under Settings, Environments, Production. Also choose "Only build production" under Settings, Build and Deployment, Ignored Build Step, or Vercel publishes a preview of every pushed branch.
6. **Render.** Create a Blueprint from this repository. Render reads `render.yaml` and asks for the secrets.
   - Render wants a payment card, even for the free plan. Set the spend limit for build minutes to $0. Traffic above 5 GB a month costs money, and we found no limit for it, so look at the service's bandwidth now and then.
   - The current service was made by hand with "New Web Service", from the values in `render.yaml`. **A change to that file does not reach it.** Make the same change in Render's settings. The form there preselects a paid plan, so choose Free.
7. **Vercel.** Import the repository with `frontend` as its root directory, and allow files outside it. Set `API_URL`, `SITE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `CRON_SECRET`, `TURNSTILE_SITE_KEY`, `DEMO_ENABLED=true`, `BREAK_IT_ENABLED=true` and `GOOGLE_SIGN_IN_ENABLED=true`. **Choose only the Production environment for each.** If previews are ever turned on, an unreviewed branch must not reach the live data. A changed setting works only after a new deployment.
8. **Sign-in.** In Supabase, set the site URL, and allow only `SITE_URL/auth/callback` to send people back. Turn off email. For Google, make a project in Google Cloud:
   - On its branding page, enter the address of the site and of its privacy page, and add the site's domain.
   - Publish the app on the audience page. Otherwise only listed test users can sign in.
   - Create a client of the type "Web application". Its only redirect address is `https://PROJECT.supabase.co/auth/v1/callback`.
   - Turn on Google in Supabase with the client's ID and secret.
9. **Bot check.** Keep this order, or the demo stops working or stays unprotected: create the Turnstile widget, set its site key in Vercel and redeploy, turn on the check in Supabase with its secret key (choose Turnstile, because hCaptcha is preselected), and only then turn on anonymous sign-ins and raise their limit to 1000 an hour. The limit counts per address, and all visitors share those of Vercel.

Never run `supabase config push`. `supabase/config.jsonc` has the settings for this computer and would replace the live ones.

## Changing it

- **Turn on reading pictures (ADR 27):** only after both hosts run a release with ADRs 26 and 27, set `GROQ_VISION_MODEL=qwen/qwen3.8-27b` in Render. The worker's log then says `reads_pictures: true` when it starts. Upload a made-up scan and check that the log has no `picture_not_used`, which would mean that the text was read instead. To turn it off, remove the setting.
- **New migration:** apply it as in step 2 of the setup, before you merge the release to `main`.
- **Undo a deployment:** never go back past ADR 26 once the app reads pictures, because older versions cannot show the values it saves. Vercel has "Instant Rollback", and Render has "Rollback" on an earlier deployment. Neither undoes a migration. Write a new one instead. **After a rollback, neither host publishes new releases by itself.** Once the fix is merged, turn automatic deploys on again in Render's settings, and promote the fixed deployment in Vercel.
- **Replace a secret:** create the new one, enter it on the host, wait for the deployment, and then delete the old one. A new role password stops the running app until the host has the new address.

## If something is wrong

| Sign | Meaning |
|---|---|
| "Waking up" for more than three minutes | Open `/alive` on the Render address. If it answers but `/health` does not, the problem is the database. |
| `/health` says "unavailable" | Supabase may have paused the project. Restore it in its dashboard. The data stays. If it is running, the database address or the certificate in the image is wrong. |
| Render restarts again and again | Its log says `program_ended` and which program it was. A refused setting is named above that line. |
| Checks stay on "Checking" | Look for `worker_crashed` or `job_failed` in Render's log. |
| The daily call failed in Vercel | Read its answer. 401 means that `CRON_SECRET` changed without a new deployment, and 503 that the API did not wake up. |

Free Supabase projects have no backups. Everything here is demo data.
