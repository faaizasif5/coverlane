import type { Metadata } from "next";

import { TextLink, TextPage, TextSection } from "@/components/text-page";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Privacy | ${brand.name}` };

// It says who gets the data and why. Which companies those are is in docs/deploy.md.
export default function PrivacyPage() {
  return (
    <TextPage
      title="Privacy"
      intro="What we keep, who else gets it, and how you delete it."
      lastChanged="December 28, 2026"
    >
      <TextSection title="What we store">
        <p>
          <strong className="font-semibold">In the demo:</strong> what you type
          and do. You lose access after 24 hours, and it is deleted soon after.
        </p>
        <p>
          <strong className="font-semibold">With an account:</strong> the name,
          email address and picture that Google shares, and what you add, such
          as vendors, certificates and emails. We keep it until you delete it.
        </p>
        <p>There are no backups yet, so please keep your originals.</p>
      </TextSection>

      <TextSection title="Who else gets it">
        <p>
          An outside AI service reads the certificates that you upload: their
          text, and sometimes a picture of the page. The text is sent as it is,
          with any names, phone numbers and email addresses in it. In the
          picture, we hide signatures and contact details where the app finds
          them, but it can miss some, and a person’s name can stay visible.
        </p>
        <p>
          The service also gets the company names and issues that an email is
          about. The demo’s samples are never sent.
        </p>
        <p>
          Other companies store the data, run the app and check that you are not
          a bot. They can see your IP address.
        </p>
        <p>
          We don’t sell data, show ads or use analytics. The only cookies are
          the ones that keep you signed in.
        </p>
      </TextSection>

      <TextSection title="Deleting it">
        <p>
          With an account, you can delete a vendor on its edit page, with its
          checks, certificates and emails. In Settings, you can delete
          everything, including your account. Neither can be undone.
        </p>
      </TextSection>

      <TextSection title="Questions">
        <p>
          Write to{" "}
          <TextLink href={`mailto:${brand.contact}`}>{brand.contact}</TextLink>,
          also to delete an account that has no company name yet, because it
          cannot open Settings.
        </p>
      </TextSection>
    </TextPage>
  );
}
