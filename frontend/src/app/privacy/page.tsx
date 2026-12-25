import type { Metadata } from "next";
import type { ReactNode } from "react";

import { HEADING, PublicPage } from "@/components/public-page";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Privacy | ${brand.name}` };

export default function PrivacyPage() {
  return (
    <PublicPage
      hasSignIn
      className="mx-auto w-full max-w-2xl space-y-10 px-5 py-12 sm:px-8 sm:py-16"
    >
      <div className="space-y-3">
        <h1 className={`${HEADING} text-4xl`}>Privacy</h1>
        <p className="text-muted-foreground">
          {brand.name} is a demonstration. Please do not upload certificates
          that contain information about real people or companies. Last changed
          on December 25, 2026.
        </p>
      </div>

      <Section title="If you try the demo">
        <p>
          We store a random guest ID and what you do in the demo, such as an
          email address that you type in. You lose access after 24 hours.
          Everything in it is deleted about an hour later, or when the app next
          runs after that.
        </p>
      </Section>

      <Section title="If you sign in">
        <p>
          We store your email address, and your name and picture if Google
          shares them. We also store what you add: your company’s name and
          requirements, your vendors and their contact addresses, uploaded
          certificates, what was read from them, and emails. We keep this until
          you ask us to delete it.
        </p>
      </Section>

      <Section title="Who else processes it">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            Groq runs the AI models. It receives the text of certificates that
            you upload, and the company names and issues that an email is about.
            It can also receive a picture of the certificate’s page. Before
            that, the app covers the agent’s contact box, the signature, phone
            numbers and email addresses where it finds them. On the usual form,
            it covers everything else that it does not read, too. It can miss
            some, such as a person’s name in the remarks or in an address, and
            more on a bad scan or an unusual form. The demo’s samples are not
            sent to Groq.
          </li>
          <li>Supabase stores accounts, data and files.</li>
          <li>
            Vercel and Render run the app. Like most hosts, they can log your IP
            address.
          </li>
          <li>
            Cloudflare checks that you are not a bot, only when you open a new
            demo.
          </li>
          <li>Google confirms who you are, only if you sign in with Google.</li>
        </ul>
        <p>We do not sell data, show ads or use analytics.</p>
      </Section>

      <Section title="Cookies">
        <p>We set only the cookies that keep you signed in.</p>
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
