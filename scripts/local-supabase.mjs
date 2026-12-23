// Starts and describes the Supabase services that run on this computer.
import { spawnSync } from "node:child_process";
import { parseEnv } from "node:util";

// Everything that `supabase start` offers except Postgres, Auth, Storage, the gateway in front of
// them, and Mailpit, which catches every email that Auth sends.
const UNUSED_SERVICES = [
  "realtime",
  "imgproxy",
  "postgrest",
  "postgres-meta",
  "studio",
  "edge-runtime",
  "logflare",
  "vector",
  "supavisor",
];

/** Where Mailpit shows the emails that Auth sends on this computer. */
export const MAIL_URL = "http://127.0.0.1:54324";

function requireTool(name, helpUrl) {
  if (spawnSync(name, ["--version"], { stdio: "ignore" }).error) {
    console.error(`${name} is required but was not found. See ${helpUrl}`);
    process.exit(1);
  }
}

export function requireTools() {
  requireTool("uv", "https://docs.astral.sh/uv/getting-started/installation/");
  requireTool("docker", "https://docs.docker.com/get-started/get-docker/");
}

export function runSupabase(command, failureMessage) {
  const { status } = spawnSync(`pnpm exec supabase ${command}`, { stdio: "inherit", shell: true });
  if (status !== 0) {
    console.error(failureMessage);
    process.exit(1);
  }
}

/** Reads the address and keys of local Supabase, which are different from any hosted project's. */
export function readLocalSupabase() {
  const { stdout } = spawnSync("pnpm exec supabase status -o env", {
    encoding: "utf8",
    shell: true,
  });
  return parseEnv(stdout);
}

async function areServicesRunning(url) {
  try {
    const urls = [`${url}/auth/v1/health`, `${url}/storage/v1/status`, `${MAIL_URL}/livez`];
    const replies = await Promise.all(urls.map((address) => fetch(address)));
    return replies.every(({ ok }) => ok);
  } catch {
    return false;
  }
}

/** Starts the services, with the storage bucket. The URL is where they should answer. */
export async function startSupabase(url) {
  const start = `start --exclude ${UNUSED_SERVICES.join(",")}`;
  const failure = "Could not start local Supabase. Is Docker running?";
  runSupabase(start, failure);
  if (!(await areServicesRunning(url))) {
    // "start" does nothing if only some of them are running. Stopping keeps the data.
    runSupabase("stop", "Could not restart local Supabase.");
    runSupabase(start, failure);
  }
  // "start" creates buckets only with a new database.
  runSupabase("seed buckets --yes", "Could not create the storage bucket.");
}
