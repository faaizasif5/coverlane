import { getImageProps } from "next/image";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { openDemo } from "@/app/demo-ended/actions";
import { ApiWakeUp } from "@/components/api-wake-up";
import { CoverageTimeline } from "@/components/coverage-timeline";
import { DemoButton } from "@/components/demo-button";
import { HEADING, PublicPage, WIDTH } from "@/components/public-page";
import { brand } from "@/lib/brand";
import { isBreakItEnabled, isDemoEnabled } from "@/lib/demo";
import { isEmailLinkEnabled, isGoogleEnabled } from "@/lib/sign-in-options";

import reviewScreenPhone from "./review-screen-phone.png";
import reviewScreen from "./review-screen.png";

// The dates on the sample certificate with the expired policy.
const SAMPLE_POLICIES = [
  { name: "General liability", from: "2025-03-01", until: "2026-02-28" },
  { name: "Auto liability", from: "2026-09-15", until: "2027-09-14" },
  { name: "Workers’ compensation", from: "2026-08-01", until: "2027-07-31" },
  { name: "Umbrella", from: "2026-07-01", until: "2027-06-30" },
];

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
    <PublicPage hasSignIn>
      <section data-on-forest className="bg-background text-foreground">
        <div
          className={`${WIDTH} grid gap-x-16 gap-y-6 pt-10 pb-44 sm:pt-16 sm:pb-64 lg:grid-cols-[7fr_5fr] lg:items-end`}
        >
          <h1
            className={`${HEADING} max-w-[16ch] text-4xl sm:text-6xl sm:leading-[1.05]`}
          >
            {brand.tagline}
          </h1>
          <div className="space-y-6">
            <p className="max-w-prose text-muted-foreground sm:text-lg">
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
        </div>
      </section>

      <div className={`${WIDTH} space-y-20 pb-20 sm:space-y-28 sm:pb-28`}>
        <figure className="-mt-36 sm:-mt-52">
          <ReviewScreen />
          <figcaption className="mt-5 text-sm text-muted-foreground">
            Checking what was read from a sample certificate. Every company in
            it is made up.
          </figcaption>
        </figure>

        <section
          aria-labelledby="gap"
          className="grid gap-x-12 gap-y-8 lg:grid-cols-[4fr_8fr] lg:items-center"
        >
          <div className="space-y-4">
            <h2 id="gap" className={`${HEADING} text-3xl`}>
              See the gap at a glance
            </h2>
            <p className="max-w-prose text-muted-foreground">
              One certificate from the demo. Three policies run past the first
              day of work. General liability ended nine months before it.
            </p>
          </div>
          <div className="rounded-lg border bg-card p-5 sm:p-8">
            <CoverageTimeline
              policies={SAMPLE_POLICIES}
              day="2026-12-01"
              dayLabel="Work starts"
            />
          </div>
        </section>

        <section aria-labelledby="steps" className="space-y-10">
          <h2 id="steps" className={`${HEADING} text-3xl`}>
            From PDF to follow-up
          </h2>
          {/* Safari would not call it a list without the role, because it has no markers. */}
          <ol role="list" className="grid gap-x-10 md:grid-cols-3">
            {STEPS.map(({ title, text }, index) => (
              <li
                key={title}
                className="group relative flex gap-4 pb-8 last:pb-0 md:block md:pb-0"
              >
                {/* A line to the next step, like on the steps of a check. */}
                <span
                  aria-hidden
                  className="absolute top-10 bottom-0 left-4 w-px bg-input/60 group-last:hidden md:top-4 md:right-[-1.75rem] md:bottom-auto md:left-11 md:h-px md:w-auto"
                />
                <span
                  aria-hidden
                  className="grid size-8 shrink-0 place-items-center rounded-full border border-teal bg-accent text-sm font-semibold text-link tabular-nums"
                >
                  {index + 1}
                </span>
                <div className="space-y-2 pt-1 md:pt-5">
                  <h3 className="font-semibold">{title}</h3>
                  <p className="max-w-prose text-muted-foreground">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section
          aria-labelledby="limits"
          className="grid gap-x-12 gap-y-8 lg:grid-cols-[4fr_8fr]"
        >
          <h2 id="limits" className={`${HEADING} text-3xl`}>
            What to expect
          </h2>
          <dl className="divide-y border-y">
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
                certificates. It leaves many fields of real ones for you to fill
                in, and it cannot read scans well.
              </Fact>
            )}
            <Fact title="A person decides">
              It can be wrong, so you confirm every certificate. “No issues
              found” means that you should still review it.
            </Fact>
          </dl>
        </section>
      </div>
    </PublicPage>
  );
}

/** A phone gets a picture of the phone view, because the wide one would be too small to read. */
function ReviewScreen() {
  const alt =
    "The review screen, with values that were read from a sample certificate. One of them needs a person.";
  const wide = getImageProps({
    src: reviewScreen,
    alt,
    sizes: "(min-width: 72rem) 68rem, 100vw",
  });
  const phone = getImageProps({
    src: reviewScreenPhone,
    alt,
    sizes: "100vw",
    loading: "eager",
    fetchPriority: "high",
  });
  return (
    <picture>
      <source
        media="(width >= 40rem)"
        srcSet={wide.props.srcSet}
        sizes={wide.props.sizes}
        width={reviewScreen.width}
        height={reviewScreen.height}
      />
      <img
        {...phone.props}
        alt={alt}
        className="block h-auto w-full rounded-lg border shadow-xl shadow-primary/15"
      />
    </picture>
  );
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-1 gap-x-8 py-5 sm:grid sm:grid-cols-[2fr_3fr] sm:space-y-0">
      <dt className="font-semibold">{title}</dt>
      <dd className="max-w-prose text-muted-foreground">{children}</dd>
    </div>
  );
}
