import { type NextRequest, NextResponse } from "next/server";

import {
  AuthUnavailableError,
  createAuthClient,
  isSessionCookie,
} from "@/lib/supabase/client";

// Every other page needs a signed-in user.
const PUBLIC_PAGES = ["/", "/demo-ended", "/privacy", "/sign-in", "/terms"];
const PUBLIC_ROUTES = [
  "/api/keep-awake",
  "/api-status",
  "/auth/callback",
  "/auth/google",
];

/** Refreshes the session, which pages cannot do themselves, and keeps signed-out visitors out. */
export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isPublic = PUBLIC_PAGES.includes(pathname);
  // What a public page does, such as opening the demo, can refresh the session itself.
  if (PUBLIC_ROUTES.includes(pathname) || (isPublic && isAction(request))) {
    return NextResponse.next();
  }

  let response = NextResponse.next({ request });
  const { auth, withinTimeLimit } = createAuthClient({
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
  });

  try {
    const { data } = await withinTimeLimit(auth.getClaims());
    // A public page offers people with an account the way back into the app.
    if (data || isPublic) return response;
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    // The page says that something is wrong, instead of asking the user to sign in again.
    if (!isPublic) return response;
    // It would only wait a second time, or renew a session that it cannot store.
    for (const cookie of request.cookies.getAll()) {
      if (isSessionCookie(cookie)) request.cookies.delete(cookie.name);
    }
    return withCookiesOf(response, NextResponse.next({ request }));
  }

  return withCookiesOf(
    response,
    NextResponse.redirect(new URL("/sign-in", request.url)),
  );
}

/** Carries over a renewed session, or the removal of one that no longer works. */
function withCookiesOf(earlier: NextResponse, response: NextResponse) {
  for (const cookie of earlier.cookies.getAll()) response.cookies.set(cookie);
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

function isAction({ method }: NextRequest) {
  return method !== "GET" && method !== "HEAD";
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|webp)$).*)",
  ],
};
