"use server";

import { redirect } from "next/navigation";

import { createDemo } from "@/lib/api/organization";
import { botCheckSiteKey, isDemoEnabled } from "@/lib/demo";
import {
  type ActionResult,
  BOT_CHECK_FAILED,
  explain,
} from "@/lib/explain-problem";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient, forgetSession } from "@/lib/supabase/server";

/** Opens the demo, or goes on with whatever session the visitor already has. */
export async function openDemo(
  botCheckToken: string | null,
): Promise<ActionResult> {
  return open(botCheckToken, { keepsDemo: true });
}

/** Opens another demo for a guest whose earlier one has ended. */
export async function openNewDemo(
  botCheckToken: string | null,
): Promise<ActionResult> {
  return open(botCheckToken, { keepsDemo: false });
}

async function open(
  botCheckToken: unknown,
  { keepsDemo }: { keepsDemo: boolean },
): Promise<ActionResult> {
  if (!isDemoEnabled()) return { error: UNAVAILABLE };

  const { auth, withinTimeLimit } = await createServerAuthClient();
  let isSignedIn = false;
  try {
    const { data } = await withinTimeLimit(auth.getClaims());
    // Never replaces the session of someone with an account.
    isSignedIn = data !== null && (keepsDemo || !data.claims.is_anonymous);
    if (!isSignedIn) {
      // Supabase checks the token itself. The browser could send anything.
      const captchaToken =
        typeof botCheckToken === "string" ? botCheckToken : "";
      if (botCheckSiteKey() && !captchaToken) {
        return { error: BOT_CHECK_FAILED };
      }
      const { error } = await withinTimeLimit(
        auth.signInAnonymously(
          captchaToken ? { options: { captchaToken } } : undefined,
        ),
      );
      if (error) {
        console.warn("Opening the demo failed", error.code ?? "no error code");
        return {
          error: SIGN_IN_ERRORS[error.code ?? ""] ?? UNAVAILABLE,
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
const SIGN_IN_ERRORS: Record<string, string> = {
  over_request_rate_limit: BUSY,
  captcha_failed: BOT_CHECK_FAILED,
};
