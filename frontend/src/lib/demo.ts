import "server-only";

import type { ActionResult } from "@/lib/explain-problem";

/** Opening a demo leads to another page. Otherwise this says what is missing. */
export interface DemoResult extends ActionResult {
  // The visitor has to pass the bot check with this public key first.
  siteKey?: string;
}

/** Off unless turned on. The API has the same setting (ADR 19). */
export function isDemoEnabled(): boolean {
  return process.env.DEMO_ENABLED === "true";
}

/** Off unless turned on. Only the API acts on it, but the landing page mentions it (ADR 20). */
export function isBreakItEnabled(): boolean {
  return process.env.BREAK_IT_ENABLED === "true";
}

/** The public key for the bot check before a demo, or null if there is none (ADR 21). */
export function botCheckSiteKey(): string | null {
  return process.env.TURNSTILE_SITE_KEY || null;
}
