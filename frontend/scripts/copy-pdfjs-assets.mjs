// PDF.js loads its image decoders, fonts and color profiles by name while it draws a page, so
// Next.js cannot bundle them. This copies them from the installed version to our own site.
import { cpSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const source = dirname(
  fileURLToPath(import.meta.resolve("pdfjs-dist/package.json")),
);
const target = join(import.meta.dirname, "..", "public", "pdfjs");

rmSync(target, { recursive: true, force: true });
for (const folder of ["wasm", "iccs", "cmaps", "standard_fonts"]) {
  cpSync(join(source, folder), join(target, folder), { recursive: true });
}
