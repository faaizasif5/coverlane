import "server-only";

import { cookies } from "next/headers";

import type { StartedSignIn } from "@/lib/google";

const NAME = "google-sign-in";
// The browser sends it only to the route that finishes signing in.
const PATH = "/auth/google";

/** Keeps the values of an attempt in the browser that started it. */
export async function keepStarted({ state, nonce, verifier }: StartedSignIn) {
  (await cookies()).set(NAME, [state, nonce, verifier].join("."), {
    path: PATH,
    maxAge: 600,
    httpOnly: true,
    // Google leads back with a link, which "strict" would not count.
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
  });
}

/** Returns the values of this browser's attempt, and forgets them: each counts only once. */
export async function takeStarted(): Promise<StartedSignIn | undefined> {
  const cookieStore = await cookies();
  const [state, nonce, verifier] =
    cookieStore.get(NAME)?.value.split(".") ?? [];
  cookieStore.delete({ name: NAME, path: PATH });
  return state && nonce && verifier ? { state, nonce, verifier } : undefined;
}
