import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

export const root = process.env.CLAUDE_PROJECT_DIR ?? process.cwd();
export const backend = path.join(root, "backend");
export const frontend = path.join(root, "frontend");

const venvBin = path.join(backend, ".venv", process.platform === "win32" ? "Scripts" : "bin");

export function readHookInput() {
  return JSON.parse(readFileSync(0, "utf8"));
}

export function pythonTool(name, args) {
  const file = path.join(venvBin, process.platform === "win32" ? `${name}.exe` : name);
  return { name, file, installed: existsSync(file), args, cwd: backend };
}

export function nodeTool(name, script, args) {
  const file = path.join(frontend, "node_modules", script);
  return {
    name,
    file: process.execPath,
    installed: existsSync(file),
    args: [file, ...args],
    cwd: frontend,
  };
}

/** Reads `git status --porcelain` output and says which side has code changes. */
export function changedSides(status) {
  return {
    api: /[ "]backend\/.+\.(py|toml|lock)"?$/m.test(status),
    web: /[ "](frontend\/.+\.(tsx?|json)|brand\.json)"?$/m.test(status),
  };
}

/** Runs a tool and resolves to its output if it failed, or null if it passed. */
export function failureOf({ name, file, installed, args, cwd }) {
  if (!installed) {
    return Promise.resolve(`${name} is not installed. Run \`pnpm install\` and \`uv sync\` in backend.`);
  }
  return new Promise((resolve) => {
    const child = spawn(file, args, { cwd, windowsHide: true });
    let output = "";
    child.stdout.on("data", (chunk) => (output += chunk));
    child.stderr.on("data", (chunk) => (output += chunk));
    child.on("error", (error) => resolve(`${name}: ${error.message}`));
    child.on("close", (code) => resolve(code === 0 ? null : `${name}:\n${output.trim()}`));
  });
}
