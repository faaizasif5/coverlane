"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { callbackUrl, isGoogleEnabled } from "@/lib/sign-up-options";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient } from "@/lib/supabase/server";

export interface SignInState {
  // Shown again after a failed attempt, so only the password must be retyped.
  email: string;
  error?: string;
}

export async function signIn(
  _previous: SignInState,
  form: FormData,
): Promise<SignInState> {
  const email = String(form.get("email") ?? "").trim();
  const password = String(form.get("password") ?? "");
  if (!email || !password) {
    return { email, error: "Enter your email and password." };
  }

  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { error } = await withinTimeLimit(
      auth.signInWithPassword({ email, password }),
    );
    if (error) return { email, error: messageFor(error.code) };
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    return { email, error: messageFor("unavailable") };
  }
  redirect("/dashboard");
}

function messageFor(code: string | undefined): string {
  switch (code) {
    case "invalid_credentials":
    case "validation_failed":
      return "The email or password is incorrect.";
    case "over_request_rate_limit":
      return "Too many attempts. Please wait a few minutes and try again.";
    default:
      console.warn("Sign-in failed", code ?? "no error code");
      return "Signing in is not possible right now. Please try again in a moment.";
  }
}

export async function signInWithGoogle() {
  if (!isGoogleEnabled()) redirect("/sign-in");

  const { auth } = await createServerAuthClient();
  // Only makes an address and a cookie. The browser visits Supabase, which sends it to Google.
  const { data, error } = await auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: callbackUrl() },
  });
  if (error) {
    console.warn("Google sign-in failed", error.code ?? "no error code");
    redirect("/sign-in?reason=not_finished");
  }
  redirect(data.url);
}

export async function signOut() {
  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { error } = await withinTimeLimit(auth.signOut({ scope: "local" }));
    if (error) console.warn("Sign-out failed", error.code ?? "no error code");
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    console.warn("Sign-out failed", "unavailable");
  }
  // Even if Supabase could not be told, this browser must forget the session.
  const cookieStore = await cookies();
  for (const { name } of cookieStore.getAll()) {
    if (name.startsWith("sb-")) cookieStore.delete(name);
  }
  redirect("/sign-in");
}
