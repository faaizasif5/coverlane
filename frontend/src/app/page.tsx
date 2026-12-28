import { Check, TriangleAlert } from "lucide-react";
import { getImageProps } from "next/image";
import Link from "next/link";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { openDemo } from "@/app/demo-ended/actions";
import { ApiWakeUp } from "@/components/api-wake-up";
import { DemoButton } from "@/components/demo-button";
import { PolicyLanes } from "@/components/policy-lanes";
import { HEADING, PublicPage, WIDTH } from "@/components/public-page";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";
import { isBreakItEnabled, isDemoEnabled } from "@/lib/demo";
import { EXPIRED_POLICY, SAMPLE_POLICIES } from "@/lib/sample-policies";
import { hasAccount } from "@/lib/session";
import { isEmailLinkEnabled, isGoogleEnabled } from "@/lib/sign-in-options";

import reviewScreenPhone from "./review-screen-phone.png";
import reviewScreen from "./review-screen.png";

const SECTION_HEADING = `${HEADING} text-3xl sm:text-[2.75rem] sm:leading-[1.1]`;

export default async function HomePage() {
  // Reads the settings for every visit, not once during the build.
  await connection();
  const showsDemo = isDemoEnabled() && !(await hasAccount());

  return (
    <PublicPage>
      <section
        aria-labelledby="promise"
        data-on-forest
        className="bg-background text-foreground"
      >
        <div className={`${WIDTH} pt-7 pb-3 sm:pt-14 sm:pb-6`}>
          <h1
            id="promise"
            className={`${HEADING} max-w-[14ch] text-[min(2.5rem,10.6vw)] leading-[1.05] sm:text-6xl lg:text-[5rem] lg:leading-none`}
          >
            {brand.tagline}
          </h1>
          <div className="mt-5 grid gap-x-16 gap-y-6 sm:mt-8 lg:grid-cols-[7fr_5fr]">
            <p className="max-w-[42ch] text-muted-foreground sm:text-lg lg:text-xl">
              {brand.name} reads each subcontractor’s certificate of insurance
              (ACORD 25), compares it with what you require, and drafts the
              email that asks for the rest.
            </p>
            <div className="space-y-3">
              <Start />
              {showsDemo && (
                <p className="text-sm text-muted-foreground">
                  No account needed for the demo.
                </p>
              )}
              <ApiWakeUp />
            </div>
          </div>
        </div>
        <PolicyLanes />
      </section>

      <section
        aria-labelledby="steps"
        className={`${WIDTH} space-y-10 py-16 sm:space-y-14 sm:py-28`}
      >
        <h2 id="steps" className={SECTION_HEADING}>
          One certificate, from PDF to follow-up
        </h2>
        {/* Safari would not call it a list without the role, because it has no markers. */}
        <ol role="list" className="grid gap-x-8 gap-y-12 lg:grid-cols-3">
          <Step title="It reads the PDF" picture={<CertificatePart />}>
            Each value keeps its place in the document, so you can check it at a
            glance.
          </Step>
          <Step title="You confirm, rules compare" picture={<ResultPart />}>
            You correct what was read. Then fixed rules, never AI, compare it
            with your requirements.
          </Step>
          <Step title="You decide on the email" picture={<EmailPart />}>
            If something is missing or expired, the follow-up is already
            written. Change it, send it yourself, or leave it.
          </Step>
        </ol>
      </section>

      <section
        aria-labelledby="trust"
        className="overflow-x-clip border-y bg-card"
      >
        <div
          className={`${WIDTH} grid gap-x-14 gap-y-10 py-16 sm:py-28 lg:grid-cols-[4fr_8fr] lg:items-center`}
        >
          <div className="space-y-4">
            <h2 id="trust" className={SECTION_HEADING}>
              Nothing to take on trust
            </h2>
            <p className="max-w-[40ch] text-muted-foreground sm:text-lg">
              The certificate and the values stand side by side. Choose a value
              to see its place in the document. What the app is unsure about is
              marked, and waits for you.
            </p>
          </div>
          {/* Runs to the edge of a wide window, so its text stays readable. */}
          <div className="lg:mr-[calc((min(100vw,72rem)-100vw)/2-2rem)]">
            <ReviewScreen />
          </div>
        </div>
      </section>

      <section
        aria-labelledby="limits"
        className={`${WIDTH} space-y-10 py-16 sm:py-28`}
      >
        <h2 id="limits" className={SECTION_HEADING}>
          Good to know
        </h2>
        <dl className="grid gap-x-16 gap-y-8 sm:grid-cols-2">
          <Fact title="Made for one document">
            It reads US certificates of liability insurance, usually the ACORD
            25 form. It does not read policies, invoices or other forms.
          </Fact>
          <Fact title="A person decides">
            It can be wrong, so you confirm every certificate. “No issues found”
            still means: please review.
          </Fact>
          <Fact title="You send the email">
            {brand.name} writes it, and you send it from your own email app if
            you like. In the demo, you approve it, and it goes to a test inbox.
          </Fact>
          {isDemoEnabled() && (
            <Fact title="The demo uses saved AI replies">
              They were recorded once from the real model. Everything else runs
              live
              {isBreakItEnabled() &&
                ", and you can break a check on purpose to watch it recover"}
              .
            </Fact>
          )}
          {canSignUp() && (
            <Fact title="Your own PDFs are read live">
              Sign in to upload your subcontractors’ certificates, 5 a day with
              up to 5 pages each. A scan works only if you can select its text,
              and leaves more for you to fill in.
            </Fact>
          )}
        </dl>
      </section>

      <section
        aria-labelledby="start"
        data-on-forest
        className="bg-background text-foreground"
      >
        <div
          className={`${WIDTH} flex flex-wrap items-center justify-between gap-x-10 gap-y-8 py-16 sm:py-24`}
        >
          <h2 id="start" className={`${HEADING} text-4xl sm:text-5xl`}>
            Find the gap yourself.
          </h2>
          <div className="max-sm:w-full">
            <Start />
          </div>
        </div>
      </section>
    </PublicPage>
  );
}

