// Before Claude finishes: type-check the side with uncommitted code changes, and lint the backend.
// ESLint is too slow to run here. `pnpm check` and CI run it.
// Exit code 2 sends the failures back to Claude to fix.
import { execFileSync } from "node:child_process";

import { changedSides, failureOf, nodeTool, pythonTool, readHookInput, root } from "./tools.mjs";

// Already sent back once. Let Claude finish and explain, instead of looping.
if (readHookInput().stop_hook_active) process.exit(0);

const status = execFileSync("git", ["status", "--porcelain", "--untracked-files=all"], {
  cwd: root,
  encoding: "utf8",
});
const changed = changedSides(status);
const checks = [];
if (changed.api) {
  checks.push(
    pythonTool("ruff", ["check"]),
    pythonTool("pyright", ["--pythonpath", pythonTool("python").file]),
  );
}
if (changed.web) {
  checks.push(nodeTool("tsc", "typescript/bin/tsc", ["--noEmit"]));
}

const failures = (await Promise.all(checks.map(failureOf))).filter(Boolean);
if (failures.length > 0) {
  console.error(`Fix these before finishing:\n\n${failures.join("\n\n")}`);
  process.exitCode = 2;
}
