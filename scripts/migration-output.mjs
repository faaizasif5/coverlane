// CI's logs are public, and Postgres quotes customers' data in its errors. So only lines that are
// known to be harmless are shown, and only the code of an error.
const HARMLESS_LINES = [
  /^Target: .*/,
  /^Applying migration \S+/,
  /^Finished supabase db push\./,
  /^\w+ database is up to date\./,
  /^failed to connect to postgres: .*/,
  /^Found local migration files to be inserted before the last migration on remote database\./,
  /^supabase\/migrations\/\S+/,
  /^Remote migration versions not found in local migrations directory\./,
  /SQLSTATE \w{5}/,
];

/** Picks what may be shown from the output of `supabase db push`. */
export function publicLines(output) {
  const lines = output.split(/\r?\n/).flatMap((line) => {
    const match = HARMLESS_LINES.map((pattern) => line.match(pattern)).find(Boolean);
    return match ? [match[0]] : [];
  });
  return lines.length > 0 ? lines : ["(No line was safe to show.)"];
}
