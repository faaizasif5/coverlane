// Starts local Postgres, the API, the worker and the web app. Usage: pnpm dev
import { spawnSync } from "node:child_process";
import { constants, copyFileSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

import concurrently from "concurrently";

function requireTool(name, helpUrl) {
  if (spawnSync(name, ["--version"], { stdio: "ignore" }).error) {
    console.error(`${name} is required but was not found. See ${helpUrl}`);
    process.exit(1);
  }
}

function createEnvFileIfMissing() {
  try {
    copyFileSync(".env.example", ".env", constants.COPYFILE_EXCL);
    console.log("Created .env from .env.example");
  } catch (error) {
    if (error.code !== "EEXIST") throw error;
  }
}

function requireSettings() {
  const names = Object.keys(parseEnv(readFileSync(".env.example", "utf8")));
  const missing = names.filter((name) => !process.env[name]);
  if (missing.length > 0) {
    console.error(`Your .env is missing ${missing.join(", ")}. Copy them from .env.example.`);
    process.exit(1);
  }
}

function runSupabase(command, failureMessage) {
  const { status } = spawnSync(`pnpm exec supabase ${command}`, { stdio: "inherit", shell: true });
  if (status !== 0) {
    console.error(failureMessage);
    process.exit(1);
  }
}

requireTool("uv", "https://docs.astral.sh/uv/getting-started/installation/");
requireTool("docker", "https://docs.docker.com/get-started/get-docker/");
createEnvFileIfMissing();
process.loadEnvFile(".env");
requireSettings();
process.env.SUPABASE_TELEMETRY_DISABLED = "1";
runSupabase("db start", "Could not start local Postgres. Is Docker running?");
// "db start" applies migrations only to a new database, so apply any that were added since.
runSupabase("db push --include-seed --yes", "Could not apply the database migrations.");

// Uvicorn's own --reload sends Ctrl+C on Windows, which also stops the web app.
const reloading = (command) => `uv run watchfiles --filter python "${command}" src`;

const { result } = concurrently(
  [
    {
      name: "api",
      command: reloading("uvicorn --factory coverlane.api.app:create_app"),
      cwd: "backend",
    },
    { name: "worker", command: reloading("coverlane-worker"), cwd: "backend" },
    { name: "web", command: "pnpm dev", cwd: "frontend" },
  ],
  { killOthersOn: ["failure", "success"], prefixColors: ["cyan", "yellow", "green"] },
);

result.catch(() => process.exit(1));
