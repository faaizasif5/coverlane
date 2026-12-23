import "server-only";

import { cookies } from "next/headers";

import { createAuthClient } from "./client";

/** Makes this browser forget its session, even if Supabase cannot be told. */
export async function forgetSession() {
  const cookieStore = await cookies();
  for (const { name } of cookieStore.getAll()) {
    if (name.startsWith("sb-")) cookieStore.delete(name);
  }
}

/** An auth client that reads the session from the current request's cookies. */
export async function createServerAuthClient() {
  const cookieStore = await cookies();

  return createAuthClient({
    getAll: () => cookieStore.getAll(),
    setAll(cookiesToSet) {
      try {
        for (const { name, value, options } of cookiesToSet) {
          cookieStore.set(name, value, options);
        }
      } catch {
        // Pages cannot write cookies. The proxy has already refreshed the session for them.
      }
    },
  });
}
