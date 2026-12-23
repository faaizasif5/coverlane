import "server-only";

import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { redirect } from "next/navigation";

import { createSupabaseClient } from "./supabase/server";

/** Returns the user's access token, or shows the sign-in page if there is none. */
export async function requireAccessToken(): Promise<string> {
  const supabase = await createSupabaseClient();
  const { data, error } = await supabase.auth.getClaims();
  if (isAuthRetryableFetchError(error)) {
    throw new Error("Supabase Auth is unavailable");
  }
  if (!data) redirect("/sign-in");

  // Safe to read from the cookie, because getClaims has just checked it.
  const { data: stored } = await supabase.auth.getSession();
  if (!stored.session) redirect("/sign-in");
  return stored.session.access_token;
}
