import { defineConfig, devices } from "@playwright/test";

const WEB_URL = "http://localhost:3100";
const API_URL = "http://127.0.0.1:8100";
const STACK = "uv run python tests/integration/e2e_stack.py";

// Other ports than `pnpm dev`, so both can run. Start it with `pnpm e2e`, which prepares the rest.
const backend = {
  cwd: "../backend",
  env: { SUPABASE_SECRET_KEY: process.env.E2E_STORAGE_KEY ?? "" },
};

export default defineConfig({
  testDir: "e2e",
  forbidOnly: Boolean(process.env.CI),
  // A test that passes only sometimes points to a real problem.
  retries: 0,
  // One worker reads every certificate, so more browsers would only wait for each other.
  workers: 2,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: WEB_URL,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    { ...backend, command: `${STACK} api`, url: `${API_URL}/health` },
    { ...backend, command: `${STACK} worker` },
    {
      command: "pnpm exec next start --port 3100",
      url: `${WEB_URL}/sign-in`,
      // It must not get the key that can read every file (ADR 15).
      env: { API_URL, E2E_STORAGE_KEY: "" },
    },
    {
      command: "pnpm exec next start --port 3101",
      url: "http://localhost:3101/sign-in",
      // Cloudflare's own site key for tests.
      env: {
        API_URL,
        E2E_STORAGE_KEY: "",
        TURNSTILE_SITE_KEY: "1x00000000000000000000AA",
        // Not real ones. No test gets as far as using them.
        GOOGLE_SIGN_IN_ENABLED: "true",
        GOOGLE_CLIENT_ID: "e2e-google-client",
        GOOGLE_CLIENT_SECRET: "e2e-google-secret",
      },
    },
    {
      command: "pnpm exec next start --port 3102",
      url: "http://localhost:3102/sign-in",
      // Nothing listens there, as while the API sleeps.
      env: {
        API_URL: "http://127.0.0.1:8199",
        E2E_STORAGE_KEY: "",
        GOOGLE_SIGN_IN_ENABLED: "true",
        GOOGLE_CLIENT_ID: "e2e-google-client",
        GOOGLE_CLIENT_SECRET: "",
      },
    },
    {
      command: "pnpm exec next start --port 3103",
      url: "http://localhost:3103/sign-in",
      // A test listens there and never answers.
      env: {
        API_URL,
        E2E_STORAGE_KEY: "",
        SUPABASE_URL: "http://127.0.0.1:8198",
      },
    },
  ],
});
