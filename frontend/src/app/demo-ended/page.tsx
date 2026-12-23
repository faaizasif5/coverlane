import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";

import { CardPage } from "@/components/card-page";
import { DemoButton } from "@/components/demo-button";
import { brand } from "@/lib/brand";
import { botCheckSiteKey, isDemoEnabled } from "@/lib/demo";

import { openNewDemo } from "./actions";

export const metadata: Metadata = { title: `Demo ended | ${brand.name}` };

export default async function DemoEndedPage() {
  // Reads the setting for every visit, not once during the build.
  await connection();
  return (
    <CardPage title="This demo has ended">
      <p className="text-muted-foreground">
        A demo lasts 24 hours. After that, it is deleted with everything in it.
      </p>
      {isDemoEnabled() && (
        <DemoButton open={openNewDemo} siteKey={botCheckSiteKey()}>
          Start a new demo
        </DemoButton>
      )}
      <p className="text-sm">
        <Link
          href="/sign-in"
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          Sign in to check your own certificates
        </Link>
      </p>
    </CardPage>
  );
}
