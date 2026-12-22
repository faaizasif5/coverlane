// Fails if a dependency that ships with the app has a license we have not approved.
import { execSync } from "node:child_process";

import { isAllowed } from "./licenses.mjs";

function run(command, cwd = ".") {
  return execSync(command, { cwd, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
}

function webPackages() {
  const byLicense = JSON.parse(run("pnpm licenses list --prod --json"));
  return Object.entries(byLicense).flatMap(([license, packages]) =>
    packages.map(({ name }) => ({ name, license })),
  );
}

function apiPackages() {
  const requirements = run(
    "uv export --quiet --no-dev --no-hashes --no-annotate --no-header --no-emit-project",
    "backend",
  )
    .trim()
    .split(/\r?\n/)
    .map((line) => ({ name: line.split("==")[0], platformSpecific: line.includes(";") }));

  const names = requirements.map(({ name }) => name).join(" ");
  const licenses = JSON.parse(run(`uv run python scripts/list_licenses.py ${names}`, "backend"));

  return requirements
    .map((requirement) => ({ ...requirement, license: licenses[requirement.name] }))
    .filter(({ license, platformSpecific }) => license !== null || !platformSpecific)
    .map(({ name, license }) => ({ name, license: license ?? "Not installed" }));
}

const packages = [...webPackages(), ...apiPackages()];
const rejected = packages.filter(({ license }) => !isAllowed(license));

for (const { name, license } of rejected) console.error(`${name}: ${license || "Unknown"}`);
if (rejected.length > 0) {
  console.error("Choose another package, or review the license and add it to scripts/licenses.mjs.");
  process.exit(1);
}
console.log(`Licenses approved for ${packages.length} packages.`);
