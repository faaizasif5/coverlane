// Applies new migrations to the live database. Only CI's "migrate" job runs this (ADR 28).
import { spawnSync } from "node:child_process";

import { appliedEverything, publicLines } from "./migration-output.mjs";

const { MIGRATION_DATABASE_ADDRESS: address, PGPASSWORD: password } = process.env;
if (!address || !password) {
  console.error("::error::The database's address or password is missing. See docs/deploy.md.");
  process.exit(1);
}

const remote = `${address}?sslmode=verify-full&sslrootcert=backend/supabase-ca.crt`;
// Without "--agent no", the tool can answer in another format, which the filter does not know.
const command = ["exec", "supabase", "db", "push", "--yes", "--agent", "no", `--remote=${remote}`];
const { status, stdout, stderr } = spawnSync("pnpm", command, { encoding: "utf8" });

const output = `${stdout}\n${stderr}`;
for (const line of publicLines(output)) console.log(line);
if (!appliedEverything(status, output)) {
  console.error("::error::The migrations were not all applied. See docs/deploy.md.");
  process.exit(1);
}
