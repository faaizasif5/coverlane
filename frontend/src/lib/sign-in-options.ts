import "server-only";

// Each is off unless turned on, so nobody can get in by accident (ADR 18).
export function isGoogleEnabled(): boolean {
  return googleClient() !== null;
}

/** Our app at Google (ADR 37), or null if signing in with Google is off or not set up. */
export function googleClient(): { id: string; secret: string } | null {
  if (process.env.GOOGLE_SIGN_IN_ENABLED !== "true") return null;
  const id = process.env.GOOGLE_CLIENT_ID;
  const secret = process.env.GOOGLE_CLIENT_SECRET;
  if (id && secret) return { id, secret };
  console.warn("GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET is not set");
  return null;
}

export function isEmailLinkEnabled(): boolean {
  return process.env.EMAIL_SIGN_IN_ENABLED === "true";
}

/** Only for the local sample account. Nobody can choose a password. */
export function isPasswordEnabled(): boolean {
  return process.env.PASSWORD_SIGN_IN_ENABLED === "true";
}

/** Where emailed links send people back to. */
export function callbackUrl(): string {
  return siteUrl("/auth/callback");
}

/** Where Google sends people back to. Google must know exactly this address. */
export function googleReturnUrl(): string {
  return siteUrl("/auth/google");
}

/** Never read from the request, whose host name is not trusted (ADR 18). */
function siteUrl(path: string): string {
  const url = process.env.SITE_URL;
  if (!url) {
    throw new Error("SITE_URL is not set");
  }
  return new URL(path, url).toString();
}
