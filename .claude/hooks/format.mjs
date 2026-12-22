// After an edit: format the edited file. Exit code 2 shows the problem to Claude.
import path from "node:path";

import { backend, failureOf, frontend, nodeTool, pythonTool, readHookInput } from "./tools.mjs";

function isInside(directory, file) {
  const relative = path.relative(directory, file);
  return !relative.startsWith("..") && !path.isAbsolute(relative);
}

function formatterFor(file) {
  if (isInside(backend, file) && file.endsWith(".py")) {
    return pythonTool("ruff", ["format", file]);
  }
  if (isInside(frontend, file) && /\.(tsx?|mjs|css|json)$/.test(file)) {
    return nodeTool("prettier", "prettier/bin/prettier.cjs", ["--write", "--log-level", "warn", file]);
  }
  return null;
}

const formatter = formatterFor(readHookInput().tool_input.file_path);
const failure = formatter && (await failureOf(formatter));
if (failure) {
  console.error(failure);
  process.exitCode = 2;
}
