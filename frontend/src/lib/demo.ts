import "server-only";

/** Off unless turned on. The API has the same setting (ADR 19). */
export function isDemoEnabled(): boolean {
  return process.env.DEMO_ENABLED === "true";
}
