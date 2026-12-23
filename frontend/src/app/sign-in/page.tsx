import type { Metadata } from "next";

import { BrandLink } from "@/components/brand-link";
import { brand } from "@/lib/brand";

import { SignInForm } from "./sign-in-form";

export const metadata: Metadata = { title: `Sign in | ${brand.name}` };

export default function SignInPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-8 px-6 py-16">
      <BrandLink href="/" />
      <div className="space-y-6 rounded-lg border bg-card p-6">
        <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>
        <SignInForm />
      </div>
    </main>
  );
}
