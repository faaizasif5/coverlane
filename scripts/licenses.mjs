// Anything not listed here fails the check, including unknown licenses.
const ALLOWED = new Set([
  "0BSD",
  "Apache-2.0",
  "Apache Software License",
  "BSD License",
  "BSD-2-Clause",
  "BSD-3-Clause",
  "CC-BY-4.0",
  "ISC",
  "LGPL-3.0-only",
  "LGPL-3.0-or-later",
  // pypdfium2. It bundles PDFium, whose own dependencies were checked by hand.
  "BSD-3-Clause, Apache-2.0, dependency licenses",
  "MIT",
  "MIT-0",
  "MIT-CMU",
  "MIT License",
  // Covers changes to the package's own files, which we never make.
  "MPL-2.0",
  "Mozilla Public License 2.0 (MPL 2.0)",
  // Checked by hand, because isAllowed() does not read nested expressions.
  "MPL-2.0 AND (Apache-2.0 OR MIT)",
  "PSF-2.0",
]);

/** Reads "A OR B" and "A AND B". Mixed or nested expressions are rejected for a person to check. */
export function isAllowed(expression) {
  if (ALLOWED.has(expression)) return true;
  const inner = expression.trim().replace(/^\(([^()]*)\)$/, "$1");
  if (inner.includes(" OR ") && inner.includes(" AND ")) return false;
  if (inner.includes(" OR ")) return inner.split(" OR ").some((name) => ALLOWED.has(name));
  return inner.split(" AND ").every((name) => ALLOWED.has(name));
}
