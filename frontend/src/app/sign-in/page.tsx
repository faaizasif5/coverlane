import type { Metadata } from "next";
import Link from "next/link";

import { CardPage } from "@/components/card-page";
import { brand } from "@/lib/brand";
import {
  isEmailLinkEnabled,
  isGoogleEnabled,
  isPasswordEnabled,
} from "@/lib/sign-in-options";

import { EmailLinkForm } from "./email-link-form";
import { GoogleButton } from "./google-button";
import { PasswordForm } from "./password-form";

export const metadata: Metadata = { title: `Sign in | ${brand.name}` };

const REASONS: Record<string, string> = {
  refused: "We could not confirm your session. Please sign in again.",
  old_link:
    "This link has expired or was already used. Please ask for a new one.",
  not_accepted:
    "Signing in did not work. An emailed link has to be opened in the browser where you asked for it, and only the newest attempt counts. Please try again.",
  not_finished: "Signing in was not finished. Please try again.",
};

export default async function SignInPage({
  searchParams,
}: PageProps<"/sign-in">) {
  const { reason, method } = await searchParams;
  const explanation =
    typeof reason === "string" && Object.hasOwn(REASONS, reason)
      ? REASONS[reason]
      : undefined;
  const hasOtherWays = isEmailLinkEnabled() || isGoogleEnabled();
  const showsPassword =
    isPasswordEnabled() && (method === "password" || !hasOtherWays);

  return (
    <CardPage title="Sign in">
      {explanation && (
        <p className="text-sm text-muted-foreground">{explanation}</p>
      )}
      {showsPassword ? (
        <PasswordForm />
      ) : (
        <>
          {isGoogleEnabled() && <GoogleButton />}
          {isEmailLinkEnabled() && <EmailLinkForm />}
          {!hasOtherWays && (
            <p className="text-sm text-muted-foreground">
              Signing in is switched off right now.
            </p>
          )}
        </>
      )}
      {isPasswordEnabled() && hasOtherWays && (
        <p className="text-sm">
          <Link
            href={showsPassword ? "/sign-in" : "/sign-in?method=password"}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {showsPassword ? "Use another way" : "Use a password"}
          </Link>
        </p>
      )}
      <p className="text-sm text-muted-foreground">
        <Link
          href="/privacy"
          className="underline underline-offset-4 hover:text-foreground"
        >
          What we store about you
        </Link>
      </p>
    </CardPage>
  );
}
