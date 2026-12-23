import { createServerClient } from "@supabase/ssr";
import { isAuthRetryableFetchError } from "@supabase/supabase-js";
import { type NextRequest, NextResponse } from "next/server";

import { cookieOptions, supabaseSettings } from "@/lib/supabase/settings";

// Every other page needs a signed-in user.
const PUBLIC_PATHS = ["/", "/sign-in"];

/** Refreshes the session, which pages cannot do themselves, and keeps signed-out visitors out. */
export async function proxy(request: NextRequest) {
  if (PUBLIC_PATHS.includes(request.nextUrl.pathname)) {
    return NextResponse.next();
  }

  const { url, key } = supabaseSettings();
  let response = NextResponse.next({ request });
  const supabase = createServerClient(url, key, {
    cookieOptions,
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(cookiesToSet, headers) {
        for (const { name, value } of cookiesToSet) {
          request.cookies.set(name, value);
        }
        response = NextResponse.next({ request });
        for (const { name, value, options } of cookiesToSet) {
          response.cookies.set(name, value, options);
        }
        // They stop shared caches from storing one user's session for another.
        for (const [name, value] of Object.entries(headers)) {
          response.headers.set(name, value);
        }
      },
    },
  });

  const { data, error } = await supabase.auth.getClaims();
  // If Supabase Auth is down, the page says so instead of asking the user to sign in again.
  if (data || isAuthRetryableFetchError(error)) return response;

  const signIn = NextResponse.redirect(new URL("/sign-in", request.url));
  // Carries over the removal of a session that no longer works.
  for (const cookie of response.cookies.getAll()) signIn.cookies.set(cookie);
  signIn.headers.set("Cache-Control", "private, no-store");
  return signIn;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|webp)$).*)",
  ],
};
