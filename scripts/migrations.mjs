// CI's logs are public, and Postgres quotes customers' data in its errors. So only lines that are
// known to be harmless are shown, and only the code of an error.
const HARMLESS_LINES = [
  /^Target: .*/,
  /^Applying migration \S+/,
  /^Skipping migrations? .*/,
  /^Finished supabase db push\./,
  /^\w+ database is up to date\./,
  /^failed to connect to postgres: .*/,
  /^Found local migration files to be inserted before the last migration on remote database\./,
  /^supabase\/migrations\/\S+/,
  /^Remote migration versions not found in local migrations directory\./,
  /SQLSTATE \w{5}/,
];

/** The arguments for pnpm that apply new migrations. The password is in PGPASSWORD. */
export function pushCommand(address) {
  const remote = `${address}?sslmode=verify-full&sslrootcert=backend/supabase-ca.crt`;
  // Without "--agent no", the tool can answer in another format, which publicLines does not know.
  return ["exec", "supabase", "db", "push", "--yes", "--agent", "no", `--remote=${remote}`];
}

/** Tells whether nothing is missing. The tool ends with 0 even if it skipped a file. */
export function appliedEverything(status, output) {
  return status === 0 && !/^Skipping migration/m.test(output);
}

/** Picks what may be shown from the output of `supabase db push`. */
export function publicLines(output) {
  const lines = output.split(/\r?\n/).flatMap((line) => {
    const match = HARMLESS_LINES.map((pattern) => line.match(pattern)).find(Boolean);
    return match ? [match[0]] : [];
  });
  return lines.length > 0 ? lines : ["(No line was safe to show.)"];
}
