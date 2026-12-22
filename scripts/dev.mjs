// Starts local Postgres, the API and the web app. Usage: pnpm dev
import { spawnSync } from "node:child_process";
import { constants, copyFileSync } from "node:fs";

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

function startDatabase() {
  const { status } = spawnSync("pnpm exec supabase db start", { stdio: "inherit", shell: true });
  if (status !== 0) {
    console.error("Could not start local Postgres. Is Docker running?");
    process.exit(1);
  }
}

requireTool("uv", "https://docs.astral.sh/uv/getting-started/installation/");
requireTool("docker", "https://docs.docker.com/get-started/get-docker/");
createEnvFileIfMissing();
process.loadEnvFile(".env");
process.env.SUPABASE_TELEMETRY_DISABLED = "1";
startDatabase();

// Uvicorn's own --reload sends Ctrl+C on Windows, which also stops the web app.
const apiCommand =
  'uv run watchfiles --filter python "uvicorn --factory coverlane.api.app:create_app" src';

const { result } = concurrently(
  [
    { name: "api", command: apiCommand, cwd: "backend" },
    { name: "web", command: "pnpm dev", cwd: "frontend" },
  ],
  { killOthersOn: ["failure", "success"], prefixColors: ["cyan", "green"] },
);

result.catch(() => process.exit(1));
