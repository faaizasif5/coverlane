"use server";

import { redirect } from "next/navigation";

import { createDemo } from "@/lib/api/organization";
import { isDemoEnabled } from "@/lib/demo";
import { type ActionResult, explain } from "@/lib/explain-problem";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient, forgetSession } from "@/lib/supabase/server";

/** Opens the demo, or goes on with whatever session the visitor already has. */
export async function openDemo(): Promise<ActionResult> {
  return open({ keepsDemo: true });
}

/** Opens another demo for a guest whose earlier one has ended. */
export async function openNewDemo(): Promise<ActionResult> {
  return open({ keepsDemo: false });
}

async function open({
  keepsDemo,
}: {
  keepsDemo: boolean;
}): Promise<ActionResult> {
  if (!isDemoEnabled()) return { error: UNAVAILABLE };

  const { auth, withinTimeLimit } = await createServerAuthClient();
  let isSignedIn = false;
  try {
    const { data } = await withinTimeLimit(auth.getClaims());
    // Never replaces the session of someone with an account.
    isSignedIn = data !== null && (keepsDemo || !data.claims.is_anonymous);
    if (!isSignedIn) {
      const { error } = await withinTimeLimit(auth.signInAnonymously());
      if (error) {
        console.warn("Opening the demo failed", error.code ?? "no error code");
        return {
          error: error.code === "over_request_rate_limit" ? BUSY : UNAVAILABLE,
        };
      }
    }
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    return { error: UNAVAILABLE };
  }
  if (isSignedIn) redirect("/dashboard");

  const result = await createDemo();
  if (result.status !== "ok") {
    // A guest without a demo could do nothing.
    await forgetSession();
    return { error: explain(result) };
  }
  redirect(`/vendors/${result.data.vendor_id}`);
}

const BUSY = "Many people are trying the demo. Please try again later.";
const UNAVAILABLE =
  "The demo is not available right now. Please try again in a moment.";
