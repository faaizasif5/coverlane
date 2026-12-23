import type { CookieOptions } from "@supabase/ssr";

/** Read when used, because the build runs without them. */
export function supabaseSettings() {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) {
    throw new Error("SUPABASE_URL or SUPABASE_PUBLISHABLE_KEY is not set");
  }
  return { url, key };
}

// Page scripts never need the session, so they cannot read it (ADR 14).
export const cookieOptions: CookieOptions = {
  httpOnly: true,
  sameSite: "lax",
  secure: process.env.NODE_ENV === "production",
};
