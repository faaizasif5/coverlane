import "server-only";

import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";

import { cookieOptions, supabaseSettings } from "./settings";

/** A client for one request, which reads the session from its cookies. */
export async function createSupabaseClient() {
  const cookieStore = await cookies();
  const { url, key } = supabaseSettings();

  return createServerClient(url, key, {
    cookieOptions,
    cookies: {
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
    },
  });
}
