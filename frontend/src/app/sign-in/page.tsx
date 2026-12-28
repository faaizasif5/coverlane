import type { Metadata } from "next";
import { CircleCheck } from "lucide-react";
import Link from "next/link";

import { openDemo } from "@/app/demo-ended/actions";
import { DemoButton } from "@/components/demo-button";
import { FormError } from "@/components/form-error";
import { SplitPage } from "@/components/split-page";
import { TextLink } from "@/components/text-page";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { isDemoEnabled } from "@/lib/demo";
import { hasAccount } from "@/lib/session";
import {
  isEmailLinkEnabled,
  isGoogleEnabled,
  isPasswordEnabled,
} from "@/lib/sign-in-options";

import { signOut } from "./actions";
import { EmailLinkForm } from "./email-link-form";
import { GoogleButton } from "./google-button";
import { PasswordForm } from "./password-form";

export const metadata: Metadata = { title: `Sign in | ${brand.name}` };

export default async function SignInPage({
  searchParams,
}: PageProps<"/sign-in">) {
  const { reason, method } = await searchParams;
  const problem = typeof reason === "string" ? problemFor(reason) : undefined;
  // The API refused a session that may look fine here.
  const isRefused = reason === "refused";
  if (!isRefused && (await hasAccount())) return <AlreadySignedIn />;

  const hasOtherWays = isEmailLinkEnabled() || isGoogleEnabled();
  const showsPassword =
    isPasswordEnabled() && (method === "password" || !hasOtherWays);

  return (
    <SplitPage
      title="Sign in"
      description={
        showsPassword
          ? undefined
          : hasOtherWays
            ? "Check your own certificates of liability insurance (ACORD 25). If you are new, this creates your account."
            : "Signing in is switched off right now."
      }
    >
      <FormError>{problem}</FormError>
      {reason === "deleted" && (
        <p
          role="status"
          className="flex items-start gap-2 rounded-md bg-success-tint px-3 py-2 text-sm font-medium text-success-text"
        >
          <CircleCheck aria-hidden className="mt-0.5 size-4 shrink-0" />
          Your account and data were deleted.
        </p>
      )}
      {showsPassword ? (
        <PasswordForm />
      ) : (
        <>
          {isGoogleEnabled() && <GoogleButton />}
          {isGoogleEnabled() && isEmailLinkEnabled() && <Or />}
          {isEmailLinkEnabled() && <EmailLinkForm />}
          {hasOtherWays && (
            <p className="text-sm text-muted-foreground">
              By signing in, you agree to the{" "}
              <TextLink href="/terms">terms</TextLink>. The{" "}
              <TextLink href="/privacy">privacy page</TextLink> says who gets
              your data.
            </p>
          )}
        </>
      )}
      {isPasswordEnabled() && hasOtherWays && (
        <p className="text-sm">
          <Link
            href={showsPassword ? "/sign-in" : "/sign-in?method=password"}
            className="font-medium text-link underline-offset-4 hover:underline"
          >
            {showsPassword ? "Use another way" : "Use a password"}
          </Link>
        </p>
      )}
      {isRefused && (
        <section className="space-y-4 border-t pt-6">
          <p className="text-muted-foreground">
            Or sign out in this browser and start again.
          </p>
          <SignOutButton />
        </section>
      )}
      {/* It would go on with the session that was refused. */}
      {isDemoEnabled() && !isRefused && (
        <section className="space-y-4 border-t pt-6">
          <p className="text-muted-foreground">
            Just looking? The demo needs no account.
          </p>
          <DemoButton open={openDemo} variant="outline" size="lg">
            Try the demo
          </DemoButton>
        </section>
      )}
    </SplitPage>
  );
}

function AlreadySignedIn() {
  return (
    <SplitPage title="You are signed in">
      <div className="flex flex-wrap gap-3">
        <Button asChild size="lg">
          <Link href="/dashboard">Open the app</Link>
        </Button>
        <SignOutButton />
      </div>
    </SplitPage>
  );
}

function SignOutButton() {
  return (
    <form action={signOut}>
      <Button type="submit" variant="outline" size="lg">
        Sign out
      </Button>
    </form>
  );
}

function Or() {
  return (
    <div className="flex items-center gap-4 text-sm text-muted-foreground">
      <span aria-hidden className="h-px flex-1 bg-border" />
      or
      <span aria-hidden className="h-px flex-1 bg-border" />
    </div>
  );
}

function problemFor(reason: string): string | undefined {
  switch (reason) {
    case "refused":
      return "We could not confirm your session. Please sign in again.";
    case "old_link":
      return "This link has expired or was already used. Please ask for a new one.";
    case "not_accepted":
      return isEmailLinkEnabled()
        ? "Signing in did not work. An emailed link has to be opened in the browser where you asked for it, and only the newest attempt counts. Please try again."
        : "Signing in did not work. Please try again in this browser.";
    case "not_finished":
      return "Signing in was not finished. Please try again.";
  }
}
