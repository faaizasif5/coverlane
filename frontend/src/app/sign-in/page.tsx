import type { Metadata } from "next";
import Link from "next/link";

import { CardPage } from "@/components/card-page";
import { brand } from "@/lib/brand";
import { isEmailSignUpEnabled, isGoogleEnabled } from "@/lib/sign-up-options";

import { GoogleButton } from "./google-button";
import { SignInForm } from "./sign-in-form";

export const metadata: Metadata = { title: `Sign in | ${brand.name}` };

const REASONS: Record<string, string> = {
  refused: "We could not confirm your session. Please sign in again.",
  old_link:
    "This link has expired or was already used. If you have confirmed your email, sign in. Otherwise sign up again to get a new link.",
  sign_in_again:
    "Please sign in to continue. If you have just confirmed your email, your account is ready.",
  not_finished: "Signing in was not finished. Please try again.",
};

export default async function SignInPage({
  searchParams,
}: PageProps<"/sign-in">) {
  const { reason } = await searchParams;
  const explanation =
    typeof reason === "string" && Object.hasOwn(REASONS, reason)
      ? REASONS[reason]
      : undefined;

  return (
    <CardPage title="Sign in">
      {explanation && (
        <p className="text-sm text-muted-foreground">{explanation}</p>
      )}
      {isGoogleEnabled() && <GoogleButton />}
      <SignInForm />
      {isEmailSignUpEnabled() && (
        <p className="text-sm text-muted-foreground">
          No account yet?{" "}
          <Link
            href="/sign-up"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            Sign up
          </Link>
        </p>
      )}
    </CardPage>
  );
}
