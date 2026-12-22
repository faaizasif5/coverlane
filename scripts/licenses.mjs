// Anything not listed here fails the check, including unknown licenses.
const ALLOWED = new Set([
  "0BSD",
  "Apache-2.0",
  "BSD License",
  "BSD-2-Clause",
  "BSD-3-Clause",
  "CC-BY-4.0",
  "ISC",
  "LGPL-3.0-only",
  "LGPL-3.0-or-later",
  "MIT",
  "MIT License",
  "PSF-2.0",
]);

/** Reads "A OR B" and "A AND B". Mixed or nested expressions are rejected for a person to check. */
export function isAllowed(expression) {
  const inner = expression.trim().replace(/^\(([^()]*)\)$/, "$1");
  if (inner.includes(" OR ") && inner.includes(" AND ")) return false;
  if (inner.includes(" OR ")) return inner.split(" OR ").some((name) => ALLOWED.has(name));
  return inner.split(" AND ").every((name) => ALLOWED.has(name));
}