/** Whether new people can get an account. */
function canSignUp(): boolean {
  return isGoogleEnabled() || isEmailLinkEnabled();
}

/** What to do next, which depends on who is looking. */
async function Start() {
  if (await hasAccount()) {
    return (
      <Button asChild size="xl" className="max-sm:w-full">
        <Link href="/dashboard">Open the app</Link>
      </Button>
    );
  }
  if (isDemoEnabled()) {
    return (
      <div className="flex flex-wrap items-start gap-3 max-sm:flex-col max-sm:items-stretch">
        <DemoButton open={openDemo}>Try the demo</DemoButton>
        {canSignUp() && (
          <Button
            asChild
            size="xl"
            variant="outline"
            className="bg-transparent max-sm:w-full"
          >
            <Link href="/sign-in">Check your own certificate</Link>
          </Button>
        )}
      </div>
    );
  }
  return (
    <Button asChild size="xl" className="max-sm:w-full">
      <Link href="/sign-in">Sign in</Link>
    </Button>
  );
}

function Step({
  title,
  picture,
  children,
}: {
  title: string;
  picture: ReactNode;
  children: ReactNode;
}) {
  return (
    <li className="grid gap-x-8 gap-y-6 sm:max-lg:grid-cols-2 sm:max-lg:items-center lg:content-start">
      {picture}
      <div className="space-y-1.5">
        <h3 className="text-lg font-semibold">{title}</h3>
        <p className="max-w-prose text-muted-foreground">{children}</p>
      </div>
    </li>
  );
}

/** A part of a real screen or document, drawn as text so that it stays sharp. It reads as one picture. */
function Part({
  label,
  className = "",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      role="img"
      aria-label={label}
      className={`h-64 overflow-hidden rounded-lg border bg-card text-sm select-none ${className}`}
    >
      {children}
    </div>
  );
}

