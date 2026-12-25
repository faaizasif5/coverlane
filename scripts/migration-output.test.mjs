import assert from "node:assert/strict";
import { test } from "node:test";

import { appliedEverything, publicLines } from "./migration-output.mjs";

const TARGET = "Target: custom Postgres (db.example.com:5432)";

// What Supabase CLI 3.7.0 really printed for these two mistakes.
const CUSTOMER_DATA_IN_ERRORS = [
  [
    'ERROR: could not create unique index "u" (SQLSTATE 23505)',
    "Key (email)=(private@example.com) is duplicated.",
    "At statement: 0",
    "alter table a.person add constraint u unique (email)",
  ],
  [
    'ERROR: invalid input syntax for type integer: "private@example.com" (SQLSTATE 22P02)',
    "At statement: 0",
    "alter table a.person alter column email type int using email::int",
  ],
];

for (const error of CUSTOMER_DATA_IN_ERRORS) {
  test(`shows only the code of: ${error[0].slice(0, 40)}`, () => {
    const output = [TARGET, "Applying migration 20260103000000_unique.sql...", ...error].join("\n");

    const shown = publicLines(output);

    assert.deepEqual(shown, [
      TARGET,
      "Applying migration 20260103000000_unique.sql...",
      error[0].match(/SQLSTATE \w{5}/)[0],
    ]);
  });
}

test("shows what a finished run did", () => {
  const applied = [TARGET, "Applying migration 20260102000000_one.sql...", "Finished supabase db push."];
  const nothingNew = [TARGET, "Remote database is up to date."];

  assert.deepEqual(publicLines(applied.join("\r\n")), applied);
  assert.deepEqual(publicLines(nothingNew.join("\n")), nothingNew);
});

test("shows why it could not connect", () => {
  const refused =
    "failed to connect to postgres: failed to connect to `host=db.example.com user=postgres.abc " +
    "database=postgres`: server error (FATAL: password authentication failed (SQLSTATE 28P01))";

  assert.deepEqual(publicLines(refused), [refused]);
});

test("shows why it refused the list of migrations", () => {
  const older = [
    "Found local migration files to be inserted before the last migration on remote database.",
    "supabase/migrations/20260101000000_older.sql",
  ];
  const unknown = "Remote migration versions not found in local migrations directory.";

  assert.deepEqual(publicLines(older.join("\n\n")), older);
  assert.deepEqual(publicLines(unknown), [unknown]);
});

test("does not accept a run that skipped a migration", () => {
  // The tool ends with 0 and says that the database is up to date.
  const skipped = [
    'Skipping migration 20260102000000-bad.sql... (file name must match pattern "<timestamp>_name.sql")',
    "Remote database is up to date.",
  ];

  assert.equal(appliedEverything(0, skipped.join("\n")), false);
  assert.deepEqual(publicLines(skipped.join("\n")), skipped);
});

test("accepts only a run that ended well", () => {
  assert.equal(appliedEverything(0, "Finished supabase db push."), true);
  assert.equal(appliedEverything(1, ""), false);
  assert.equal(appliedEverything(null, ""), false);
});

test("says that it hides lines it does not know", () => {
  assert.deepEqual(publicLines("private@example.com"), ["(No line was safe to show.)"]);
});
