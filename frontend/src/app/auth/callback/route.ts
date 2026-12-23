import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient } from "@/lib/supabase/server";

/**
 * People return here from Google or from a confirmation email, with a one-time code. It works only
 * in the browser that asked for it. Where they go next never comes from the link (ADR 18).
 */
export async function GET(request: NextRequest) {
  const { searchParams } = request.nextUrl;
  const code = searchParams.get("code");
  if (!code) {
    const isOldLink = searchParams.get("error_code") === "otp_expired";
    redirect(`/sign-in?reason=${isOldLink ? "old_link" : "not_finished"}`);
  }

  let isSignedIn = false;
  try {
    const { auth, withinTimeLimit } = await createServerAuthClient();
    const { error } = await withinTimeLimit(auth.exchangeCodeForSession(code));
    if (error) {
      console.warn("Finishing sign-in failed", error.code ?? "no error code");
    }
    isSignedIn = !error;
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    console.warn("Finishing sign-in failed", "unavailable");
  }
  redirect(isSignedIn ? "/dashboard" : "/sign-in?reason=sign_in_again");
}
