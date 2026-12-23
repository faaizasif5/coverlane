import "server-only";

// Each is off unless turned on, so nobody can get in by accident (ADR 18).
export function isGoogleEnabled(): boolean {
  return process.env.GOOGLE_SIGN_IN_ENABLED === "true";
}

export function isEmailLinkEnabled(): boolean {
  return process.env.EMAIL_SIGN_IN_ENABLED === "true";
}

/** Only for the local sample account. Nobody can choose a password. */
export function isPasswordEnabled(): boolean {
  return process.env.PASSWORD_SIGN_IN_ENABLED === "true";
}

/** Where Google and emailed links send people back to. Never read from the request. */
export function callbackUrl(): string {
  const url = process.env.SITE_URL;
  if (!url) {
    throw new Error("SITE_URL is not set");
  }
  return new URL("/auth/callback", url).toString();
}
