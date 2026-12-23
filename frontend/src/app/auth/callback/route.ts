import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { isEmailLinkEnabled, isGoogleEnabled } from "@/lib/sign-in-options";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient } from "@/lib/supabase/server";

/**
 * People return here from Google or from an emailed link, with a one-time code. It works only
 * in the browser that asked for it. Where they go next never comes from the link (ADR 18).
 */
export async function GET(request: NextRequest) {
  if (!isGoogleEnabled() && !isEmailLinkEnabled()) redirect("/sign-in");

  const { searchParams } = request.nextUrl;
  const code = searchParams.get("code");
  if (!code) {
    const isOldLink = searchParams.get("error_code") === "otp_expired";
    redirect(`/sign-in?reason=${isOldLink ? "old_link" : "not_finished"}`);
  }

  let reason: string | undefined;
  try {
    const { auth, withinTimeLimit } = await createServerAuthClient();
    const { error } = await withinTimeLimit(auth.exchangeCodeForSession(code));
    if (error) {
      console.warn("Finishing sign-in failed", error.code ?? "no error code");
      reason = "not_accepted";
    }
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    console.warn("Finishing sign-in failed", "unavailable");
    reason = "not_finished";
  }
  redirect(reason ? `/sign-in?reason=${reason}` : "/dashboard");
}
