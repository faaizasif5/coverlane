import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { after, before, test } from "node:test";

import { changedSides } from "../.claude/hooks/tools.mjs";

const hooks = path.join(import.meta.dirname, "..", ".githooks");
let temp;
let repo;

function git(...args) {
  return spawnSync("git", args, { cwd: repo, encoding: "utf8" });
}

before(() => {
  temp = mkdtempSync(path.join(os.tmpdir(), "coverlane-hooks-"));
  repo = path.join(temp, "repo");
  const remote = path.join(temp, "remote.git");
  execFileSync("git", ["init", "--quiet", "--bare", remote]);
  execFileSync("git", ["init", "--quiet", "--initial-branch=feat/example", repo]);
  git("config", "user.name", "Test");
  git("config", "user.email", "test@example.com");
  git("config", "core.hooksPath", hooks);
  git("remote", "add", "origin", remote);
});

after(() => rmSync(temp, { recursive: true, force: true }));

test("a feature branch and a tag can be committed and pushed", () => {
  assert.equal(git("commit", "--allow-empty", "-m", "first").status, 0);
  assert.equal(git("push", "origin", "feat/example").status, 0);
  git("tag", "v0.0.1");
  assert.equal(git("push", "origin", "v0.0.1").status, 0);
});

for (const branch of ["main", "dev"]) {
  test(`commits on ${branch} are blocked`, () => {
    git("switch", "--quiet", "--create", branch);
    const result = git("commit", "--allow-empty", "-m", "direct");
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /Commit blocked/);
  });

  test(`pushes to ${branch} are blocked from any branch`, () => {
    const result = git("push", "origin", `feat/example:${branch}`);
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /Push blocked/);
  });
}

test("the finish check covers only the side whose code changed", () => {
  assert.deepEqual(changedSides(""), { api: false, web: false });
  assert.deepEqual(changedSides("?? docs/spec.md\n M README.md\n"), { api: false, web: false });
  assert.deepEqual(changedSides(" M backend/src/coverlane/settings.py\n"), { api: true, web: false });
  assert.deepEqual(changedSides(" M backend/uv.lock\n"), { api: true, web: false });
  assert.deepEqual(changedSides("?? frontend/src/app/page.tsx\n"), { api: false, web: true });
  assert.deepEqual(changedSides(" M brand.json\n"), { api: false, web: true });
  assert.deepEqual(changedSides("R  frontend/src/a.ts -> frontend/src/b.ts\n"), {
    api: false,
    web: true,
  });
});
