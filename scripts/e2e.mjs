// Completes the whole workflow in a real browser. Usage: pnpm e2e [Playwright options]
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { parseEnv } from "node:util";

import { MAIL_URL, readLocalSupabase, requireTools, startSupabase } from "./local-supabase.mjs";

function run(command, cwd, env) {
  return spawnSync(command, { cwd, env, stdio: "inherit", shell: true }).status === 0;
}

requireTools();
process.env.SUPABASE_TELEMETRY_DISABLED = "1";
const { SUPABASE_URL } = parseEnv(readFileSync(".env.example", "utf8"));
await startSupabase(SUPABASE_URL);
const { PUBLISHABLE_KEY, SECRET_KEY } = readLocalSupabase();
// The test signs up with it, and cleaning up deletes the account.
const E2E_EMAIL = `e2e-${Date.now()}@example.com`;

// Never read .env: nothing here may reach a hosted project or call an LLM.
const web = {
  ...process.env,
  DEMO_ENABLED: "true",
  BREAK_IT_ENABLED: "true",
  SUPABASE_URL,
  SUPABASE_PUBLISHABLE_KEY: PUBLISHABLE_KEY,
  EMAIL_SIGN_IN_ENABLED: "true",
  PASSWORD_SIGN_IN_ENABLED: "false",
  GOOGLE_SIGN_IN_ENABLED: "false",
  SITE_URL: "http://localhost:3100",
  // Only for this test. The host sends the real one with its daily call.
  CRON_SECRET: "e2e-daily-call",
  E2E_EMAIL,
  E2E_MAIL_URL: MAIL_URL,
};
// The web app does not get this one, which can read every file (ADR 15).
const backend = { ...process.env, SUPABASE_URL, SUPABASE_SECRET_KEY: SECRET_KEY, E2E_EMAIL };
const stack = (command) =>
  run(`uv run python tests/integration/e2e_stack.py ${command}`, "backend", backend);

if (!stack("prepare")) process.exit(1);
const options = process.argv.slice(2).join(" ");
const passed =
  run("pnpm build", "frontend", web) &&
  run(`pnpm exec playwright test ${options}`, "frontend", {
    ...web,
    E2E_STORAGE_KEY: SECRET_KEY,
  });
const cleaned = stack("clean");
process.exit(passed && cleaned ? 0 : 1);
