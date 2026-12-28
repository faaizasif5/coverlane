import type { Metadata } from "next";

import { TextLink, TextPage, TextSection } from "@/components/text-page";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Terms | ${brand.name}` };

export default function TermsPage() {
  return (
    <TextPage
      title="Terms"
      intro={`What you can expect from ${brand.name}, and what we ask of you.`}
      lastChanged="December 28, 2026"
    >
      <TextSection title="This is an early version">
        <p>
          It can change, stop working or lose data, and there are no backups
          yet. Please keep your originals.
        </p>
      </TextSection>

      <TextSection title="It can be wrong, and you decide">
        <p>
          The app can misread a certificate or miss a problem. Compare what it
          read with the document, and read every email before you send it. “No
          issues found” does not mean that a subcontractor is insured.
        </p>
        <p>
          What you see here is not insurance or legal advice. If something
          matters, ask the insurer, the agent or a lawyer.
        </p>
      </TextSection>

      <TextSection title="What you upload">
        <p>
          Upload only certificates that you may share. An outside AI service
          reads them. The <TextLink href="/privacy">privacy page</TextLink> says
          what it gets and how you delete your data.
        </p>
        <p>
          Your certificates stay yours. We use them only to run the app for you.
        </p>
      </TextSection>

      <TextSection title="Fair use">
        <p>
          Everyone shares the same limits, so please don’t try to get around
          them or to reach other people’s data. We can close an account that
          does.
        </p>
      </TextSection>

      <TextSection title="Questions">
        <p>
          Write to{" "}
          <TextLink href={`mailto:${brand.contact}`}>{brand.contact}</TextLink>.
        </p>
      </TextSection>
    </TextPage>
  );
}
