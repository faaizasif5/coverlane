---
name: release
description: Release a finished phase from dev to main and tag it
argument-hint: "[version, such as v0.2.0]"
disable-model-invocation: true
---

# Release $ARGUMENTS

The owner merges. Stop wherever this says to wait.

1. **Check the phase is finished.** Fetch, then confirm that:
   - every branch in this phase is marked done in `docs/plan.md`
   - the phase's "Done when" condition is met, with evidence
   - `CHANGELOG.md` on `dev` has a dated entry for $ARGUMENTS
   - the tag $ARGUMENTS does not exist
   - `main` and `dev` on GitHub both require the `backend`, `frontend`, `api-types`, `secrets`, `tooling`, `e2e` and `container` checks
   - `main` allows merge commits: "require linear history" and "require branches to be up to date" are off
   - `git diff --name-status origin/main...origin/dev -- supabase/migrations` shows only added files, and each is newer than the newest one on `main`. The live database never gets a change to an applied one
   - each of them works with the version that is live now (ADR 28)
   - `gh secret list --env production` shows `MIGRATION_DATABASE_ADDRESS` and `MIGRATION_DATABASE_PASSWORD`
   - `gh api repos/{owner}/{repo}/environments/production/deployment-branch-policies` allows only `main`

   If anything is missing, stop and report it. Fix it through a normal pull request to `dev`.
2. **Open the release pull request:** `gh pr create --base main --head dev --title "release: $ARGUMENTS"`, with the changelog entry as the body. List each new migration below it, and say if it deletes or rewrites data. The merge applies them to the live database.
3. **Report the CI result and wait.** Tell the owner to choose **Create a merge commit**, not squash, and to keep the `dev` branch.
4. **After the owner confirms the merge,** fetch and check that `origin/main` contains `origin/dev`. Then create an annotated tag on that merge commit and push only the tag. Both hosts deploy the merge. Check that the `migrate` job passed, that Vercel's Deployment Checks name every job in `ci.yml`, that Vercel published this commit if the web app changed, that Render deploys `main` with Auto-Deploy on "After CI Checks Pass", and that the live link works in a private window.
5. **Close the phase.** Explain what was built, the main decisions and trade-offs, and how to verify it. Then wait for approval to start the next phase.
