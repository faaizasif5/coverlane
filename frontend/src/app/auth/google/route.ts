import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { fetchTokens, readReturn } from "@/lib/google";
import { googleClient, googleReturnUrl } from "@/lib/sign-in-options";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient } from "@/lib/supabase/server";

import { takeStarted } from "./started";

/**
 * People return here from Google (ADR 37). It works only once, and only in the browser that
 * started signing in. Where they go next never comes from the link (ADR 18).
 */
export async function GET(request: NextRequest) {
  const client = googleClient();
  if (!client) redirect("/sign-in");

  const started = await takeStarted();
  const result = readReturn(request.nextUrl.searchParams, started);
  if (!started || "reason" in result) {
    const reason = "reason" in result ? result.reason : "not_accepted";
    redirect(`/sign-in?reason=${reason}`);
  }

  const problem = await finish(client, result.code, started);
  if (!problem) redirect("/dashboard");
  console.warn("Finishing Google sign-in failed", problem);
  const reason = problem === "unavailable" ? "not_finished" : "not_accepted";
  redirect(`/sign-in?reason=${reason}`);
}

/** Signs the person in, or returns what went wrong. */
async function finish(
  client: { id: string; secret: string },
  code: string,
  { nonce, verifier }: { nonce: string; verifier: string },
): Promise<string | undefined> {
  const tokens = await fetchTokens(client, {
    code,
    verifier,
    returnUrl: googleReturnUrl(),
  });
  if ("problem" in tokens) return tokens.problem;

  // Its time limit starts here.
  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { error } = await withinTimeLimit(
      auth.signInWithIdToken({
        provider: "google",
        token: tokens.idToken,
        nonce,
        ...(tokens.accessToken && { access_token: tokens.accessToken }),
      }),
    );
    return error ? (error.code ?? "no error code") : undefined;
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    return "unavailable";
  }
}
