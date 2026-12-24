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
   - every migration on `dev` is already applied to the hosted project (`docs/deploy.md`)

   If anything is missing, stop and report it. Fix it through a normal pull request to `dev`. Apply a missing migration by hand, as the deployment guide says.
2. **Open the release pull request:** `gh pr create --base main --head dev --title "release: $ARGUMENTS"`, with the changelog entry as the body.
3. **Report the CI result and wait.** Tell the owner to choose **Create a merge commit**, not squash, and to keep the `dev` branch.
4. **After the owner confirms the merge,** fetch and check that `origin/main` contains `origin/dev`. Then create an annotated tag on that merge commit and push only the tag. Both hosts deploy the merge. Check that Render deploys `main` with Auto-Deploy on, and try the live link in a private window.
5. **Close the phase.** Explain what was built, the main decisions and trade-offs, and how to verify it. Then wait for approval to start the next phase.
