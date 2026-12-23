// Starts local Supabase, the API, the worker and the web app. Usage: pnpm dev
import { spawnSync } from "node:child_process";
import { constants, copyFileSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

import concurrently from "concurrently";

import { createSampleAccount, SAMPLE_ACCOUNT } from "./sample-account.mjs";

// Everything that `supabase start` offers except Postgres, Auth, Storage and the gateway in front of them.
const UNUSED_SERVICES = [
  "realtime",
  "imgproxy",
  "mailpit",
  "postgrest",
  "postgres-meta",
  "studio",
  "edge-runtime",
  "logflare",
  "vector",
  "supavisor",
];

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
    console.error(`Your .env is missing ${missing.join(", ")}. See .env.example.`);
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

/** Reads the address and keys of local Supabase, which are different from any hosted project's. */
function readLocalSupabase() {
  const { stdout } = spawnSync("pnpm exec supabase status -o env", {
    encoding: "utf8",
    shell: true,
  });
  return parseEnv(stdout);
}

async function areServicesRunning() {
  try {
    const paths = ["auth/v1/health", "storage/v1/status"];
    const replies = await Promise.all(
      paths.map((path) => fetch(`${process.env.SUPABASE_URL}/${path}`)),
    );
    return replies.every(({ ok }) => ok);
  } catch {
    return false;
  }
}

async function startSupabase() {
  const start = `start --exclude ${UNUSED_SERVICES.join(",")}`;
  const failure = "Could not start local Supabase. Is Docker running?";
  runSupabase(start, failure);
  if (await areServicesRunning()) return;
  // "start" does nothing if only some of them are running. Stopping keeps the data.
  runSupabase("stop", "Could not restart local Supabase.");
  runSupabase(start, failure);
}

requireTool("uv", "https://docs.astral.sh/uv/getting-started/installation/");
requireTool("docker", "https://docs.docker.com/get-started/get-docker/");
createEnvFileIfMissing();
process.loadEnvFile(".env");
requireSettings();
process.env.SUPABASE_TELEMETRY_DISABLED = "1";
await startSupabase();
// "start" applies migrations only to a new database, so apply any that were added since.
runSupabase("db push --include-seed --yes", "Could not apply the database migrations.");
// "start" creates buckets only with a new database, too.
runSupabase("seed buckets --yes", "Could not create the storage bucket.");

const localSupabase = readLocalSupabase();
process.env.SUPABASE_PUBLISHABLE_KEY = localSupabase.PUBLISHABLE_KEY;
await createSampleAccount(process.env.SUPABASE_URL, localSupabase.SECRET_KEY);
console.log(`Sign in with ${SAMPLE_ACCOUNT.email} and ${SAMPLE_ACCOUNT.password}`);

// It can read every file, so the web app does not get it (ADR 15).
const storageKey = { SUPABASE_SECRET_KEY: localSupabase.SECRET_KEY };
// One from .env would otherwise reach every app.
delete process.env.SUPABASE_SECRET_KEY;

// Uvicorn's own --reload sends Ctrl+C on Windows, which also stops the web app.
const reloading = (command) => `uv run watchfiles --filter python "${command}" src`;

const { result } = concurrently(
  [
    {
      name: "api",
      command: reloading("uvicorn --factory coverlane.api.app:create_app"),
      cwd: "backend",
      env: storageKey,
    },
    {
      name: "worker",
      command: reloading("coverlane-worker"),
      cwd: "backend",
      env: storageKey,
    },
    { name: "web", command: "pnpm dev", cwd: "frontend" },
  ],
  { killOthersOn: ["failure", "success"], prefixColors: ["cyan", "yellow", "green"] },
);

result.catch(() => process.exit(1));
