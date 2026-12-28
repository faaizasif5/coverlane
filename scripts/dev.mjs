// Starts local Supabase, the API, the worker and the web app. Usage: pnpm dev
import { constants, copyFileSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

import concurrently from "concurrently";

import {
  MAIL_URL,
  readLocalSupabase,
  requireTools,
  runSupabase,
  startSupabase,
} from "./local-supabase.mjs";
import { createSampleAccount, SAMPLE_ACCOUNT } from "./sample-account.mjs";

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
    console.error(
      `Your .env is missing ${missing.join(", ")}. See .env.example.`,
    );
    process.exit(1);
  }
}

requireTools();
createEnvFileIfMissing();
process.loadEnvFile(".env");
requireSettings();
process.env.SUPABASE_TELEMETRY_DISABLED = "1";
await startSupabase(process.env.SUPABASE_URL);
// "start" applies migrations only to a new database, so apply any that were added since.
runSupabase(
  "db push --include-seed --yes",
  "Could not apply the database migrations.",
);

const localSupabase = readLocalSupabase();
process.env.SUPABASE_PUBLISHABLE_KEY = localSupabase.PUBLISHABLE_KEY;
await createSampleAccount(process.env.SUPABASE_URL, localSupabase.SECRET_KEY);
console.log(
  `Sign in with ${SAMPLE_ACCOUNT.email} and ${SAMPLE_ACCOUNT.password}`,
);

// Off by default, but safe here: emails never leave this computer.
process.env.EMAIL_SIGN_IN_ENABLED = "true";
process.env.PASSWORD_SIGN_IN_ENABLED = "true";
process.env.SITE_URL = "http://localhost:3000";
process.env.DEMO_ENABLED = "true";
process.env.BREAK_IT_ENABLED = "true";
console.log(`Or use any email address. The links arrive at ${MAIL_URL}`);

// It can read every file, so the web app does not get it (ADR 15).
const storageKey = { SUPABASE_SECRET_KEY: localSupabase.SECRET_KEY };
// One from .env would otherwise reach every app.
delete process.env.SUPABASE_SECRET_KEY;

// Only the web app signs people in with Google (ADR 37).
const googleSecret = {
  GOOGLE_CLIENT_SECRET: process.env.GOOGLE_CLIENT_SECRET ?? "",
};
delete process.env.GOOGLE_CLIENT_SECRET;

// Uvicorn's own --reload sends Ctrl+C on Windows, which also stops the web app.
const reloading = (command) =>
  `uv run watchfiles --filter python "${command}" src`;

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
    { name: "web", command: "pnpm dev", cwd: "frontend", env: googleSecret },
  ],
  {
    killOthersOn: ["failure", "success"],
    prefixColors: ["cyan", "yellow", "green"],
  },
);

result.catch(() => process.exit(1));
