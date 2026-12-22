import assert from "node:assert/strict";
import { test } from "node:test";

import { isAllowed } from "./licenses.mjs";

test("allows permissive and LGPL licenses", () => {
  for (const license of ["MIT", "Apache-2.0", "LGPL-3.0-only", "BSD License"]) {
    assert.equal(isAllowed(license), true, license);
  }
});

test("allows the file-level copyleft that LangGraph's packages use", () => {
  for (const license of [
    "MPL-2.0",
    "Mozilla Public License 2.0 (MPL 2.0)",
    "MPL-2.0 AND (Apache-2.0 OR MIT)",
  ]) {
    assert.equal(isAllowed(license), true, license);
  }
});

test("allows the licenses that pdfplumber's packages use", () => {
  for (const license of [
    "MIT-0",
    "MIT-CMU",
    "BSD-3-Clause, Apache-2.0, dependency licenses",
  ]) {
    assert.equal(isAllowed(license), true, license);
  }
});

test("rejects strong copyleft, source-available and unknown licenses", () => {
  for (const license of ["AGPL-3.0-only", "GPL-3.0-or-later", "SSPL-1.0", "BUSL-1.1", "Unknown", ""]) {
    assert.equal(isAllowed(license), false, license);
  }
});

test("needs every license joined by AND, but only one joined by OR", () => {
  assert.equal(isAllowed("Apache-2.0 AND LGPL-3.0-or-later"), true);
  assert.equal(isAllowed("MIT AND AGPL-3.0-only"), false);
  assert.equal(isAllowed("(MIT OR GPL-3.0-only)"), true);
  assert.equal(isAllowed("GPL-3.0-only OR AGPL-3.0-only"), false);
});

test("rejects expressions it cannot read with confidence", () => {
  assert.equal(isAllowed("(MIT OR GPL-3.0-only) AND AGPL-3.0-only"), false);
});
