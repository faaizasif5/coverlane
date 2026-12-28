import "server-only";

import { cookies } from "next/headers";

import {
  AuthUnavailableError,
  createAuthClient,
  isSessionCookie,
} from "./client";

/** Makes this browser forget its session, even if Supabase cannot be told. */
export async function forgetSession() {
  const cookieStore = await cookies();
  for (const cookie of cookieStore.getAll()) {
    if (isSessionCookie(cookie)) cookieStore.delete(cookie.name);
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

/** Signs out in this browser. */
export async function endSession() {
  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { error } = await withinTimeLimit(auth.signOut({ scope: "local" }));
    if (error) console.warn("Sign-out failed", error.code ?? "no error code");
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    console.warn("Sign-out failed", "unavailable");
  }
  await forgetSession();
}
