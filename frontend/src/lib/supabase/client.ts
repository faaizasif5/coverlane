import {
  type CookieMethodsServer,
  type CookieOptions,
  createServerClient,
} from "@supabase/ssr";
import { isAuthRetryableFetchError } from "@supabase/supabase-js";

const TIME_LIMIT_MS = 5_000;

// Page scripts never need the session, so they cannot read it (ADR 14).
const cookieOptions: CookieOptions = {
  httpOnly: true,
  sameSite: "lax",
  secure: process.env.NODE_ENV === "production",
};

/** Supabase's library names its cookies like this. */
export function isSessionCookie({ name }: { name: string }) {
  return name.startsWith("sb-");
}

/** Supabase Auth did not answer in time or is failing. Says nothing about the user. */
export class AuthUnavailableError extends Error {}

/** A client for one request, with one time limit for everything it does. */
export function createAuthClient(cookies: CookieMethodsServer) {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) {
    throw new Error("SUPABASE_URL or SUPABASE_PUBLISHABLE_KEY is not set");
  }

  const signal = AbortSignal.timeout(TIME_LIMIT_MS);
  const { auth } = createServerClient(url, key, {
    cookieOptions,
    cookies,
    global: { fetch: (input, init) => fetch(input, { ...init, signal }) },
  });

  /** Stops waiting at the time limit, because the client itself retries for up to 30 seconds. */
  async function withinTimeLimit<T extends { error: unknown }>(
    call: Promise<T>,
  ): Promise<T> {
    const timeout = new Promise<never>((_resolve, reject) => {
      const stop = () => reject(new AuthUnavailableError());
      if (signal.aborted) stop();
      signal.addEventListener("abort", stop, { once: true });
    });
    const result = await Promise.race([call, timeout]);
    if (isAuthRetryableFetchError(result.error)) {
      throw new AuthUnavailableError();
    }
    return result;
  }

  return { auth, withinTimeLimit };
}