function CertificatePart() {
  return (
    <Part
      label="Part of the sample certificate. The expiry date of general liability is marked."
      className="p-3.5 font-[Arial,sans-serif] text-xs xl:p-5"
    >
      <p>SYNTHETIC SAMPLE - NOT A REAL CERTIFICATE</p>
      <p>Northwind Example Roofing LLC</p>
      <div className="mt-5 grid grid-cols-[1fr_auto_auto] gap-x-2 gap-y-3 xl:gap-x-4">
        <span>COVERAGE</span>
        <span>EFFECTIVE</span>
        <span>EXPIRES</span>
        {SAMPLE_POLICIES.map(({ name, onTheForm, from, until }) => (
          <div key={name} className="col-span-3 grid grid-cols-subgrid">
            <span className="truncate">{onTheForm ?? name}</span>
            <span>{asOnTheForm(from)}</span>
            <span
              className={
                name === EXPIRED_POLICY.name
                  ? "-mx-1 -my-0.5 rounded-xs bg-teal/15 px-1 py-0.5 ring-2 ring-teal"
                  : undefined
              }
            >
              {asOnTheForm(until)}
            </span>
          </div>
        ))}
      </div>
    </Part>
  );
}

function ResultPart() {
  return (
    <Part label="Part of the result: general liability has expired, and its two limits are met.">
      <p className="px-5 py-3.5 text-base font-semibold">1 issue found</p>
      <p className="flex gap-3 border-t bg-destructive-tint px-5 py-3.5 font-medium">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-destructive" />
        <span>
          {EXPIRED_POLICY.name} expired on <Day date={EXPIRED_POLICY.until} />.
        </span>
      </p>
      {[
        "General liability per occurrence meets the $1,000,000 minimum.",
        "General liability aggregate meets the $2,000,000 minimum.",
      ].map((reason) => (
        <p key={reason} className="flex gap-3 border-t px-5 py-2.5">
          <Check className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
          {reason}
        </p>
      ))}
    </Part>
  );
}

function EmailPart() {
  return (
    <Part
      label="Part of the drafted email, which asks for a current certificate."
      className="flex flex-col"
    >
      <p className="border-b px-5 py-2.5">
        <span className="text-muted-foreground">To</span> office@example.com
      </p>
      <p className="truncate border-b px-5 py-2.5">
        <span className="text-muted-foreground">Subject</span> Insurance
        Certificate Update Needed
      </p>
      <p className="flex-1 px-5 py-3 leading-relaxed">
        The General liability policy expired on{" "}
        <Day date={EXPIRED_POLICY.until} />. Please provide a current
        certificate showing an active General liability coverage.
      </p>
      <p className="border-t bg-muted/60 px-5 py-3 text-muted-foreground">
        Ready for you to change or send
      </p>
    </Part>
  );
}

/** Never breaks across two lines. */
function Day({ date }: { date: string }) {
  return <span className="whitespace-nowrap">{formatDate(date)}</span>;
}

/** American forms write 02/28/2026. */
function asOnTheForm(date: string): string {
  const [year, month, day] = date.split("-");
  return `${month}/${day}/${year}`;
}

/** A phone gets a picture of the phone view, because the wide one would be too small to read. */
function ReviewScreen() {
  const alt =
    "The review screen, with a sample certificate and the values that were read from it. A person compares them before confirming.";
  const wide = getImageProps({
    src: reviewScreen,
    alt,
    sizes: "(min-width: 64rem) 66vw, 100vw",
  });
  const phone = getImageProps({
    src: reviewScreenPhone,
    alt,
    sizes: "100vw",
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
        className="block h-auto w-full rounded-lg border shadow-xl shadow-primary/15 lg:rounded-r-none lg:border-r-0"
      />
    </picture>
  );
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="font-semibold">{title}</dt>
      <dd className="max-w-[52ch] text-muted-foreground">{children}</dd>
    </div>
  );
}
