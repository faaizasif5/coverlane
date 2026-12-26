import type { Metadata } from "next";
import Link from "next/link";

import { DemoButton } from "@/components/demo-button";
import { SplitPage } from "@/components/split-page";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { isDemoEnabled } from "@/lib/demo";
import { hasAccount } from "@/lib/session";

import { openNewDemo } from "./actions";

export const metadata: Metadata = { title: `Demo ended | ${brand.name}` };

export default async function DemoEndedPage() {
  const isSignedIn = await hasAccount();
  return (
    <SplitPage
      title="This demo has ended"
      description="A demo lasts 24 hours. After that, it is deleted with everything in it."
    >
      {isSignedIn ? (
        <Button asChild size="xl">
          <Link href="/dashboard">Open the app</Link>
        </Button>
      ) : (
        <>
          {isDemoEnabled() && (
            <DemoButton open={openNewDemo}>Start a new demo</DemoButton>
          )}
          <p className="text-sm">
            <Link
              href="/sign-in"
              className="font-medium text-link underline-offset-4 hover:underline"
            >
              Sign in to check your own certificates
            </Link>
          </p>
        </>
      )}
    </SplitPage>
  );
}
