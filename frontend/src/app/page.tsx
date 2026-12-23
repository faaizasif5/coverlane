import { Archivo } from "next/font/google";
import Image from "next/image";
import Link from "next/link";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { openDemo } from "@/app/demo-ended/actions";
import { ApiWakeUp } from "@/components/api-wake-up";
import { BrandLink } from "@/components/brand-link";
import { DemoButton } from "@/components/demo-button";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { isBreakItEnabled, isDemoEnabled } from "@/lib/demo";
import { isEmailLinkEnabled, isGoogleEnabled } from "@/lib/sign-in-options";

import { CoverageTimeline } from "./coverage-timeline";
import reviewScreen from "./review-screen.png";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"] });
const HEADING = `${archivo.className} [font-stretch:112%] font-semibold tracking-tight text-balance`;

const STEPS = [
  {
    title: "Upload the certificate",
    text: "It reads the policies, dates and limits from the PDF, and marks where each value stands in the document.",
  },
  {
    title: "Confirm what it read",
    text: "You fix anything it was unsure about. Fixed rules, not AI, then compare the values with your requirements.",
  },
  {
    title: "Approve the email",
    text: "If something is missing or expired, an email to the subcontractor is already drafted. It is sent only if you approve it.",
  },
];

export default async function HomePage() {
  // Reads the settings for every visit, not once during the build.
  await connection();
  const hasDemo = isDemoEnabled();

  return (
    <div className="mx-auto max-w-5xl px-6">
      <header className="flex items-center justify-between gap-4 py-5">
        <BrandLink href="/" />
        <Button asChild variant="outline" size="sm">
          <Link href="/sign-in">Sign in</Link>
        </Button>
      </header>

      <main className="space-y-20 pt-10 pb-20 sm:space-y-28 sm:pt-16">
        <section className="space-y-12">
          <div className="space-y-6">
            <h1
              className={`${HEADING} max-w-[16ch] text-4xl sm:text-6xl sm:leading-[1.05]`}
            >
              {brand.tagline}
            </h1>
            <p className="max-w-prose text-lg text-muted-foreground">
              Subcontractors send you a certificate of insurance before they
              start. {brand.name} checks it against what you require, and drafts
              the email that asks for what is missing.
            </p>
            <div className="space-y-3">
              {hasDemo && (
                <>
                  <DemoButton open={openDemo}>Try the demo</DemoButton>
                  <p className="text-sm text-muted-foreground">
                    No account needed. The certificates and companies in it are
                    made up.
                  </p>
                </>
              )}
              <ApiWakeUp />
            </div>
          </div>
          <CoverageTimeline />
        </section>

        <section aria-labelledby="steps" className="space-y-10">
          <h2 id="steps" className={`${HEADING} text-3xl`}>
            From PDF to follow-up
          </h2>
          <ol className="grid gap-x-10 gap-y-8 sm:grid-cols-3">
            {STEPS.map(({ title, text }, index) => (
              <li key={title} className="space-y-2">
                <h3 className="font-medium">
                  {index + 1}. {title}
                </h3>
                <p className="text-muted-foreground">{text}</p>
              </li>
            ))}
          </ol>
          <figure className="space-y-3">
            <Image
              src={reviewScreen}
              alt="A certificate next to the values read from it. The expiry date of the general liability policy is marked in the PDF."
              sizes="(min-width: 64rem) 61rem, 100vw"
              className="rounded-lg border"
            />
            <figcaption className="text-sm text-muted-foreground">
              Step 2 with a sample certificate. Every company in it is made up.
            </figcaption>
          </figure>
        </section>

        <section
          aria-labelledby="limits"
          className="grid gap-x-10 gap-y-6 sm:grid-cols-3"
        >
          <h2 id="limits" className={`${HEADING} text-3xl`}>
            What to expect
          </h2>
          <dl className="space-y-6 sm:col-span-2">
            {hasDemo && (
              <Fact title="The demo uses saved AI replies">
                They were recorded once from the real model. Everything else
                runs live.
                {isBreakItEnabled() &&
                  " You can also break a check on purpose and watch it recover."}
              </Fact>
            )}
            <Fact title="No email leaves the app">
              Approved emails go to a test inbox that you see on the page.
            </Fact>
            {(isGoogleEnabled() || isEmailLinkEnabled()) && (
              <Fact title="PDFs that you upload are read live">
                Sign in to upload up to 5 a day. Please use made-up
                certificates. It cannot read scans, and it has been tested only
                on simple layouts.
              </Fact>
            )}
            <Fact title="A person decides">
              It can be wrong, so you confirm every certificate. “No issues
              found” means that you should still review it.
            </Fact>
          </dl>
        </section>
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t py-6 text-sm text-muted-foreground">
        <p>{brand.name} is a demonstration, not insurance or legal advice.</p>
        <Link
          href="/privacy"
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          Privacy
        </Link>
      </footer>
    </div>
  );
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="font-medium">{title}</dt>
      <dd className="max-w-prose text-muted-foreground">{children}</dd>
    </div>
  );
}
