import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";

import { GoogleButton } from "@/app/sign-in/google-button";
import { CardPage } from "@/components/card-page";
import { brand } from "@/lib/brand";
import { isEmailSignUpEnabled, isGoogleEnabled } from "@/lib/sign-up-options";

import { SignUpForm } from "./sign-up-form";

export const metadata: Metadata = { title: `Sign up | ${brand.name}` };

export default async function SignUpPage() {
  // The settings must be read on each visit, not once at build time.
  await connection();
  if (!isEmailSignUpEnabled() && !isGoogleEnabled()) notFound();

  return (
    <CardPage title="Sign up">
      {isGoogleEnabled() && <GoogleButton />}
      {isEmailSignUpEnabled() && <SignUpForm />}
      <p className="text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link
          href="/sign-in"
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          Sign in
        </Link>
      </p>
    </CardPage>
  );
}
