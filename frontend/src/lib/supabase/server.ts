import "server-only";

import { cookies } from "next/headers";

import { createAuthClient } from "./client";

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
