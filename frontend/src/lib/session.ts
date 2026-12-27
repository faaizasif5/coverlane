import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { AuthUnavailableError } from "./supabase/client";
import { createServerAuthClient } from "./supabase/server";

/**
 * Returns the user's access token, or shows the sign-in page if there is none.
 * Throws AuthUnavailableError if Supabase Auth cannot be asked.
 */
export async function requireAccessToken(): Promise<string> {
  const { auth, withinTimeLimit } = await createServerAuthClient();
  const { data } = await withinTimeLimit(auth.getClaims());
  if (!data) redirect("/sign-in");

  // Safe to read from the cookie, because getClaims has just checked it.
  const { data: stored } = await withinTimeLimit(auth.getSession());
  if (!stored.session) redirect("/sign-in");
  return stored.session.access_token;
}

/** Whether someone with an account is signed in, for pages that anyone can open. A guest has none. */
export const hasAccount = cache(async (): Promise<boolean> => {
  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { data } = await withinTimeLimit(auth.getClaims());
    return data !== null && !data.claims.is_anonymous;
  } catch (error) {
    // These pages work without the answer.
    if (error instanceof AuthUnavailableError) return false;
    throw error;
  }
});
