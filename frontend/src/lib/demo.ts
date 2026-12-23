import "server-only";

/** Off unless turned on. The API has the same setting (ADR 19). */
export function isDemoEnabled(): boolean {
  return process.env.DEMO_ENABLED === "true";
}

/** The public key for the bot check before a demo, or null if there is none (ADR 21). */
export function botCheckSiteKey(): string | null {
  return process.env.TURNSTILE_SITE_KEY || null;
}
