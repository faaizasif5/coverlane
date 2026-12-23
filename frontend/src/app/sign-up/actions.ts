"use server";

import { callbackUrl, isEmailSignUpEnabled } from "@/lib/sign-up-options";
import { AuthUnavailableError } from "@/lib/supabase/client";
import { createServerAuthClient } from "@/lib/supabase/server";

import { MAX_PASSWORD_BYTES, MIN_PASSWORD_LENGTH } from "./password-limits";

export interface SignUpState {
  // Shown again after a failed attempt, so only the password must be retyped.
  email: string;
  error?: string;
  isSent?: boolean;
}

export async function signUp(
  _previous: SignUpState,
  form: FormData,
): Promise<SignUpState> {
  const email = String(form.get("email") ?? "").trim();
  if (!isEmailSignUpEnabled()) return { email, error: UNAVAILABLE };

  const password = String(form.get("password") ?? "");
  if (!email) return { email, error: "Enter your email." };
  if (
    password.length < MIN_PASSWORD_LENGTH ||
    Buffer.byteLength(password) > MAX_PASSWORD_BYTES
  ) {
    return { email, error: PASSWORD_NEEDED };
  }

  const { auth, withinTimeLimit } = await createServerAuthClient();
  try {
    const { error } = await withinTimeLimit(
      auth.signUp({
        email,
        password,
        options: { emailRedirectTo: callbackUrl() },
      }),
    );
    if (error) return resultFor(email, error.code);
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    return resultFor(email, "unavailable");
  }
  return { email, isSent: true };
}

function resultFor(email: string, code: string | undefined): SignUpState {
  switch (code) {
    case "user_already_exists":
    case "email_exists":
      // The same as for a new address, so nobody can find out who has an account.
      return { email, isSent: true };
    case "weak_password":
      return { email, error: PASSWORD_NEEDED };
    case "email_address_invalid":
    case "validation_failed":
      return { email, error: "Enter a valid email address." };
    case "over_email_send_rate_limit":
    case "over_request_rate_limit":
      return {
        email,
        error: "Too many attempts. Please wait a few minutes and try again.",
      };
    default:
      console.warn("Sign-up failed", code ?? "no error code");
      return { email, error: UNAVAILABLE };
  }
}

const PASSWORD_NEEDED = `Choose a password of ${MIN_PASSWORD_LENGTH} to ${MAX_PASSWORD_BYTES} characters.`;
const UNAVAILABLE =
  "Signing up is not possible right now. Please try again in a moment.";
