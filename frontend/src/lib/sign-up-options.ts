import "server-only";

// Off unless turned on, so nobody can sign up by accident (ADR 18).
export function isGoogleEnabled(): boolean {
  return process.env.GOOGLE_SIGN_IN_ENABLED === "true";
}

export function isEmailSignUpEnabled(): boolean {
  return process.env.EMAIL_SIGN_UP_ENABLED === "true";
}

/** Where Google and confirmation emails send people back to. Never read from the request. */
export function callbackUrl(): string {
  const url = process.env.SITE_URL;
  if (!url) {
    throw new Error("SITE_URL is not set");
  }
  return new URL("/auth/callback", url).toString();
}
