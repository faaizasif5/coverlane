"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { createSupabaseClient } from "@/lib/supabase/server";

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

  const supabase = await createSupabaseClient();
  const { error } = await supabase.auth.signInWithPassword({ email, password });
  if (error) return { email, error: messageFor(error.code) };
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

export async function signOut() {
  const supabase = await createSupabaseClient();
  const { error } = await supabase.auth.signOut({ scope: "local" });
  if (error) {
    // Supabase could not be told, but this browser must still forget the session.
    console.warn("Sign-out failed", error.code ?? "no error code");
    const cookieStore = await cookies();
    for (const { name } of cookieStore.getAll()) {
      if (name.startsWith("sb-")) cookieStore.delete(name);
    }
  }
  redirect("/sign-in");
}
