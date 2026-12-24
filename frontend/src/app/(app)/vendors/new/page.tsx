import type { Metadata } from "next";

import { Page } from "@/components/page";
import { brand } from "@/lib/brand";

import { saveNewVendor } from "../actions";
import { VendorForm } from "../vendor-form";

export const metadata: Metadata = { title: `Add vendor | ${brand.name}` };

export default function NewVendorPage() {
  return (
    <Page
      crumbs={[{ label: "Vendors", href: "/vendors" }]}
      title="Add vendor"
      description="You can upload a certificate in the next step."
    >
      <VendorForm
        save={saveNewVendor}
        details={{ name: "", contact_email: "" }}
        submitLabel="Add vendor"
        cancelHref="/vendors"
      />
    </Page>
  );
}
