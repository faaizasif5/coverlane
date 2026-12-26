import type { Metadata } from "next";
import type { ReactNode } from "react";

import { HEADING, PublicPage } from "@/components/public-page";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Privacy | ${brand.name}` };

// It says who gets the data and why. Which companies those are is in docs/deploy.md.
export default function PrivacyPage() {
  return (
    <PublicPage
      hasSignIn
      className="mx-auto w-full max-w-2xl space-y-10 px-5 py-12 sm:px-8 sm:py-16"
    >
      <div className="space-y-3">
        <h1 className={`${HEADING} text-4xl sm:text-5xl`}>Privacy</h1>
        <p className="text-muted-foreground sm:text-lg">
          {brand.name} is a demonstration. Please don’t upload certificates with
          information about real people or companies.
        </p>
      </div>

      <Section title="What we store">
        <p>
          <strong className="font-semibold">In the demo:</strong> what you type
          and do. You lose access after 24 hours, and it is deleted soon after.
        </p>
        <p>
          <strong className="font-semibold">With an account:</strong> the name,
          email address and picture that Google shares, and what you add, such
          as vendors, certificates and emails. We keep it until you ask us to
          delete it.
        </p>
      </Section>

      <Section title="Who else gets it">
        <p>
          An outside AI service reads the certificates that you upload: their
          text, and sometimes a picture of the page. In the picture, we hide
          signatures and contact details where the app finds them, but it can
          miss some. The service also gets the company names and issues that an
          email is about. The demo’s samples are never sent.
        </p>
        <p>
          Other companies store the data, run the app and check that you are not
          a bot. They can see your IP address.
        </p>
        <p>
          We don’t sell data, show ads or use analytics. The only cookies are
          the ones that keep you signed in.
        </p>
      </Section>

      <Section title="Questions and deletion">
        <p>
          Write to{" "}
          <a
            href={`mailto:${brand.contact}`}
            className="font-medium text-link underline-offset-4 hover:underline"
          >
            {brand.contact}
          </a>{" "}
          to ask a question, or to have your account and its data deleted.
        </p>
      </Section>

      <p className="text-sm text-muted-foreground">
        Last changed on December 27, 2026.
      </p>
    </PublicPage>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}
